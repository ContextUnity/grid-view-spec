"""The rows that a project gives for a table: a list, a source, or one finished page."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import Protocol, TypeAlias

from grid_view_spec.search.plan import QueryPlan
from grid_view_spec.search.rows import select_rows
from grid_view_spec.types.json import RowDict


class TooManyRowsError(ValueError):
    """A source holds more rows for this request than ``max_rows`` allows."""


@dataclass(frozen=True, slots=True)
class RowPage:
    """Rows that the project has searched, filtered, and sorted itself; ``total`` counts all."""

    rows: Sequence[RowDict]
    total: int


class RowSource(Protocol):
    """Rows that a database filters and sorts, such as ``QuerySource`` on Django."""

    def count(self, plan: QueryPlan, /) -> int: ...

    def rows(self, plan: QueryPlan, /) -> Iterable[RowDict]: ...


TableData: TypeAlias = Sequence[RowDict] | RowSource | RowPage


def read_all_rows(data: TableData, plan: QueryPlan, max_rows: int | None) -> tuple[RowDict, ...]:
    """Every row that meets ``plan``; an incomplete answer is an error."""
    if isinstance(data, RowPage):
        if len(data.rows) < data.total:
            raise ValueError(
                f"RowPage holds {len(data.rows)} of {data.total} rows; an export needs all of them"
            )
        return tuple(data.rows)
    if isinstance(data, Sequence):
        return select_rows(data, plan)
    if max_rows is not None and (total := data.count(plan)) > max_rows:
        raise TooManyRowsError(f"{total} rows match; an export holds at most {max_rows}")
    return tuple(data.rows(plan))
