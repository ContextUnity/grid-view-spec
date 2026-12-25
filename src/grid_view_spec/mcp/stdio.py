"""MCP over stdio: one JSON-RPC message per line, and no state between requests.

Clients still use both generations of the protocol: versions up to 2025-11-25 open with
``initialize``; 2026-07-28 names its version in the ``_meta`` of every request.
"""

from __future__ import annotations

import json
import sys
import traceback
from collections.abc import Callable, Mapping
from contextlib import redirect_stdout
from dataclasses import dataclass

from grid_view_spec import __version__
from grid_view_spec.mcp.envelope import ENVELOPE_SCHEMA, McpEnvelope
from grid_view_spec.types.wire import is_object_list, is_wire_mapping

_HANDSHAKE_VERSIONS = ("2024-11-05", "2025-03-26", "2025-06-18", "2025-11-25")
_STATELESS_VERSION = "2026-07-28"
_META = "io.modelcontextprotocol/"

_PARSE_ERROR = -32700
_INVALID_REQUEST = -32600
_METHOD_NOT_FOUND = -32601
_INVALID_PARAMS = -32602
_INTERNAL_ERROR = -32603
_UNSUPPORTED_VERSION = -32022


class ToolInputError(ValueError):
    """The caller can correct this; the message is the whole answer."""


class _ProtocolError(Exception):
    def __init__(self, code: int, message: str, data: object = None) -> None:
        super().__init__(message)
        self.error: dict[str, object] = {"code": code, "message": message}
        if data is not None:
            self.error["data"] = data


@dataclass(frozen=True, slots=True)
class McpTool:
    """A tool; an argument is required when its JSON Schema in ``arguments`` has no default."""

    name: str
    description: str
    arguments: Mapping[str, Mapping[str, object]]
    run: Callable[[Mapping[str, object]], McpEnvelope]

    def describe(self) -> dict[str, object]:
        schema: dict[str, object] = {
            "type": "object",
            "properties": self.arguments,
            "additionalProperties": False,
        }
        required = [name for name, item in self.arguments.items() if "default" not in item]
        if required:
            schema["required"] = required
        return {
            "name": self.name,
            "title": self.name.replace("_", " ").title(),
            "description": self.description,
            "inputSchema": schema,
            "outputSchema": ENVELOPE_SCHEMA,
        }

    def call(self, given: Mapping[str, object]) -> McpEnvelope:
        defaults = {k: item["default"] for k, item in self.arguments.items() if "default" in item}
        values = {**defaults, **given}
        problems = [f"{name}: missing required argument" for name in self.arguments.keys() - values]
        problems += [f"{name}: unexpected argument" for name in given.keys() - self.arguments]
        if problems:
            raise ToolInputError("; ".join(sorted(problems)))
        return self.run(values)


