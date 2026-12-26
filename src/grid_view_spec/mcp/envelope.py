"""Universal MCP result envelope for all gridview_* tools."""

from __future__ import annotations

import sys
from collections.abc import Mapping
from typing import Literal

from grid_view_spec.types.result import GridViewDiagnostic
from grid_view_spec.validate.wire import WireError
from grid_view_spec.wire_decode import WireDepthError

if sys.version_info >= (3, 12):
    from typing import TypedDict
else:
    # An MCP SDK in a host reads these types at runtime and needs the backport before 3.12.
    from typing_extensions import TypedDict

McpDiagnosticSeverity = Literal["error", "warning", "info"]


class McpDiagnostic(TypedDict):
    severity: McpDiagnosticSeverity
    code: str
    path: str
    message: str


class McpEnvelope(TypedDict):
    ok: bool
    tool: str
    data: dict[str, object]
    diagnostics: list[McpDiagnostic]


# ``McpEnvelope`` as JSON Schema: the ``outputSchema`` of every tool.
ENVELOPE_SCHEMA: dict[str, object] = {
    "type": "object",
    "properties": {
        "ok": {"type": "boolean"},
        "tool": {"type": "string"},
        "data": {"type": "object", "additionalProperties": True},
        "diagnostics": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "severity": {"type": "string", "enum": ["error", "warning", "info"]},
                    "code": {"type": "string"},
                    "path": {"type": "string"},
                    "message": {"type": "string"},
                },
                "required": ["severity", "code", "path", "message"],
            },
        },
    },
    "required": ["ok", "tool", "data", "diagnostics"],
}


def diagnostic_to_mcp(diagnostic: GridViewDiagnostic) -> McpDiagnostic:
    return {
        "severity": diagnostic.severity,
        "code": diagnostic.code,
        "path": diagnostic.path,
        "message": diagnostic.message,
    }


def envelope(
    tool: str,
    data: dict[str, object],
    diagnostics: list[McpDiagnostic],
) -> McpEnvelope:
    ok = not any(item["severity"] == "error" for item in diagnostics)
    return {"ok": ok, "tool": tool, "data": data, "diagnostics": diagnostics}


def invalid_wire_envelope(tool: str, spec: Mapping[str, object], error: WireError) -> McpEnvelope:
    """Envelope for a spec that cannot be decoded from its wire form."""
    # Input refused for its depth cannot be serialized back to the client.
    data: dict[str, object] = {} if isinstance(error, WireDepthError) else {"spec": dict(spec)}
    return envelope(tool, data, [diagnostic_to_mcp(error.diagnostic())])
