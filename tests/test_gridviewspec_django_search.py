"""A plan gives the same rows from a queryset as from rows in memory."""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import replace
from datetime import UTC, datetime

import pytest
from django.contrib.auth.models import Group, Permission, User
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import BadRequest
from django.db.models import Count, DecimalField, F, QuerySet, Value
from django.db.models.functions import Cast, NullIf
from pytest_django.fixtures import DjangoAssertNumQueries

from grid_view_spec.backends import django as django_backend
from grid_view_spec.backends.django.facets import queryset_value_counts
from grid_view_spec.backends.django.search import (
    ColumnSource,
    QuerySource,
    apply_queryset_search,
    select_queryset,
)
from grid_view_spec.search import InvalidQueryError, parse_query, select_rows
from grid_view_spec.search.facets import count_row_values
from grid_view_spec.search.plan import QueryPlan
from grid_view_spec.types import GridViewColumn, GridViewTable
from grid_view_spec.types.json import RowDict


def test_django_backend_lazy_exports_are_available() -> None:
    assert callable(django_backend.load_lazy_block)
    assert callable(django_backend.render_lazy_block_response)


# sku, name, price, status code, is active, tags
_PRODUCTS = (
    ("northwind", "Northwind Down Bag", "329.00", "new", True, ("sale", "warm")),
    ("ridgeline", "Ridgeline Tent", "469.00", "old", True, ("sale",)),
    ("packable", "Packable Pillow", "34.50", "used", False, ()),
    ("bivy", " Featherlite Tent ", "", "", False, ("light", "new sale")),
    ("dash", "—", "0.00", "old", True, ()),
    ("debt", "-", "-50.00", "new", True, ("warm",)),
)
_NOTES = {
    "northwind": "Straße 5",
    "ridgeline": "İstanbul (İx)",
    "packable": "AB 12",
    "debt": "x\ty",
    "bivy": "Київ та Львів",
}
_LABELS = {"Новий": "new", "Старий": ("old", "used")}
_COLUMNS = (
    GridViewColumn(id="sku", label="SKU"),
    GridViewColumn(id="name", label="Product"),
    GridViewColumn(id="price", label="Price", type="currency"),
    GridViewColumn(id="status", label="Status"),
    GridViewColumn(id="active", label="Active"),
    GridViewColumn(id="tags", label="Tags"),
    GridViewColumn(id="note", label="Note"),
    GridViewColumn(id="computed", label="Computed"),
)
_TABLE = GridViewTable(id="products", backend="ag_grid", columns=_COLUMNS)
_SOURCES = {
    "sku": ColumnSource("username"),
    "name": ColumnSource("last_name"),
    "price": ColumnSource("price"),
    "status": ColumnSource("email", _LABELS),
    "active": ColumnSource("is_active"),
    "tags": ColumnSource("groups__name"),
    "note": ColumnSource("password"),
}
_ALL = tuple(product[0] for product in _PRODUCTS)
_NOTHING: tuple[str, ...] = ()


@pytest.fixture
def products(db: None) -> QuerySet[User]:
    for sku, name, price, status, active, tags in _PRODUCTS:
        user = User.objects.create(
            username=sku,
            last_name=name,
            first_name=price,
            email=status,
            is_active=active,
            password=_NOTES.get(sku, ""),
        )
        user.groups.set(Group.objects.get_or_create(name=tag)[0] for tag in tags)
    price_field = DecimalField(max_digits=10, decimal_places=2, null=True)
    price = Cast(NullIf("first_name", Value("")), price_field)
    return User.objects.annotate(price=price)


def _rows() -> list[RowDict]:
    words = {"new": "Новий", "old": "Старий", "used": "Старий", "": ""}
    return [
        {
            "sku": sku,
            "name": name,
            "price": price,
            "status": words[status],
            "active": active,
            "tags": list(tags),
            "note": _NOTES.get(sku, ""),
        }
        for sku, name, price, status, active, tags in _PRODUCTS
    ]


def _plan(query: Mapping[str, object]) -> QueryPlan:
    params = {
        key: item if isinstance(item, str) else json.dumps(item) for key, item in query.items()
    }
    return parse_query(_TABLE, params, locale="en", search_columns=_COLUMNS[:-1])


def _expression(**expressions: str) -> dict[str, object]:
    return {
        "filters": {
            name: {"filterType": "cm-expr", "expr": text} for name, text in expressions.items()
        }
    }


