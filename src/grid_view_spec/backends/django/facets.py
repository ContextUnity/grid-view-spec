"""Django ORM facet adapter — counts via ``values(field).annotate(Count)``.

Companion to the framework-agnostic core in :mod:`grid_view_spec.search.facets`.
The caller supplies ``apply_filters(exclude_param)`` returning the queryset
filtered by all active facets + search **except** ``exclude_param`` (exclude-own
faceting). Option building is shared with the row core via
:func:`grid_view_spec.search.facets.build_faceted_options`.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Sequence
from typing import TYPE_CHECKING, TypeGuard

from django.db.models import Count, F, Model, QuerySet
from grid_view_spec.backends.django.search import BadQueryError, ColumnSource, repeats_rows
from grid_view_spec.search.facets import (
    FacetQuerySet,
    compute_facets,
    facet_values,
    field_for_filter,
)

if TYPE_CHECKING:
    from grid_view_spec.types.filters_v2 import GridViewFilter, GridViewFilterOption

__all__ = ["FacetQuerySet", "compute_queryset_facets", "queryset_value_counts"]


def _is_queryset(value: object) -> TypeGuard[QuerySet[Model]]:
    return isinstance(value, QuerySet)


def queryset_value_counts(qs: FacetQuerySet, field: str | ColumnSource) -> dict[str, int]:
    """Count the records that have each value, by one grouped query.

    A :class:`ColumnSource` counts by the words of its labels.
    """
    if not _is_queryset(qs):
        raise TypeError("a facet source must be a Django QuerySet or a sequence of rows")
    source = field if isinstance(field, ColumnSource) else ColumnSource(field)
    computed = qs.query.annotations.get(source.path)
    if computed is not None and (computed.contains_aggregate or computed.contains_over_clause):
        raise BadQueryError(f"{source.path}: a computed total has no value list")
    words = source.words()
    groups = qs.order_by().values(_facet=F(source.path))  # an order would be a part of each group
    counted = groups.annotate(_facet_n=Count("pk", distinct=repeats_rows(groups.query)))
    counts: Counter[str] = Counter()
    for value, found in counted.values_list("_facet", "_facet_n"):
        for text in facet_values(words.get(value, value) if words else value):
            counts[text] += found
    return dict(counts)


def compute_queryset_facets(
    schema: Sequence[GridViewFilter],
    *,
    apply_filters: Callable[[str | None], FacetQuerySet],
    field_for: Callable[[GridViewFilter], str] = field_for_filter,
    keep_zero: bool = True,
) -> dict[str, tuple[GridViewFilterOption, ...]]:
    """Compute faceted options + counts per facet from Django querysets.

    ``apply_filters(exclude_param)`` must return the queryset filtered by every
    active facet + search except ``exclude_param``. Returns a mapping of
    ``filter.param`` → counted options, for facetable filters only.
    """
    return compute_facets(
        schema,
        apply_filters=apply_filters,
        count_values=queryset_value_counts,
        field_for=field_for,
        keep_zero=keep_zero,
    )
