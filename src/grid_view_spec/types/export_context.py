"""Normalized export query state, shared by render and export."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field

from grid_view_spec.types.host import DEFAULT_MAX_ROWS

EXPORT_COLS_PARAM = "export_cols"
SEARCH_COLS_PARAM = "search_cols"
COLS_PARAM = "cols"
Q_PARAM = "q"
COL_FILTERS_PARAM = "col_q"

_EXPORT_QUERY_KEYS = frozenset(
    {
        "builder",
        "subtitle",
        Q_PARAM,
        COL_FILTERS_PARAM,
        EXPORT_COLS_PARAM,
        SEARCH_COLS_PARAM,
        COLS_PARAM,
        "filters",
        "sort",
        "startRow",
        "endRow",
        "pageState",
    }
)


def _empty_query() -> dict[str, str]:
    return {}


@dataclass(frozen=True, slots=True)
class ExportRequestContext:
    """Normalized export query state — no framework imports."""

    query: Mapping[str, str] = field(default_factory=_empty_query)
    subtitle: str = ""
    table_id: str = ""
    builder: str = ""
    title: str = ""
    locale: str = ""  # of the numbers in the rows
    max_rows: int | None = DEFAULT_MAX_ROWS

    def builder_key(self) -> str:
        return self.builder.strip()

    def search_query(self) -> str:
        return (self.query.get(Q_PARAM) or "").strip()

    def export_col_ids(self, *, param: str = EXPORT_COLS_PARAM) -> tuple[str, ...]:
        raw = (self.query.get(param) or "").strip()
        if not raw:
            for fallback in (SEARCH_COLS_PARAM, COLS_PARAM):
                raw = (self.query.get(fallback) or "").strip()
                if raw:
                    break
        if not raw:
            return ()
        return tuple(item.strip() for item in raw.split(",") if item.strip())

    def filter_param(self, param: str) -> str:
        return (self.query.get(param) or "").strip()

    def column_filters_raw(self) -> str:
        return (self.query.get(COL_FILTERS_PARAM) or "").strip()
