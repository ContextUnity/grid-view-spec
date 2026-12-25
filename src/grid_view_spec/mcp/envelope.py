"""Universal MCP result envelope for all gridview_* tools."""

from __future__ import annotations

import sys
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal

from grid_view_spec.types.result import GridViewDiagnostic, GridViewPolicy
from grid_view_spec.wire_decode import WireDepthError

if sys.version_info >= (3, 12):
    from typing import TypedDict
else:
    # An MCP SDK in a host reads these types at runtime and needs the backport before 3.12.
    from typing_extensions import TypedDict

INVALID_TOOL_WIRE = "invalid_wire"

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


@dataclass(frozen=True, slots=True)
class GridViewMcpPolicy:
    """MCP server policy; mirrors :class:`GridViewPolicy` plus server toggles."""

    allow_template_file: bool = True
    allow_raw_html: bool = False
    allow_trusted_css_vars: bool = False
    strict_unknown_config: bool = False
    registered_renderers: tuple[str, ...] = ()
    registered_validators: tuple[str, ...] = ()
    allow_template_assets: bool = False
    allow_external_endpoints: bool = False

    def to_grid_view_policy(self) -> GridViewPolicy:
        return GridViewPolicy(
            allow_template_file=self.allow_template_file,
            allow_raw_html=self.allow_raw_html,
            allow_trusted_css_vars=self.allow_trusted_css_vars,
            strict_unknown_config=self.strict_unknown_config,
            registered_renderers=self.registered_renderers,
            registered_validators=self.registered_validators,
            allow_template_assets=self.allow_template_assets,
            allow_external_endpoints=self.allow_external_endpoints,
        )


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


def invalid_wire_envelope(tool: str, spec: Mapping[str, object], error: Exception) -> McpEnvelope:
    """Envelope for a spec that cannot be decoded from its wire form."""
    diagnostic: McpDiagnostic = {
        "severity": "error",
        "code": INVALID_TOOL_WIRE,
        "path": "",
        "message": str(error),
    }
    # Input refused for its depth cannot be serialized back to the client.
    data: dict[str, object] = {} if isinstance(error, WireDepthError) else {"spec": dict(spec)}
    return envelope(tool, data, [diagnostic])