def _text(condition: str, text: str, column: str = "name") -> dict[str, object]:
    return {"filters": {column: {"filterType": "text", "type": condition, "filter": text}}}


def _sort(*columns: str) -> dict[str, object]:
    return {
        "sort": [
            {"colId": name.lstrip("-"), "sort": "desc" if name[0] == "-" else "asc"}
            for name in columns
        ]
    }


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ({}, _ALL),
        ({"q": "product:tent+price:>300"}, ("ridgeline",)),
        ({"q": "price:30..329"}, ("northwind", "packable")),
        ({"q": "product:t.nt / product:("}, _NOTHING),
        ({"q": "price:=34.5"}, ("packable",)),
        ({"q": "price:<0"}, ("debt",)),
        ({"q": ">300"}, ("northwind", "ridgeline")),
        ({"q": ">100+<400"}, ("northwind",)),
        ({"q": "product:^north,product:pillow$"}, ("northwind", "packable")),
        ({"q": "product:^north+product:bag$"}, ("northwind",)),
        ({"q": "^north+bag$"}, ("northwind",)),
        ({"q": "-^ridge"}, ("northwind", "packable", "bivy", "dash", "debt")),
        ({"q": '">300"'}, _NOTHING),
        ({"q": "product:bag$"}, ("northwind",)),
        ({"q": "feather%"}, ("bivy",)),
        ({"q": "%line tent%"}, ("ridgeline",)),
        ({"q": "downbag"}, ("northwind",)),
        ({"q": "tent+-price:>300"}, ("bivy",)),
        ({"q": "price:!>100"}, ("packable", "bivy", "dash", "debt")),
        ({"q": "!30..400"}, ("ridgeline", "bivy", "dash", "debt")),
        ({"q": "!tent"}, ("northwind", "packable", "dash", "debt")),
        ({"q": "sku:tent"}, _NOTHING),
        ({"q": "unknown:tent"}, _NOTHING),
        ({"q": ">cheap"}, _NOTHING),
        ({"q": "%"}, _ALL),
        ({"q": "%%"}, _ALL),
        ({"q": ",,"}, _ALL),
        ({"q": '-""'}, _ALL),
        ({"q": "price:<=" + "9" * 30}, ("northwind", "ridgeline", "packable", "dash", "debt")),
        # letters with a longer folded form, by their own spelling
        ({"q": "straße"}, ("northwind",)),
        ({"q": "İSTANBUL"}, ("ridgeline",)),
        (_expression(note='"straße 5"'), ("northwind",)),
        (_expression(note="^straße"), ("northwind",)),
        (_expression(note="aße 5$"), ("northwind",)),
        (_text("equals", "straße 5", "note"), ("northwind",)),
        (_text("endsWith", "(İx)", "note"), ("ridgeline",)),
        # the case of all letters
        ({"q": "КИЇВ"}, ("bivy",)),
        (_expression(note="^київ"), ("bivy",)),
        (_expression(note="^львів,київ$"), _NOTHING),
        # no character of a text has a meaning of its own
        ({"q": "note:İ.tan / note:(İ / note:n_rth"}, ("ridgeline",)),
        (_expression(note='"İ.tanbul ("'), _NOTHING),
        (_expression(note='"İ.tan"'), _NOTHING),
        (_expression(note="^İ.tan"), _NOTHING),
        (_expression(note="İ..$"), _NOTHING),
        (_expression(sku="n_rth%"), _NOTHING),
        # a word ignores spaces, but no tab
        ({"q": "note:ab12 / note:xy"}, ("packable",)),
        # a relation with several values
        ({"q": "sale"}, ("northwind", "ridgeline", "bivy")),
        ({"q": "tags:sale+tags:warm"}, ("northwind",)),
        ({"q": "-tags:sale"}, ("packable", "dash", "debt")),
        ({"filters": {"tags": {"values": ["sale", "warm"]}}}, ("northwind", "ridgeline", "debt")),
        ({"filters": {"tags": {"mode": "empty"}}}, ("packable", "dash")),
        # words for stored codes
        ({"q": "стар"}, ("ridgeline", "packable", "dash")),
        ({"q": "used"}, _NOTHING),
        ({"q": "active:false"}, ("packable", "bivy")),
        (_expression(status="Нов%"), ("northwind", "debt")),
        (_expression(status="!новий"), ("ridgeline", "packable", "bivy", "dash")),
        ({"filters": {"status": {"values": ["Старий"]}}}, ("ridgeline", "packable", "dash")),
        ({"filters": {"status": {"mode": "empty"}}}, ("bivy",)),
        ({"filters": {"status": {"values": ["old"]}}}, _NOTHING),  # no cell shows the code
        ({"filters": {"active": {"values": ["False"]}}}, ("packable", "bivy")),
        ({"filters": {"active": {"values": ["false"]}}}, ("packable", "bivy")),
        # column filters
        (_expression(name="tent,bag"), ("northwind", "ridgeline", "bivy")),
        (_expression(name="^feather"), ("bivy",)),
        (_expression(name="tent$"), ("ridgeline", "bivy")),
        (_expression(price=">100"), ("northwind", "ridgeline")),
        (_expression(price="329"), ("northwind",)),
        ({"filters": {"price": {"mode": "empty", "numeric": False}}}, ("bivy", "dash")),
        (
            {"filters": {"price": {"mode": "non_empty"}}},
            ("northwind", "ridgeline", "packable", "debt"),
        ),
        ({"filters": {"name": {"mode": "empty"}}}, ("dash", "debt")),
        ({"filters": {"name": {"values": ["Featherlite Tent", "Nobody"]}}}, ("bivy",)),
        ({"filters": {"name": {"values": []}}}, _NOTHING),
        ({"filters": {"price": {"values": ["34.50", "329.00"]}}}, ("northwind", "packable")),
        (_text("contains", "TENT"), ("ridgeline", "bivy")),
        (_text("notContains", "tent"), ("northwind", "packable", "dash", "debt")),
        (_text("equals", "featherlite tent"), ("bivy",)),
        (_text("notEqual", "ridgeline tent"), ("northwind", "packable", "bivy", "dash", "debt")),
        (_text("startsWith", "feather"), ("bivy",)),
        (_text("endsWith", "bag"), ("northwind",)),
        ({"filters": {"unknown": {"mode": "empty"}}}, _ALL),
        # order: blanks last in both directions, equal rows as they were
        (_sort("price"), ("debt", "dash", "packable", "northwind", "ridgeline", "bivy")),
        (_sort("-price"), ("ridgeline", "northwind", "packable", "dash", "debt", "bivy")),
        (_sort("name"), ("bivy", "northwind", "packable", "ridgeline", "dash", "debt")),
        (_sort("-name"), ("ridgeline", "packable", "northwind", "bivy", "dash", "debt")),
        (_sort("status"), ("northwind", "debt", "ridgeline", "packable", "dash", "bivy")),
        (_sort("-status", "-sku"), ("ridgeline", "packable", "dash", "northwind", "debt", "bivy")),
        (_sort("-tags"), ("debt", "northwind", "ridgeline", "bivy", "packable", "dash")),
        (_sort("active", "sku"), ("bivy", "packable", "dash", "debt", "northwind", "ridgeline")),
        (_sort("computed"), _ALL),
    ],
)
def test_the_database_selects_the_rows_of_the_memory(
    products: QuerySet[User], query: Mapping[str, object], expected: tuple[str, ...]
) -> None:
    plan = _plan(query)
    assert tuple(str(row["sku"]) for row in select_rows(_rows(), plan)) == expected
    found = select_queryset(products, plan, _SOURCES)
    assert tuple(found.values_list("username", flat=True)) == expected


