"""gridview_validate — delegate to grid_view_spec.validate."""

from __future__ import annotations

from collections.abc import Mapping

from grid_view_spec.mcp.envelope import (
    McpEnvelope,
    diagnostic_to_mcp,
    envelope,
    invalid_wire_envelope,
)
from grid_view_spec.types.result import GridViewPolicy
from grid_view_spec.validate import spec_to_wire, validate_spec
from grid_view_spec.validate.validate import wire_policy_diagnostics
from grid_view_spec.validate.wire import WireError
from grid_view_spec.wire_decode import decode_spec

TOOL_NAME = "gridview_validate"


def run_validate(
    spec: Mapping[str, object],
    *,
    policy: GridViewPolicy | None = None,
) -> McpEnvelope:
    active_policy = policy or GridViewPolicy()
    try:
        decoded = decode_spec(spec)
    except WireError as exc:
        return invalid_wire_envelope(TOOL_NAME, spec, exc)

    result = validate_spec(decoded, policy=active_policy)
    found = (*wire_policy_diagnostics(decoded, active_policy), *result.diagnostics)
    diagnostics = [diagnostic_to_mcp(item) for item in found]
    wire = spec_to_wire(decoded)
    return envelope(TOOL_NAME, {"spec": wire}, diagnostics)
