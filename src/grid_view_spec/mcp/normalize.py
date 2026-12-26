"""gridview_normalize — delegate to grid_view_spec.validate.normalize_spec."""

from __future__ import annotations

from collections.abc import Mapping

from grid_view_spec.mcp.envelope import (
    McpEnvelope,
    diagnostic_to_mcp,
    envelope,
    invalid_wire_envelope,
)
from grid_view_spec.types.result import GridViewPolicy
from grid_view_spec.validate import normalize_spec, spec_to_wire
from grid_view_spec.validate.validate import wire_policy_diagnostics
from grid_view_spec.validate.wire import WireError
from grid_view_spec.wire_decode import decode_spec

TOOL_NAME = "gridview_normalize"


def _policy_from_wire(
    policy: Mapping[str, object] | None, server: GridViewPolicy
) -> GridViewPolicy:
    """The policy of the server; a client can only refuse more than it."""
    if policy is None:
        return server
    return GridViewPolicy(
        allow_template_file=server.allow_template_file
        and _wire_bool(policy.get("allow_template_file"), default=True),
        allow_raw_html=server.allow_raw_html
        and _wire_bool(policy.get("allow_raw_html"), default=True),
        allow_trusted_css_vars=server.allow_trusted_css_vars
        and _wire_bool(policy.get("allow_trusted_css_vars"), default=True),
        strict_unknown_config=server.strict_unknown_config
        or _wire_bool(policy.get("strict_unknown_config"), default=False),
        allow_template_assets=server.allow_template_assets
        and _wire_bool(policy.get("allow_template_assets"), default=True),
        allow_external_endpoints=server.allow_external_endpoints
        and _wire_bool(policy.get("allow_external_endpoints"), default=True),
    )


def _wire_bool(value: object, *, default: bool) -> bool:
    return value if isinstance(value, bool) else default


def run_normalize(
    spec: Mapping[str, object],
    *,
    policy: Mapping[str, object] | None = None,
    server_policy: GridViewPolicy | None = None,
) -> McpEnvelope:
    grid_policy = _policy_from_wire(policy, server_policy or GridViewPolicy())
    try:
        decoded = decode_spec(spec)
    except WireError as exc:
        return invalid_wire_envelope(TOOL_NAME, spec, exc)

    result = normalize_spec(decoded, policy=grid_policy)
    if result.spec is None:
        return envelope(TOOL_NAME, {"spec": dict(spec)}, [])

    found = (*wire_policy_diagnostics(result.spec, grid_policy), *result.diagnostics)
    diagnostics = [diagnostic_to_mcp(item) for item in found]
    wire = spec_to_wire(result.spec)
    return envelope(TOOL_NAME, {"spec": wire}, diagnostics)