@pytest.mark.parametrize(
    ("query", "message"),
    [
        ({"filters": {"price": {"values": ["x"]}}}, "price: a value of the wrong type"),
        ({"filters": {"id": {"values": ["9" * 30]}}}, "id: a value of the wrong type"),
        ({"filters": {"id": {"values": ["45.5"]}}}, "id: a value of the wrong type"),
        ({"filters": {"joined": {"values": ["yesterday"]}}}, "joined: a value of the wrong type"),
        (
            {"filters": {"joined": {"values": ["9999-12-31T23:59:59-12:00"]}}},
            "joined: a value of the wrong type",
        ),
        ({"filters": {"active": {"values": ["maybe"]}}}, "active: a value of the wrong type"),
        (_expression(price=">x"), "price: a comparison needs a number"),
        (_expression(name=">5"), "name: a comparison needs a number"),
        (_expression(joined=">2024"), "joined: a comparison needs a number"),
        ({"q": "product:>5"}, "name: a comparison needs a number"),
        ({"filters": {"computed": {"mode": "empty"}}}, "computed: the server cannot filter"),
        ({"q": "a\0b"}, "NUL"),
        ({"filters": {"name": {"values": ["a\0b"]}}}, "NUL"),
    ],
)
def test_a_query_that_the_database_cannot_answer_is_a_bad_request(
    products: QuerySet[User],
    django_assert_num_queries: DjangoAssertNumQueries,
    query: Mapping[str, object],
    message: str,
) -> None:
    extra = (GridViewColumn(id="id", label="Id"), GridViewColumn(id="joined", label="Joined"))
    params = {
        key: item if isinstance(item, str) else json.dumps(item) for key, item in query.items()
    }
    plan = parse_query(replace(_TABLE, columns=(*_COLUMNS, *extra)), params, locale="en")
    sources = _SOURCES | {"id": ColumnSource("id"), "joined": ColumnSource("date_joined")}
    with django_assert_num_queries(0), pytest.raises(InvalidQueryError, match=message) as caught:
        list(select_queryset(products, plan, sources))
    assert isinstance(caught.value, BadRequest)  # 400 also from a view of the project


