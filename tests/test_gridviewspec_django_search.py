"""Django backend search adapter tests."""

from __future__ import annotations

import pytest
from django.contrib.auth.models import User
from django.db.models import DecimalField, Q, Value
from django.db.models.functions import Cast, NullIf
from django.test import RequestFactory

from grid_view_spec.backends import django as django_backend
from grid_view_spec.backends.django import search as django_search
from grid_view_spec.backends.django.queryset_search import (
    apply_simple_queryset_search,
    apply_smart_queryset_search,
)
from grid_view_spec.search.column_scope import ColumnSearchMeta
from grid_view_spec.search.engine import match_toolbar_query
from grid_view_spec.types import GridViewColumn

pytest.importorskip("django")


class _RecordingQuerySet:
    def __init__(self) -> None:
        self.filters: list[Q] = []

    def filter(self, q: Q) -> _RecordingQuerySet:
        self.filters.append(q)
        return self


def test_search_public_api_excludes_typevar() -> None:
    assert "QuerySetLike" not in django_search.__all__
    assert "apply_queryset_search" in django_search.__all__
    assert "parse_column_filters_from_request" in django_search.__all__


def test_apply_queryset_search_delegates_to_smart_engine() -> None:
    qs = _RecordingQuerySet()
    django_search.apply_queryset_search(qs, "alpha/beta", fields=("name",))
    assert len(qs.filters) == 1
    assert qs.filters[0].connector == Q.OR


def test_apply_queryset_search_forwards_term_q() -> None:
    qs = _RecordingQuerySet()
    django_search.apply_queryset_search(
        qs,
        "needle",
        fields=("name",),
        term_q=lambda term: Q(custom_field__icontains=term),
    )
    assert len(qs.filters) == 1
    assert "custom_field__icontains" in str(qs.filters[0])


def test_apply_simple_queryset_search_and_terms() -> None:
    qs = _RecordingQuerySet()
    apply_simple_queryset_search(qs, "alpha beta", fields=("name", "code"))
    assert len(qs.filters) == 1
    assert qs.filters[0].connector == Q.AND


def test_smart_and_simple_search_diverge_for_or_syntax() -> None:
    smart_qs = _RecordingQuerySet()
    simple_qs = _RecordingQuerySet()
    apply_smart_queryset_search(smart_qs, "alpha/beta", fields=("name",))
    apply_simple_queryset_search(simple_qs, "alpha/beta", fields=("name",))
    assert smart_qs.filters[0].connector != simple_qs.filters[0].connector


def test_parse_column_filters_from_request() -> None:
    request = RequestFactory().get("/page/?col_q=%7B%22name%22%3A%22a%22%7D")
    filters = django_search.parse_column_filters_from_request(request)
    assert filters["name"] == "a"


def test_django_backend_lazy_exports_are_available() -> None:
    assert callable(django_backend.load_lazy_block)
    assert callable(django_backend.render_lazy_block_response)


_PRODUCTS = (
    ("northwind", "Northwind Down Bag", "329.00"),
    ("ridgeline", "Ridgeline Tent", "469.00"),
    ("packable", "Packable Pillow", "34.50"),
    ("bivy", "Featherlite Tent", ""),
)
_COLUMNS = (
    GridViewColumn(id="sku", label="SKU"),
    GridViewColumn(id="name", label="Product"),
    GridViewColumn(id="price", label="Price", type="currency"),
    GridViewColumn(id="computed", label="Computed"),
)
_NOTHING: set[str] = set()
_FIELD_MAP = {"sku": "username", "name": "last_name", "price": "price"}


def _memory_search(query: str) -> set[str]:
    columns: list[ColumnSearchMeta] = [
        {"key": col.id, "label": col.label} for col in _COLUMNS if col.id in _FIELD_MAP
    ]
    found: set[str] = set()
    for sku, name, price in _PRODUCTS:
        cells = {"sku": sku, "name": name, "price": price}
        values = list(cells.values())
        if match_toolbar_query(
            " ".join(values), query, cells=values, cells_by_key=cells, columns=columns
        ):
            found.add(sku)
    return found


def _database_search(query: str) -> set[str]:
    User.objects.bulk_create(
        User(username=sku, last_name=name, first_name=price) for sku, name, price in _PRODUCTS
    )
    price = Cast(
        NullIf("first_name", Value("")), DecimalField(max_digits=10, decimal_places=2, null=True)
    )
    qs = django_search.apply_queryset_search(
        User.objects.annotate(price=price), query, columns=_COLUMNS, field_map=_FIELD_MAP
    )
    return set(qs.values_list("username", flat=True))


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("", {"northwind", "ridgeline", "packable", "bivy"}),
        ("product:tent+price:>300", {"ridgeline"}),
        ("price:30..329", {"northwind", "packable"}),
        ("price:=34.5", {"packable"}),
        (">300", {"northwind", "ridgeline"}),
        (">100+<400", {"northwind"}),
        ("product:^north,product:pillow$", {"northwind", "packable"}),
        ("product:^north+product:bag$", {"northwind"}),
        ("^north+bag$", {"northwind"}),
        ("-^ridge", {"northwind", "packable", "bivy"}),
        ('">300"', _NOTHING),
        ("product:bag$", {"northwind"}),
        ("feather%", {"bivy"}),
        ("%line tent%", {"ridgeline"}),
        ("downbag", {"northwind"}),
        ("tent+-price:>300", {"bivy"}),
        ("price:!>100", {"packable", "bivy"}),
        ("!30..400", {"ridgeline", "bivy"}),
        ("!tent", {"northwind", "packable"}),
        ("sku:tent", _NOTHING),
        ("unknown:tent", _NOTHING),
        ("price:>cheap", _NOTHING),
        ("%", _NOTHING),
        ("price:>" + "9" * 400, _NOTHING),
        ("price:<=" + "9" * 30, {"northwind", "ridgeline", "packable"}),
    ],
)
def test_column_search_matches_in_memory_search(query: str, expected: set[str]) -> None:
    assert _database_search(query) == expected
    assert _memory_search(query) == expected


def test_search_rejects_ambiguous_targets() -> None:
    qs = _RecordingQuerySet()
    with pytest.raises(ValueError, match="columns"):
        django_search.apply_queryset_search(qs, "x")
    with pytest.raises(ValueError, match="columns"):
        django_search.apply_queryset_search(qs, "x", fields=("name",), columns=_COLUMNS)
    with pytest.raises(ValueError, match="columns"):
        django_search.apply_queryset_search(qs, "x", fields=("name",), field_map=_FIELD_MAP)
    with pytest.raises(ValueError, match="columns"):
        django_search.apply_queryset_search(qs, "x", columns=_COLUMNS, term_q=lambda term: Q())
    assert qs.filters == []
