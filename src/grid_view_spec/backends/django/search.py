"""Django ORM ``Q`` and ``HttpRequest`` search helpers for host pages."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from typing import TYPE_CHECKING

from django.db.models import Q
from django.http import HttpRequest
from grid_view_spec.backends.django.queryset_search import (
    QuerySetLike,
    apply_column_queryset_search,
    apply_smart_queryset_search,
)
from grid_view_spec.search.column import parse_column_filters
from grid_view_spec.search.params import COL_FILTERS_PARAM

if TYPE_CHECKING:
    from grid_view_spec.search.engine import ColumnFilterEntry
    from grid_view_spec.types.table_v2 import GridViewColumn

__all__ = [
    "apply_queryset_search",
    "parse_column_filters_from_request",
]


def apply_queryset_search(
    qs: QuerySetLike,
    query: str,
    *,
    fields: Sequence[str] | None = None,
    columns: Sequence[GridViewColumn] | None = None,
    field_map: Mapping[str, str] | None = None,
    term_q: Callable[[str], Q] | None = None,
) -> QuerySetLike:
    """Apply the toolbar search ``q`` to *qs*.

    *columns* gives the full syntax: labels scope a term and column types admit numeric
    comparisons. *field_map* maps a column id to its ORM path and leaves out the columns it
    does not name. *fields* lists bare ORM paths and supports words and combiners only,
    unless *term_q* translates each term.
    """
    if columns is not None:
        if fields is not None or term_q is not None:
            raise ValueError("columns cannot be combined with fields or term_q")
        return apply_column_queryset_search(qs, query, columns=columns, field_map=field_map)
    if fields is None or field_map is not None:
        raise ValueError("pass columns (with an optional field_map) or fields")
    return apply_smart_queryset_search(
        qs,
        query,
        fields=tuple(fields),
        term_q=term_q,
    )


def parse_column_filters_from_request(
    request: HttpRequest | None,
) -> dict[str, ColumnFilterEntry]:
    if request is None:
        return {}
    return parse_column_filters(request.GET.get(COL_FILTERS_PARAM))