def test_a_page_costs_two_queries_and_no_distinct(
    products: QuerySet[User], django_assert_num_queries: DjangoAssertNumQueries
) -> None:
    plan = _plan({"q": "e", "filters": {"price": {"mode": "non_empty"}}, **_sort("name")})
    found = select_queryset(products, plan, _SOURCES)
    with django_assert_num_queries(2) as queries:
        assert (len(found[:2]), found.count()) == (2, 4)
    assert not any("DISTINCT" in query["sql"] for query in queries)
    plan = _plan(_expression(sku="e", name="!pillow"))
    assert "SELECT" not in str(select_queryset(products, plan, _SOURCES).query)[len("SELECT") :]


@pytest.mark.parametrize("order", [(), ("last_name",), ("-is_active", "price")])
@pytest.mark.parametrize("query", [{}, _sort("active"), _sort("tags", "status")])
def test_all_pages_together_hold_each_row_once(
    products: QuerySet[User], order: tuple[str, ...], query: Mapping[str, object]
) -> None:
    found = select_queryset(products.order_by(*order), _plan(query), _SOURCES)
    pages = [
        sku
        for start in range(6)
        for sku in found.values_list("username", flat=True)[start : start + 1]
    ]
    assert sorted(pages) == sorted(_ALL)


def test_equal_rows_keep_the_order_of_the_project(products: QuerySet[User]) -> None:
    def skus(qs: QuerySet[User], *columns: str) -> tuple[str, ...]:
        return tuple(
            select_queryset(qs, _plan(_sort(*columns)), _SOURCES).values_list("username", flat=True)
        )

    newest = products.order_by("-id")
    assert skus(newest) == _ALL[::-1]
    assert skus(newest, "active") == ("bivy", "packable", "debt", "dash", "ridgeline", "northwind")
    # reverse() turns around the order of the project, not that of the visitor
    turned = products.order_by("id").reverse()
    assert skus(turned, "active") == skus(newest, "active")
    assert skus(turned, "-price")[-1] == "bivy"
    # the order of Meta counts too
    kind = ContentType.objects.get_for_model(User)
    Permission.objects.create(content_type=kind, codename="aa", name="The newest is first")
    names = [str(item) for item in Permission.objects.filter(content_type=kind)]
    table = GridViewTable(id="p", columns=(GridViewColumn(id="kind", label="Kind"),))
    plan = parse_query(table, {"sort": '[{"colId": "kind", "sort": "asc"}]'})
    found = select_queryset(
        Permission.objects.filter(content_type=kind),
        plan,
        {"kind": ColumnSource("content_type__model")},
    )
    assert [str(item) for item in found] == names


def test_groups_and_values_of_the_project_stay_whole(products: QuerySet[User]) -> None:
    table = GridViewTable(id="g", columns=(GridViewColumn(id="active", label="Active"),))
    plan = parse_query(table, {"sort": '[{"colId": "active", "sort": "desc"}]'})
    groups = products.order_by().values("is_active").annotate(number=Count("pk"))
    sources = {"active": ColumnSource("is_active")}
    assert list(select_queryset(groups, plan, sources)) == [
        {"is_active": True, "number": 4},
        {"is_active": False, "number": 2},
    ]
    distinct = products.order_by().values("is_active").distinct()
    assert len(select_queryset(distinct, plan, sources)) == 2
    with pytest.raises(TypeError, match="slice"):
        select_queryset(products[:2], plan, sources)


