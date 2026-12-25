from __future__ import annotations

from dataclasses import fields, is_dataclass

from grid_view_spec.types.result import GridViewDiagnostic, GridViewPolicy, GridViewResult
from grid_view_spec.types.spec import GridViewSpec
from grid_view_spec.types.wire import is_object_list, is_object_tuple, is_wire_mapping
from grid_view_spec.validate.rules import RULES

BUILTIN_RENDERERS = RULES.names("builtin_renderers")
# These renderers are emitted by the simple-table templates and carry
# structured values that the AG Grid runtime cannot faithfully represent.
SIMPLE_TABLE_RENDERERS = RULES.names("simple_table_renderers")
AG_GRID_RENDERERS = BUILTIN_RENDERERS - SIMPLE_TABLE_RENDERERS

# The codes that no rule reports.
INVALID_WIRE = "INVALID_WIRE"
NON_SERIALIZABLE_VALUE = "NON_SERIALIZABLE_VALUE"


def error(code: str, message: str, path: str = "") -> GridViewDiagnostic:
    return GridViewDiagnostic(severity="error", code=code, path=path, message=message)


def _serializable_leaves(value: object, path: str) -> list[GridViewDiagnostic]:
    """Recurse into a spec value and flag any non-JsonValue leaf (callable/ORM/object)."""
    diagnostics: list[GridViewDiagnostic] = []
    if value is None or isinstance(value, bool | int | float | str):
        return diagnostics
    if is_dataclass(value):
        for field in fields(value):
            diagnostics.extend(
                _serializable_leaves(getattr(value, field.name), f"{path}.{field.name}")
            )
        return diagnostics
    if callable(value):
        diagnostics.append(
            error(
                NON_SERIALIZABLE_VALUE,
                f"callable value at {path} is not JSON-serializable",
                path,
            )
        )
        return diagnostics
    if is_wire_mapping(value):
        for key, item in value.items():
            diagnostics.extend(_serializable_leaves(item, f"{path}.{key}"))
        return diagnostics
    if is_object_list(value):
        for index, item in enumerate(value):
            diagnostics.extend(_serializable_leaves(item, f"{path}[{index}]"))
        return diagnostics
    if is_object_tuple(value):
        for index, item in enumerate(value):
            diagnostics.extend(_serializable_leaves(item, f"{path}[{index}]"))
        return diagnostics
    # Any other object (ORM instance, non-str-keyed dict, arbitrary class) is rejected.
    diagnostics.append(
        error(
            NON_SERIALIZABLE_VALUE,
            f"non-serializable {type(value).__name__} value at {path}",
            path,
        )
    )
    return diagnostics


def wire_policy_diagnostics(spec: GridViewSpec, policy: GridViewPolicy) -> list[GridViewDiagnostic]:
    """Deny what only the host may put in a spec, unless ``policy`` allows it.

    ``mode="raw"`` template blocks, script and style ``assets``, and form or table-edit
    endpoints on another site, nested overlay specs included. For specs that arrive as wire
    JSON. A spec built in Python is host code, so ``validate_spec`` does not apply this.
    """
    return RULES.run("wire_policy", spec, policy)


def validate_spec(spec: GridViewSpec, *, policy: GridViewPolicy | None = None) -> GridViewResult:
    """Run the declared rules, then reject callables, ORM objects, and other non-JSON values."""
    diagnostics = RULES.run("spec", spec, policy or GridViewPolicy())
    diagnostics.extend(_serializable_leaves(spec, "spec"))
    ok = not any(d.severity == "error" for d in diagnostics)
    return GridViewResult(ok=ok, spec=spec, diagnostics=tuple(diagnostics))
