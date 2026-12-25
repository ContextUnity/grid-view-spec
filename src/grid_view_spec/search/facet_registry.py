"""Registry of per-grid facet sources backing the column-dictionary endpoint.

Framework-agnostic, like the loader registry in :mod:`grid_view_spec.hosts.lazy`, so
both the Django dictionary view and a Starlette route (forge) can resolve a grid's
filtered source at request time.

A host registers, per grid id, how to obtain:

- ``schema(ctx)`` — the grid's ``GridViewFilter`` schema for the request.
- ``apply_filters(ctx, exclude)`` — the source (Django ``QuerySet`` or a row
  ``Sequence``) filtered by every active filter + search **except** ``exclude``.
  ``exclude`` is the facet ``param`` (toolbar facet) or the column ``field``
  (AG-Grid column set-filter); the host omits whichever it matches.

Registered callbacks receive the request context as ``object``: the registry is
shared by every host, so a callback that needs a concrete request type narrows
it with ``isinstance``.

:func:`dictionary_values` counts distinct values: rows with
:func:`grid_view_spec.search.facets.count_row_values`, any other source with the
counter that the host passes
(:func:`grid_view_spec.backends.django.facets.queryset_value_counts` for the ORM).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING, Generic, TypeVar

from grid_view_spec.search.facets import FacetQuerySet, count_row_values, field_for_filter
from grid_view_spec.types.filters_v2 import GridViewFilter

if TYPE_CHECKING:
    from grid_view_spec.types.json import RowDict

Ctx = TypeVar("Ctx")


class FacetSourceNotFoundError(LookupError):
    """Raised when a grid id has no registered facet source."""


@dataclass(frozen=True)
class FacetSource(Generic[Ctx]):
    """How to obtain a grid's faceting inputs at request time."""

    schema: Callable[[Ctx], Sequence[GridViewFilter]]
    # Returns a Django QuerySet (ORM hosts) or a Sequence[RowDict] (row hosts).
    apply_filters: Callable[[Ctx, str | None], FacetQuerySet | Sequence[RowDict]]
    field_for: Callable[[GridViewFilter], str] = field_for_filter
    # Maps an AG-Grid column field id to the value path used for counting
    # (ORM lookup for querysets, row key for rows). Identity by default; hosts
    # whose column ids differ from data paths (e.g. "brand" → "brand__name")
    # override it.
    column_field: Callable[[str], str] = lambda field: field
    is_orm: bool = True


_SOURCES: dict[str, FacetSource[object]] = {}


def register_facet_source(grid_id: str, source: FacetSource[object]) -> None:
    """Register the facet source for ``grid_id`` (used by the dictionary endpoint)."""
    _SOURCES[grid_id] = source


def get_facet_source(grid_id: str) -> FacetSource[object]:
    if grid_id not in _SOURCES:
        raise FacetSourceNotFoundError(f"Unknown facet source: {grid_id!r}")
    return _SOURCES[grid_id]


def clear_facet_sources() -> None:
    _SOURCES.clear()


def exclude_for_field(
    source: FacetSource[Ctx], schema: Sequence[GridViewFilter], field: str
) -> str:
    """Resolve the ``exclude`` token for a column ``field``.

    If a toolbar facet maps to the same data field, exclude that facet's param so
    toolbar and column views agree; otherwise exclude the raw field (column filter).
    """
    for filter_def in schema:
        if source.field_for(filter_def) == field:
            return filter_def.param
    return field


def dictionary_values(
    grid_id: str,
    field: str,
    ctx: object,
    *,
    count_queryset: Callable[[FacetQuerySet, str], Mapping[str, int]] | None = None,
) -> list[dict[str, str | int]]:
    """Distinct values with counts for one column under every other active filter.

    An unknown grid, an empty grid id, and an empty field have no values.
    """
    grid_id, field = grid_id.strip(), field.strip()
    if not grid_id or not field or grid_id not in _SOURCES:
        return []
    source = _SOURCES[grid_id]
    exclude = exclude_for_field(source, tuple(source.schema(ctx)), field)
    filtered = source.apply_filters(ctx, exclude)
    column = source.column_field(field)
    if isinstance(filtered, Sequence):
        counts: Mapping[str, int] = count_row_values(filtered, column)
    elif count_queryset is not None:
        counts = count_queryset(filtered, column)
    else:
        raise TypeError(f"facet source {grid_id!r} must return a sequence of rows on this host")
    return [
        {"value": value, "count": count}
        for value, count in sorted(counts.items(), key=lambda kv: kv[0].lower())
    ]


__all__ = [
    "FacetSource",
    "FacetSourceNotFoundError",
    "clear_facet_sources",
    "dictionary_values",
    "exclude_for_field",
    "get_facet_source",
    "register_facet_source",
]
