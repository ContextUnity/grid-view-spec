"""Render-time reference helpers — reuses validate block indexing."""

from __future__ import annotations

from grid_view_spec.types.spec import GridViewSpec
from grid_view_spec.types.table_v2 import GridViewTable
from grid_view_spec.validate.refs import build_block_index


def table_block(spec: GridViewSpec, table_id: str) -> GridViewTable | None:
    block = build_block_index(spec).get(table_id)
    return block if isinstance(block, GridViewTable) else None
