"""Render config for ``GridViewTable(backend="ag_grid")``.

Builds the JSON boot config consumed by the frontend ``bootAgGridSpecFromDocument``
(emitted into a ``<script class="cm-ag-grid-spec-config">`` element by the table
template). Documented ``GridViewTable.extra`` keys map to camelCase JS config keys.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from grid_view_spec.render.table_edit import column_editor_config, table_edit_config
from grid_view_spec.search.cells import is_number_column
from grid_view_spec.types.formatters import CurrencyFormatter, DateTimeFormatter
from grid_view_spec.types.json import JsonObject, JsonValue, RowDict, json_script
from grid_view_spec.types.table_v2 import GridViewColumn, GridViewTable


def currency_formatter_config(formatter: CurrencyFormatter) -> JsonObject:
    """Serialize one currency policy for static and dynamic AG Grid columns."""
    config: JsonObject = {
        "currency": formatter.currency,
        "locale": formatter.locale,
        "precision": formatter.precision,
        "showSymbol": formatter.show_symbol,
        "emptyValue": formatter.empty_value,
        "strict": formatter.strict,
    }
    if formatter.symbol_colors:
        config["symbolColors"] = dict(formatter.symbol_colors)
    if formatter.precision_by_currency:
        config["precisionByCurrency"] = dict(formatter.precision_by_currency)
    return config


def date_time_formatter_config(formatter: DateTimeFormatter) -> JsonObject:
    """Serialize one date and time policy for AG Grid columns."""
    return {
        "format": formatter.format,
        "locale": formatter.locale,
        "timezone": formatter.timezone,
        "emptyValue": formatter.empty_value,
        "strict": formatter.strict,
    }


def _ag_filter(col: GridViewColumn, block: GridViewTable) -> object:
    if block.search_mode in ("toolbar", "disabled"):
        return "none"
    default = "smart" if col.filter and col.filter.type == "set" else ""
    return col.extra.get("ag_filter", default)


def _expression_profile(col: GridViewColumn) -> str:
    """The syntax that the header filter takes, by the rule that the search in Python follows."""
    if is_number_column(col):
        return "numeric"
    return "text" if col.filter is not None and col.filter.type == "text" else "default"


def _column_config(col: GridViewColumn, block: GridViewTable) -> dict[str, object]:
    config: dict[str, object] = {
        "id": col.id,
        "field": col.field or col.id,
        "label": col.label,
        "hidden": col.hidden,
        "type": col.type or "text",
        "renderer": col.renderer,
        "editable": col.editable,
        "width": col.width,
        "minWidth": col.min_width,
        "sortable": col.sortable,
        "pinned": col.pinned or "",
        "menuGroup": col.menu_group,
        "agFilter": _ag_filter(col, block),
        "columnFilter": _expression_profile(col),
        "checkboxSelection": bool(col.extra.get("checkbox_selection")),
        "extra": dict(col.extra),
    }
    if not col.searchable:
        config["searchable"] = False
    if col.header_tooltip:
        config["headerTooltip"] = col.header_tooltip
    if editor := column_editor_config(col):
        config["editor"] = editor
    if col.filter is not None and col.filter.type == "set" and col.filter.options:
        config["filterLabels"] = {opt.value: opt.label for opt in col.filter.options}
    if col.currency_formatter is not None:
        config["currencyFormatter"] = currency_formatter_config(col.currency_formatter)
    if col.type in {"date", "datetime"} and col.date_time_formatter is not None:
        config["dateTimeFormatter"] = date_time_formatter_config(col.date_time_formatter)
    return config


def _row_behaviour_config(extra: Mapping[str, object]) -> dict[str, object]:
    """Optional row selection, dragging and sizing keys from ``GridViewTable.extra``."""
    config: dict[str, object] = {}
    if extra.get("row_selection"):
        config["rowSelection"] = extra["row_selection"]
    if extra.get("row_click_selection") == "toggle":
        config["rowClickSelection"] = "toggle"
    if extra.get("row_drag_entire_row"):
        config["rowDragEntireRow"] = True
    if extra.get("row_drag_multi_row"):
        config["rowDragMultiRow"] = True
    if extra.get("fit_columns"):
        config["fitColumns"] = True
    if extra.get("row_height"):
        config["rowHeight"] = extra["row_height"]
    return config


def _only(value: JsonValue, paths: Sequence[Sequence[str]]) -> JsonValue:
    """The parts of a nested object that ``paths`` lead to."""
    if not all(paths):
        return value
    if not isinstance(value, Mapping):
        return None
    return {
        head: _only(value[head], [path[1:] for path in paths if path[0] == head])
        for head in dict.fromkeys(path[0] for path in paths)
        if head in value
    }


def _row_data(block: GridViewTable, rows: Sequence[RowDict]) -> list[dict[str, JsonValue]]:
    """``rows`` with only the fields that a column reads: the page source shows all of them."""
    fields = {col.field or col.id for col in block.columns}
    named = {"id", "is_child"} | fields
    for col in block.columns:
        named.update(value for value in col.extra.values() if isinstance(value, str))
    beside = tuple(f"{field}__" for field in fields)
    used = {
        key
        for key in {key for row in rows for key in row}
        if key in named or key.removesuffix("_currency") in fields or key.startswith(beside)
    }
    # A dot in the field of a column leads into a nested object.
    nested: dict[str, list[list[str]]] = {}
    for head, *path in (field.split(".") for field in fields if "." in field):
        nested.setdefault(head, []).append(path)
    return [
        {
            key: value if key in used else _only(value, nested[key])
            for key, value in row.items()
            if key in used or key in nested
        }
        for row in rows
    ]


def ag_grid_spec_config(
    block: GridViewTable,
    block_id: str,
    *,
    rows: Sequence[RowDict] = (),
    presets: Mapping[str, JsonValue] | None = None,
    searches: Sequence[str] = (),
) -> dict[str, object]:
    """Return the AG-Grid boot config dict for one table block."""
    extra = block.extra or {}
    raw_url_keys = extra.get("url_page_state_keys", [])
    url_page_state_keys: list[str] = (
        [str(key) for key in raw_url_keys] if isinstance(raw_url_keys, (list, tuple)) else []
    )
    config: dict[str, object] = {
        "gridId": block_id,
        "containerId": f"cm-ag-grid-container-{block_id}",
        "groupsOrder": list(block.header.groups_order),
        "columns": [_column_config(col, block) for col in block.columns],
        "presets": dict(presets) if presets is not None else {},
        "syncUrlState": extra.get("sync_url_state", True),
        "urlPageStateKeys": url_page_state_keys,
        "filtersSelector": extra.get("filters_selector", ""),
        "rowCountSelector": extra.get("row_count_selector", ""),
        "xlsxExportSelector": extra.get("xlsx_export_selector", ""),
        "cacheBlockSize": extra.get("cache_block_size", 100),
    }
    if extra.get("columns_var"):
        config["columnsVar"] = extra["columns_var"]
    if block.datasource:
        config["datasourceUrl"] = str(block.datasource.endpoint)
    elif rows and not extra.get("columns_var") and block.column_source is None:
        config["rows"] = _row_data(block, rows)
    if extra.get("dictionary_url"):
        config["dictionaryUrl"] = str(extra["dictionary_url"])
    if block.loading_label:
        config["loadingLabel"] = block.loading_label
    if block.column_source is not None:
        src = block.column_source
        config["columnSource"] = {
            "endpoint": src.endpoint,
            "method": src.method,
            "dependsOn": list(src.depends_on),
            "params": dict(src.params),
            "anchor": src.anchor,
        }
    config.update(_row_behaviour_config(extra))
    if searches:
        config["searches"] = list(searches)
    edit = table_edit_config(block)
    if edit is not None:
        config["edit"] = edit
    return config


def ag_grid_spec_config_json(
    block: GridViewTable,
    block_id: str,
    *,
    rows: Sequence[RowDict] = (),
    presets: Mapping[str, JsonValue] | None = None,
    searches: Sequence[str] = (),
) -> str:
    """Serialize :func:`ag_grid_spec_config` to a JSON string for the template."""
    config = ag_grid_spec_config(block, block_id, rows=rows, presets=presets, searches=searches)
    return json_script(config)
