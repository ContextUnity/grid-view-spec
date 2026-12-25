"""In-memory row filtering (``q`` + ``col_q``) for rendering and export."""

from __future__ import annotations

import json
from collections.abc import Sequence

from grid_view_spec.search.column import parse_column_filters
from grid_view_spec.search.column_meta import column_filter_wire
from grid_view_spec.search.column_scope import ColumnSearchMeta
from grid_view_spec.search.contract import SearchProfile, resolve_search_profile
from grid_view_spec.search.engine import (
    ColumnFilterEntry,
    match_column_filter,
    match_set_filter,
    match_toolbar_query,
)
from grid_view_spec.search.smart import tokenize_smart_query
from grid_view_spec.search.term_match import term_is_expression
from grid_view_spec.types.export_context import ExportRequestContext
from grid_view_spec.types.json import RowDict
from grid_view_spec.types.table_v2 import GridViewColumn, GridViewTable
from grid_view_spec.types.wire import is_object_list


def _cell_text(row: RowDict, column: GridViewColumn) -> str:
    field = column.field or column.id
    value = row.get(field)
    if value in (None, ""):
        return ""
    return str(value).strip()


def _attr_text(row: RowDict, key: str) -> str:
    value = row.get(key)
    return "" if value is None else str(value).strip()


def _row_matches_column_filter(
    row: RowDict, column: GridViewColumn, entry: ColumnFilterEntry
) -> bool:
    """Match one cell as the browser does: same cell text, tokens, and column profile."""
    field = column.field or column.id
    wire = column_filter_wire(column)
    profile = resolve_search_profile("default" if wire == "nosearch" else wire)
    sort_text = _attr_text(row, f"{field}__sort_val") or _cell_text(row, column)
    export_text = _attr_text(row, f"{field}__export_raw") or _cell_text(row, column)

    if isinstance(entry, str):
        numeric_query = term_is_expression(entry) or any(
            term_is_expression(item["term"])
            for group in tokenize_smart_query(entry)
            for item in group
        )
        text = export_text if numeric_query else sort_text
        return match_column_filter(text, entry, profile=profile)

    any_token = column.extra.get("filter_match") == "any_token"
    tokens: list[str] | None = None
    if any_token and wire == "list":
        try:
            parsed: object = json.loads(str(row.get(f"{field}__filter_tokens", "[]")))
        except json.JSONDecodeError:
            parsed = None
        if is_object_list(parsed):
            tokens = [str(item) for item in parsed]
    return match_set_filter(
        sort_text,
        entry,
        tokens=tokens,
        match="any_token" if any_token else "exact",
        numeric=profile == SearchProfile.NUMERIC,
    )


def _row_matches_search(row: RowDict, table: GridViewTable, query: str) -> bool:
    # Use the shared smart-search matcher (same semantics as the client's toolbar
    # search: space-insensitive, OR groups, +/- terms, column scoping). The old
    # naive substring diverged from the browser, so export/PDF showed different rows.
    searchable = [col for col in table.columns if col.searchable] or list(table.columns)
    cells: list[str] = []
    cells_by_key: dict[str, str] = {}
    columns: list[ColumnSearchMeta] = []
    for col in searchable:
        key = col.field or col.id
        text = _cell_text(row, col)
        cells.append(text)
        cells_by_key[key] = text
        columns.append({"key": key, "label": col.label})
    haystack = " ".join(cell for cell in cells if cell)
    return match_toolbar_query(
        haystack, query, cells=cells, cells_by_key=cells_by_key, columns=columns
    )


def filter_rows_for_export(
    rows: Sequence[RowDict],
    table: GridViewTable,
    ctx: ExportRequestContext,
    *,
    search_table: GridViewTable | None = None,
) -> tuple[RowDict, ...]:
    """Apply ``col_q`` then toolbar ``q`` — same order as live SimpleTable export.

    ``col_q`` reads every column of ``table``; ``q`` searches the columns of
    ``search_table`` (the exported columns) when given.
    """
    result = list(rows)
    col_filters = parse_column_filters(ctx.column_filters_raw())
    if col_filters:
        by_id = {col.id: col for col in table.columns}
        by_field = {col.field or col.id: col for col in table.columns}
        filtered: list[RowDict] = []
        for row in rows:
            if row.get("__section__"):
                continue
            keep = True
            for key, entry in col_filters.items():
                col = by_id.get(key) or by_field.get(key)
                if col is None:
                    continue
                if not _row_matches_column_filter(row, col, entry):
                    keep = False
                    break
            if keep:
                filtered.append(row)
        result = filtered
    search = ctx.search_query()
    if search:
        result = [row for row in result if _row_matches_search(row, search_table or table, search)]
    return tuple(result)
