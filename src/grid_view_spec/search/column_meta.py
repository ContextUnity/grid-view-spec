"""Minimal column metadata for search contract binding."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from grid_view_spec.types.json import RowDict
from grid_view_spec.types.table_v2 import GridViewColumn

ColumnFilter = Literal["default", "text", "numeric", "nosearch", "list"]
ColumnFilterWire = Literal["auto", "default", "text", "numeric", "nosearch", "list"]
FilterMatch = Literal["exact", "any_token"]


@dataclass
class Column:
    key: str
    searchable: bool = True
    column_filter: ColumnFilterWire = "default"
    filter_match: FilterMatch = "exact"

    def get_value(self, row: RowDict) -> object:
        return row.get(self.key)

    def get_filter_tokens(self, value: object, row: RowDict) -> tuple[str, ...]:
        _ = row
        if value in (None, ""):
            return ()
        return (str(value),)

    def get_sort_value(self, value: object, row: RowDict) -> str:
        _ = row
        if value in (None, ""):
            return ""
        return str(value)


def column_filter_wire(column: GridViewColumn) -> str:
    """Map ``GridViewColumn.filter`` to the DOM column-filter wire kind.

    A column with no typed ``filter`` still exposes the generic expression filter,
    unless it is also non-searchable — in which case it has no column-filter UI at
    all (``"nosearch"``), the v2 way to express "this column is not filterable".
    """
    filt = column.filter
    if filt is None:
        return "default" if column.searchable else "nosearch"
    if filt.type == "set":
        return "list"
    if filt.type == "number":
        return "numeric"
    if filt.type == "text":
        return "text"
    return "default"
