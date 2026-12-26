"""Resolve export table blocks and active column ids."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace

from grid_view_spec.search.plan import parse_query
from grid_view_spec.search.source import RowPage, TableData, read_all_rows
from grid_view_spec.types.export_context import ExportRequestContext
from grid_view_spec.types.json import RowDict
from grid_view_spec.types.spec import GridViewSpec
from grid_view_spec.types.table_v2 import GridViewColumn, GridViewTable
from grid_view_spec.validate.refs import (
    build_block_index,
    collect_layout_block_ids,
    iter_all_blocks,
)


@dataclass(frozen=True, slots=True)
class ResolvedExportTable:
    """One simple table block narrowed for export."""

    table: GridViewTable
    columns: tuple[GridViewColumn, ...]
    rows: tuple[RowDict, ...]


def resolve_export_column_ids(
    table: GridViewTable,
    active_col_ids: Sequence[str] | None,
) -> tuple[str, ...]:
    """The columns of a file: those that the user sees, in their order, else the visible ones.

    A hidden column counts only in a table with column settings, where the user can show it.
    """
    exportable = [col for col in table.columns if col.exportable]
    allowed = {col.id for col in exportable if table.settings or not col.hidden}
    seen = tuple(dict.fromkeys(col_id for col_id in active_col_ids or () if col_id in allowed))
    return seen or tuple(col.id for col in exportable if not col.hidden)


def _pick_table_block(spec: GridViewSpec, table_id: str) -> GridViewTable | None:
    index = build_block_index(spec)
    if table_id:
        block = index.get(table_id)
        if isinstance(block, GridViewTable) and block.backend == "simple":
            return block
        return None
    layout_ids = collect_layout_block_ids(spec)
    for block in iter_all_blocks(spec):
        if (
            isinstance(block, GridViewTable)
            and block.backend == "simple"
            and block.id in layout_ids
        ):
            return block
    for block in iter_all_blocks(spec):
        if isinstance(block, GridViewTable) and block.backend == "simple":
            return block
    return None


def resolve_export_table(
    spec: GridViewSpec,
    page_rows: TableData,
    ctx: ExportRequestContext,
) -> ResolvedExportTable | None:
    """Resolve a simple table block and apply export column selection."""
    table = _pick_table_block(spec, ctx.table_id)
    if table is None:
        return None
    active_ids = resolve_export_column_ids(table, ctx.export_col_ids())
    by_id = {col.id: col for col in table.columns}
    columns = tuple(by_id[col_id] for col_id in active_ids if col_id in by_id)
    data = table.rows or page_rows
    plan = parse_query(table, ctx.query, locale=ctx.locale, search_columns=columns)
    # The project made its footer row for all rows, or for the rows of a RowPage.
    is_part = bool(plan.filters) and not isinstance(data, RowPage)
    narrowed = replace(table, columns=columns, footer=None if is_part else table.footer)
    rows = read_all_rows(data, plan, ctx.max_rows)
    return ResolvedExportTable(table=narrowed, columns=columns, rows=rows)