@dataclass(frozen=True, slots=True)
class McpServer:
    name: str
    instructions: str
    tools: tuple[McpTool, ...]

    def run(self) -> None:
        """Answer each line of stdin until it closes. Only answers reach stdout."""
        wire = sys.stdout.buffer
        with redirect_stdout(sys.stderr):
            for line in sys.stdin.buffer:
                answer = self._answer_line(line) if line.strip() else None
                if answer is not None:
                    wire.write(answer + b"\n")
                    wire.flush()

    def _answer_line(self, line: bytes) -> bytes | None:
        try:
            message: object = json.loads(line)
        except (ValueError, RecursionError):
            return _encode({"error": {"code": _PARSE_ERROR, "message": "Parse error"}})
        if not is_object_list(message) or not message:
            return self._answer(message)
        # A batch, which 2025-03-26 requires.
        answers = [answer for item in message if (answer := self._answer(item)) is not None]
        return b"[" + b",".join(answers) + b"]" if answers else None

    def _answer(self, message: object) -> bytes | None:
        # An id that cannot be read is left out of the answer.
        reply: dict[str, object] = {}
        try:
            if not is_wire_mapping(message):
                raise _ProtocolError(_INVALID_REQUEST, "Invalid request")
            method, request_id = message.get("method"), message.get("id")
            if isinstance(method, str) and "id" not in message:
                return None  # A notification.
            if type(request_id) in (str, int):
                reply["id"] = request_id
            if not reply or not isinstance(method, str) or message.get("jsonrpc") != "2.0":
                raise _ProtocolError(_INVALID_REQUEST, "Invalid request")
            return _encode({**reply, "result": self._result(method, message.get("params", {}))})
        except _ProtocolError as exc:
            return _encode({**reply, "error": exc.error})
        except Exception:
            traceback.print_exc()
            error = {"code": _INTERNAL_ERROR, "message": "Internal error"}
            return _encode({**reply, "error": error})

    def _result(self, method: str, params: object) -> dict[str, object]:
        if not is_wire_mapping(params):
            raise _ProtocolError(_INVALID_PARAMS, "params must be an object")
        stateless = _is_stateless(params.get("_meta"))
        info = {"name": self.name, "version": __version__}
        no_options: dict[str, object] = {}
        about = {"capabilities": {"tools": no_options}, "instructions": self.instructions}
        result: dict[str, object] = {}
        if method == "tools/list":
            result = {"tools": [tool.describe() for tool in self.tools]}
        elif method == "tools/call":
            result = self._call(params)
        elif method == "server/discover" and stateless:
            result = {"supportedVersions": [_STATELESS_VERSION], **about}
        elif method == "initialize" and not stateless:
            asked = params.get("protocolVersion")
            version = asked if asked in _HANDSHAKE_VERSIONS else _HANDSHAKE_VERSIONS[-1]
            result = {"protocolVersion": version, "serverInfo": info, **about}
        elif method != "ping" or stateless:
            raise _ProtocolError(_METHOD_NOT_FOUND, "Method not found", method)
        if stateless:
            result.update({"resultType": "complete", "_meta": {f"{_META}serverInfo": info}})
            if method != "tools/call":
                result.update({"ttlMs": 0, "cacheScope": "private"})
        return result

    def _call(self, params: Mapping[str, object]) -> dict[str, object]:
        name, arguments = params.get("name"), params.get("arguments")
        if arguments is None:
            arguments = dict[str, object]()
        if not isinstance(name, str) or not is_wire_mapping(arguments):
            raise _ProtocolError(_INVALID_PARAMS, "name must be text and arguments an object")
        try:
            tool = next((item for item in self.tools if item.name == name), None)
            if tool is None:
                raise ToolInputError(f"Unknown tool: {name!r}")
            envelope = tool.call(arguments)
            content = [{"type": "text", "text": _json(envelope)}]
            return {"content": content, "structuredContent": envelope, "isError": False}
        except ToolInputError as exc:
            text = str(exc)
        except Exception as exc:
            traceback.print_exc()
            text = f"Error calling tool {name!r}: {exc}"
        return {"content": [{"type": "text", "text": text}], "isError": True}


def _is_stateless(meta: object) -> bool:
    """Whether the request names its own version; an unusable one is refused."""
    if not is_wire_mapping(meta) or f"{_META}protocolVersion" not in meta:
        return False
    version = meta[f"{_META}protocolVersion"]
    capabilities = meta.get(f"{_META}clientCapabilities")
    if not isinstance(version, str) or not is_wire_mapping(capabilities):
        raise _ProtocolError(
            _INVALID_PARAMS, "_meta needs a text protocolVersion and a clientCapabilities object"
        )
    if version != _STATELESS_VERSION:
        data = {"supported": [_STATELESS_VERSION], "requested": version}
        raise _ProtocolError(_UNSUPPORTED_VERSION, "Unsupported protocol version", data)
    return True


def _json(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":"))


def _encode(message: Mapping[str, object]) -> bytes:
    # A lone surrogate has no UTF-8 form; it becomes "?".
    return _json({"jsonrpc": "2.0", **message}).encode("utf-8", "replace")
