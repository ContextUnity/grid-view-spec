"""Django ORM facet adapter — counts via ``values(field).annotate(Count)``.

Companion to the framework-agnostic core in :mod:`grid_view_spec.search.facets`.
The caller supplies ``apply_filters(exclude_param)`` returning the queryset
filtered by all active facets + search **except** ``exclude_param`` (exclude-own
faceting). Option building is shared with the row core via
:func:`grid_view_spec.search.facets.build_faceted_options`.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from typing import TYPE_CHECKING, Protocol, TypeGuard

from django.db.models import Count
from grid_view_spec.search.facets import (
    FacetQuerySet,
    compute_facets,
    facet_value,
    field_for_filter,
)

if TYPE_CHECKING:
    from grid_view_spec.types.filters_v2 import GridViewFilter, GridViewFilterOption

__all__ = ["FacetQuerySet", "compute_queryset_facets", "queryset_value_counts"]


class _GroupedRows(Protocol):
    """Result of ``QuerySet.values(field)``, ready to count each group."""

    def annotate(self, **kwargs: Count) -> Iterable[Mapping[str, object]]: ...


def _is_grouped_rows(value: object) -> TypeGuard[_GroupedRows]:
    return callable(getattr(value, "annotate", None))


def queryset_value_counts(qs: FacetQuerySet, field: str) -> dict[str, int]:
    """Distinct value counts for ``field`` via a single grouped DB aggregate."""
    counts: dict[str, int] = {}
    grouped = qs.values(field)
    if not _is_grouped_rows(grouped):
        raise TypeError("a facet source must be a Django QuerySet or a sequence of rows")
    for row in grouped.annotate(_facet_n=Count("pk")):
        key = facet_value(row.get(field))
        if not key:
            continue
        found = row.get("_facet_n")
        counts[key] = counts.get(key, 0) + (found if isinstance(found, int) else 0)
    return counts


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
