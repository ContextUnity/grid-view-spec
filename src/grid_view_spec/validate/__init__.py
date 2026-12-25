"""Public validation and wire I/O entry points for GridViewSpec vNext.

- :func:`validate_spec` — semantic checks and diagnostics
- :func:`normalize_spec` — canonical defaults and derived fields
- :func:`spec_to_wire` / :func:`spec_from_wire` — encode/decode the JSON wire format
"""

from __future__ import annotations

from grid_view_spec.types.result import GridViewDiagnostic, GridViewPolicy, GridViewResult
from grid_view_spec.validate.normalize import normalize_spec
from grid_view_spec.validate.validate import (
    INVALID_WIRE,
    validate_spec,
    wire_policy_diagnostics,
)
from grid_view_spec.validate.wire import spec_to_wire


def spec_from_wire(raw: object, *, policy: GridViewPolicy | None = None) -> GridViewResult:
    """Parse wire JSON into a normalized :class:`GridViewSpec` or return diagnostics.

    Unless ``policy`` allows them, ``mode="raw"`` template blocks (``allow_raw_html``),
    ``assets`` (``allow_template_assets``) and form or commit endpoints on another site
    (``allow_external_endpoints``) are rejected.
    """
    from grid_view_spec.wire_decode import decode_spec

    try:
        spec = decode_spec(raw)
    except (KeyError, TypeError, ValueError) as exc:
        return GridViewResult.failure(
            GridViewDiagnostic(severity="error", code=INVALID_WIRE, message=str(exc))
        )
    active_policy = policy or GridViewPolicy()
    denied = wire_policy_diagnostics(spec, active_policy)
    if denied:
        return GridViewResult.failure(*denied)
    return normalize_spec(spec, policy=active_policy)


__all__ = ["normalize_spec", "spec_from_wire", "spec_to_wire", "validate_spec"]
