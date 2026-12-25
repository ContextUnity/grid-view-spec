"""Catalog sections derived from the typed contract: enums, rules, diagnostic codes."""

from __future__ import annotations

from grid_view_spec.mcp.a2ui import UNKNOWN_PATCH_OP
from grid_view_spec.mcp.envelope import INVALID_TOOL_WIRE
from grid_view_spec.mcp.examples import UNKNOWN_EXAMPLE_CASE
from grid_view_spec.mcp.schema import UNKNOWN_SCHEMA_TARGET
from grid_view_spec.render.a2ui import PATCH_CODES
from grid_view_spec.types.content import GRIDVIEW_CHART_TYPES
from grid_view_spec.types.form import GRIDVIEW_FIELD_TYPES, GRIDVIEW_VALIDATOR_KINDS
from grid_view_spec.types.table_v2 import (
    GRIDVIEW_COLUMN_TYPES,
    GRIDVIEW_EDITOR_TYPES,
    GRIDVIEW_TABLE_EDIT_MODES,
    GRIDVIEW_TABLE_SEARCH_MODES,
)
from grid_view_spec.validate.rules import RULES
from grid_view_spec.validate.validate import (
    AG_GRID_RENDERERS,
    BUILTIN_RENDERERS,
    INVALID_WIRE,
    NON_SERIALIZABLE_VALUE,
)

# Codes outside ``validate_spec``, with their meaning.
MCP_CODES: dict[str, str] = {
    INVALID_TOOL_WIRE: "the wire object could not be decoded; message names the field and value",
    UNKNOWN_SCHEMA_TARGET: "gridview_schema target is not in schema_targets",
    UNKNOWN_EXAMPLE_CASE: "gridview_examples case is not in example_cases",
    UNKNOWN_PATCH_OP: "gridview_apply_patch op is not a supported A2UI operation",
    INVALID_WIRE: "the patched spec is nested too deeply, or spec_from_wire could not decode it",
    **PATCH_CODES,
}

EDITOR_VALIDATOR_KINDS: tuple[str, ...] = (
    "required",
    "min",
    "max",
    "min_length",
    "max_length",
    "pattern",
)

CONTRACT_RULES: tuple[str, ...] = (
    (
        "search_mode on GridViewTable: global = toolbar search + per-column filters; "
        "toolbar = toolbar search only; column = per-column filters only; "
        "disabled = neither is rendered"
    ),
    (
        "inline editing: GridViewTable.edit (mode cell|row, commit_endpoint XOR "
        "commit_callback) + GridViewColumn.editable; GridViewColumn.editor selects the "
        "control, and without it the editor follows the column type "
        "(number/currency → number, date → date, boolean → checkbox, else text)"
    ),
    (
        "a select editor requires options (value, label); display_field names the row "
        "field holding the option label, empty_label adds an empty choice; column.extra "
        "is not read for editors"
    ),
    (
        "edit commit: one request per changed row. commit_endpoint receives POST JSON "
        "{row_id, values, old_values} plus the changed fields at top level ({id} in the "
        "URL is the row id) and answers {status: 'ok', row?} or an error with message|detail; "
        "commit_callback names a function registered with GridView.registerCommit, called "
        "with {gridId, rowId, changes: [{columnId, field, oldValue, newValue}]}; it returns "
        "false to reject or {row} to refresh the row"
    ),
    (
        "both table backends share the editor and commit contract; edit.confirm adds "
        "Edit/Done row buttons on the simple backend only"
    ),
    (
        "row_action.params values may hold {field} placeholders resolved per row; the "
        "runtime passes them to the action handler as ctx.params"
    ),
    (
        "currency: GridViewConfig.currency_formatter is the spec-wide default; "
        "a column or KPI item currency_formatter overrides it"
    ),
    (
        "charts: options.echarts_theme auto|light|dark (auto follows data-theme / the dark "
        "class on <html>); options.group_by + options.aggregate build series from table rows"
    ),
    (
        "enum fields reject unknown values: gridview_validate answers invalid_wire naming "
        "the field and the accepted values"
    ),
)


def enums() -> dict[str, list[str]]:
    return {
        "GridViewTable.search_mode": sorted(GRIDVIEW_TABLE_SEARCH_MODES),
        "GridViewTableEdit.mode": sorted(GRIDVIEW_TABLE_EDIT_MODES),
        "GridViewEditor.type": sorted(GRIDVIEW_EDITOR_TYPES),
        "GridViewEditor.validators.kind": list(EDITOR_VALIDATOR_KINDS),
        "GridViewColumn.type": sorted(GRIDVIEW_COLUMN_TYPES),
        "GridViewColumn.renderer": sorted(BUILTIN_RENDERERS),
        "GridViewColumn.renderer (ag_grid)": sorted(AG_GRID_RENDERERS),
        "GridViewChart.type": sorted(GRIDVIEW_CHART_TYPES),
        "GridViewField.type": sorted(GRIDVIEW_FIELD_TYPES),
        "GridViewValidator.kind": sorted(GRIDVIEW_VALIDATOR_KINDS),
    }


def diagnostic_codes() -> dict[str, list[str] | dict[str, str]]:
    """Every code a tool can answer with."""
    declared = frozenset[str]().union(*RULES.codes.values())
    return {
        "validate": sorted({*declared, NON_SERIALIZABLE_VALUE}),
        "tool": dict(MCP_CODES),
    }