def test_the_search_of_field_names_only_filters(products: QuerySet[User]) -> None:
    def search(query: str, *fields: str) -> list[str]:
        found = apply_queryset_search(products.order_by("-username"), query, fields=fields)
        return [user.username for user in found]

    assert search("tent/pillow", "last_name", "username") == ["ridgeline", "packable", "bivy"]
    assert search("sale", "groups__name") == ["ridgeline", "northwind", "bivy"]
    assert search(">300", "last_name", "price") == ["ridgeline", "northwind"]
    assert search(">300", "last_name") == []
    assert search("", "last_name") == sorted(_ALL, reverse=True)
    words = apply_queryset_search(products, "новий", fields={"status": _SOURCES["status"]})
    assert words.count() == 2
    counts = words.values("is_active").annotate(number=Count("pk"))
    assert list(counts) == [{"is_active": True, "number": 2}]


def test_a_value_of_a_list_finds_the_rows_that_it_counts(products: QuerySet[User]) -> None:
    User.objects.filter(username="dash").update(last_login=datetime(2024, 5, 3, 10, 30, tzinfo=UTC))
    sources = _SOURCES | {"seen": ColumnSource("last_login"), "id": ColumnSource("id")}
    columns = (
        *_COLUMNS,
        GridViewColumn(id="seen", label="Seen"),
        GridViewColumn(id="id", label="Id"),
    )
    table = GridViewTable(id="t", columns=columns)
    # the join of a filter of the project repeats rows, and its order would count one for each name
    joined = products.filter(groups__name__in=("sale", "warm")).order_by("groups__name")
    expected = {
        "name": {"Northwind Down Bag": 1, "Ridgeline Tent": 1},
        "status": {"Новий": 2, "Старий": 1},
        "active": {"True": 3},
    }
    for name, counts in expected.items():
        assert queryset_value_counts(joined, sources[name]) == counts
    # a record with two values of one word counts once
    one_word = ColumnSource("groups__name", {"Season": ("sale", "warm")})
    assert queryset_value_counts(joined, one_word) == {"Season": joined.distinct().count()}
    hidden = products.alias(code=F("email"))
    assert queryset_value_counts(hidden, ColumnSource("code", _LABELS)) == {"Новий": 2, "Старий": 3}
    with pytest.raises(BadRequest, match="n: a computed total"):
        queryset_value_counts(products.annotate(n=Count("groups")), "n")
    with_total = products.annotate(n=Count("groups"))
    assert queryset_value_counts(with_total, "is_active") == {"True": 4, "False": 2}
    for name, source in sources.items():
        counts = queryset_value_counts(products, source)
        assert counts
        for text, number in counts.items():
            plan = parse_query(table, {"col_q": json.dumps({name: {"values": [text]}})})
            assert select_queryset(products, plan, sources).count() == number, (name, text)
    rows: list[RowDict] = [
        {"v": 45.0},
        {"v": True},
        {"v": ["a", "a", " b "]},
        {"v": "—"},
        {"v": None},
    ]
    counts = count_row_values(rows, "v")
    assert counts == {"45.0": 1, "True": 1, "a": 1, "b": 1}
    table = GridViewTable(id="t", columns=(GridViewColumn(id="v", label="V"),))
    for text in counts:
        plan = parse_query(table, {"col_q": json.dumps({"v": {"values": [text]}})})
        assert len(select_rows(rows, plan)) == 1


def test_a_source_reads_the_rows_of_a_plan(
    products: QuerySet[User], django_assert_num_queries: DjangoAssertNumQueries
) -> None:
    def row(user: User) -> RowDict:
        return {"sku": user.username}

    source = QuerySource(products, _SOURCES, row)
    plan = _plan({"q": "tent"})
    with django_assert_num_queries(2):
        assert source.count(plan) == 2
        assert list(source.rows(plan)) == [{"sku": "ridgeline"}, {"sku": "bivy"}]
    values = QuerySource(products.values(sku=F("username")), _SOURCES, dict)
    assert list(values.rows(plan)) == [{"sku": "ridgeline"}, {"sku": "bivy"}]


def test_a_phrase_over_two_columns_is_found_in_memory_only(products: QuerySet[User]) -> None:
    """The documented difference: the database searches a phrase inside one column."""
    table = replace(_TABLE, columns=_COLUMNS[:2])
    plan = parse_query(table, {"q": "northwind Northwind"})
    assert [row["sku"] for row in select_rows(_rows(), plan)] == ["northwind"]
    assert not select_queryset(products, plan, _SOURCES).exists()
