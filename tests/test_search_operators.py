"""The query plan and the rows that it selects, also against the examples of the browser code."""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path
from typing import Literal, NotRequired, TypedDict

import pytest

from grid_view_spec.search import InvalidQueryError, parse_query, select_rows
from grid_view_spec.types.filters_v2 import GridViewFilter
from grid_view_spec.types.formatters import CurrencyFormatter
from grid_view_spec.types.json import JsonValue, RowDict
from grid_view_spec.types.table_v2 import GridViewColumn, GridViewTable


def _filter(kind: Literal["set", "text"]) -> GridViewFilter:
    return GridViewFilter(id=kind, label=kind, param=kind, type=kind)


_COLUMNS = (
    GridViewColumn(id="name", label="Name"),
    GridViewColumn(id="price", label="Price", type="number"),
    GridViewColumn(id="tags", label="Tags", filter=_filter("set")),
    GridViewColumn(id="code", label="Code", type="number", filter=_filter("text")),
    GridViewColumn(id="team", label="Team", renderer="chip", extra={"display_key": "title"}),
    GridViewColumn(id="stock", label="Stock", filter=_filter("set"), searchable=False),
    GridViewColumn(id="fixed", label="Fixed", sortable=False, searchable=False),
)
_ROWS: tuple[RowDict, ...] = (
    {
        "id": "a",
        "name": "Item 10",
        "price": 10,
        "tags": ["lab", "xray"],
        "code": "0010",
        "stock": 5.0,
    },
    {"id": "b", "name": "item 9", "price": "", "tags": [], "code": "12", "stock": True},
    {
        "id": "c",
        "name": "",
        "price": 5,
        "tags": "lab",
        "code": "",
        "stock": "2.0",
        "team": [{"title": "Blue"}],
    },
    {"id": "d", "name": "Beta", "price": "45 р.", "price__sort_val": 7, "tags": ["ct"]},
    {"id": "e", "name": "item 9", "price": "5 / 25", "tags": "-", "fixed": "x"},
)


def _select(
    query: dict[str, JsonValue],
    rows: Sequence[RowDict] = _ROWS,
    columns: tuple[GridViewColumn, ...] = _COLUMNS,
    *,
    locale: str = "",
) -> tuple[str, str]:
    """The ids of the selected rows and the state of the plan; a value that is no text is JSON."""
    texts = {key: v if isinstance(v, str) else json.dumps(v) for key, v in query.items()}
    backend = "ag_grid" if "filters" in query else "simple"
    table = GridViewTable(id="t", columns=columns, backend=backend)
    plan = parse_query(table, texts, locale=locale)
    return "".join(str(row.get("id", "")) for row in select_rows(rows, plan)), plan.state


def _sort(*keys: str) -> list[JsonValue]:
    return [{"colId": key.strip("-"), "sort": "desc" if key[0] == "-" else "asc"} for key in keys]


def _expr(column: str, expr: str, *, numeric: bool) -> dict[str, JsonValue]:
    return {"filters": {column: {"filterType": "cm-expr", "expr": expr, "numeric": numeric}}}


def _text_filter(condition: str, text: str) -> dict[str, JsonValue]:
    return {"filters": {"name": {"filterType": "text", "type": condition, "filter": text}}}


@pytest.mark.parametrize(
    ("query", "ids", "state"),
    [
        ({}, "abcde", "ready"),
        ({"q": "item"}, "abe", "ready"),
        ({"q": "^item"}, "abe", "ready"),
        ({"q": "10$"}, "a", "ready"),
        ({"q": "!item"}, "cd", "ready"),
        ({"q": "-!item"}, "abe", "ready"),
        ({"q": "beta,blue"}, "cd", "ready"),
        ({"q": "team:blue"}, "c", "ready"),
        ({"q": "x"}, "a", "ready"),  # ``fixed`` of the last row is not searchable
        # One number of one cell must meet all conditions.
        ({"q": "price:5..6"}, "ce", "ready"),
        ({"q": "price:6..5"}, "ce", "ready"),
        ({"q": ">20+<26"}, "e", "ready"),
        ({"q": "price:!>5"}, "bc", "ready"),
        # Empty terms ask for nothing.
        ({"q": "%%"}, "abcde", "ready"),
        ({"q": ",,"}, "abcde", "ready"),
        ({"q": '-""'}, "abcde", "ready"),
        ({"q": "beta+"}, "d", "ready"),
        # A query that the user is still typing hides no row.
        ({"q": ">"}, "abcde", "incomplete"),
        ({"q": '"abc'}, "abcde", "incomplete"),
        ({"q": "name:"}, "abcde", "incomplete"),
        ({"q": "price:>="}, "abcde", "incomplete"),
        ({"q": "10.."}, "abcde", "incomplete"),
        ({"q": "beta", "col_q": {"price": ">"}}, "d", "incomplete"),
        # The type of the column decides how its filter is read.
        ({"col_q": {"price": "5"}}, "ce", "ready"),
        ({"col_q": {"price": "cheap"}}, "abcde", "not_allowed"),
        ({"col_q": {"price": '"5"'}}, "abcde", "not_allowed"),
        ({"col_q": {"code": ">10"}}, "abcde", "not_allowed"),
        ({"col_q": {"code": "001"}}, "a", "ready"),
        (_expr("name", "5", numeric=True), "", "ready"),
        (_expr("price", "x", numeric=False), "abcde", "not_allowed"),
        ({"col_q": {"unknown": "x", "name": "beta"}}, "d", "ready"),
        # ``__sort_val`` is the number of the cell; its text stays what is shown.
        ({"col_q": {"price": ">6"}}, "ade", "ready"),
        ({"col_q": {"price": "<40"}}, "acde", "ready"),
        ({"col_q": {"price": {"values": ["45 р.", "5 / 25", 5]}}}, "cde", "ready"),
        ({"col_q": {"price": {"values": ["45"]}}}, "", "ready"),
        ({"q": "45"}, "d", "ready"),
        # JSON gives the browser ``5`` for 5.0 and ``true`` for True; both texts choose the cell.
        ({"filters": {"stock": {"values": ["5"]}}}, "a", "ready"),
        ({"filters": {"stock": {"values": ["5.0"]}}}, "a", "ready"),
        ({"filters": {"stock": {"values": ["true"]}}}, "b", "ready"),
        ({"filters": {"stock": {"values": ["True"]}}}, "b", "ready"),
        ({"filters": {"stock": {"values": ["2"]}}}, "", "ready"),
        # A list cell holds several values.
        ({"col_q": {"tags": {"values": ["lab"]}}}, "ac", "ready"),
        ({"col_q": {"tags": "^xray"}}, "a", "ready"),
        ({"col_q": {"tags": "-ct"}}, "abce", "ready"),
        ({"col_q": {"tags": {"mode": "empty"}}}, "be", "ready"),
        ({"col_q": {"tags": {"mode": "non_empty"}}}, "acd", "ready"),
        ({"col_q": {"tags": {"values": []}}}, "", "ready"),
        ({"col_q": {"tags": {"values": [None]}}}, "abcde", "ready"),
        ({"col_q": {"team": {"values": ["Blue"]}}}, "c", "ready"),
        (_text_filter("startsWith", "ITEM"), "abe", "ready"),
        (_text_filter("notContains", "item"), "cd", "ready"),
        (_text_filter("equals", "beta"), "d", "ready"),
        # Blanks last in both directions, equal cells as they were, digits as numbers.
        ({"sort": _sort("name")}, "dbeac", "ready"),
        ({"sort": _sort("-name")}, "abedc", "ready"),
        ({"sort": _sort("price")}, "cdaeb", "ready"),
        ({"sort": _sort("-price")}, "eadcb", "ready"),
        ({"sort": _sort("name", "-price")}, "debac", "ready"),
        ({"sort": _sort("-name", "name")}, "abedc", "ready"),
        ({"sort": _sort("fixed")}, "abcde", "ready"),
        # ``True`` of a row is no number.
        ({"q": "=1"}, "", "ready"),
        ({"sort": _sort("unknown", "price")}, "cdaeb", "ready"),
        ({"sort": "-price"}, "abcde", "ready"),
    ],
)
def test_a_plan_selects_rows(query: dict[str, JsonValue], ids: str, state: str) -> None:
    assert _select(query) == (ids, state)


@pytest.mark.parametrize(
    "query",
    [
        {"col_q": "{"},
        {"col_q": "[" * 100_000},
        {"col_q": ["name"]},
        {"col_q": {"name": 5}},
        {"col_q": {"name": ["x"]}},
        {"col_q": {"name": {"mode": "other"}}},
        {"col_q": {"name": {"values": [{"a": 1}]}}},
        {"col_q": '{"name": "\\ud800"}'},
        {"filters": {"name": {"filterType": "cm-expr", "expr": 5}}},
        {"filters": {"name": {"filterType": "text", "type": "other", "filter": "x"}}},
        {"filters": {"name": {"filterType": "text", "type": ["x"], "filter": "x"}}},
        {"sort": "[5]"},
        {"sort": [{"colId": 5}]},
        {"sort": [{"colId": "name", "sort": "up"}]},
    ],
)
def test_a_plan_refuses_a_value_of_the_wrong_type(query: dict[str, JsonValue]) -> None:
    with pytest.raises(InvalidQueryError):
        _select(query)


@pytest.mark.parametrize(
    "names",
    [
        ["Андрій", "Гай", "Ґанок", "Дім", "Ель", "Єва", "Инна", "Іван", "Їжак", "Йосип", "Яна"],
        ["Azja", "Cud", "Ćwikła", "Dom", "Łódź", "Lublin", "Zabrze", "Zamość", "Żory"],
        ["Apfel", "Äpfel", "Ofen", "Öl", "Straße", "Übung", "Uhr", "Zug"],
        [
            "вул. Шевченка 2",
            "вул. Шевченка 10",
            "вул. Ялтинська 1",
            "Код 12345678901234567890",
            "Код 12345678901234567891",
        ],
        ["1.9", "1.10", "3.9 a", "3.9 B", "3.10", "10 шт", "A-2", "a-10", "№-3", "№-20"],
    ],
    ids=["ukrainian", "polish", "german", "numbers", "codes"],
)
def test_texts_sort_by_the_unicode_order_of_letters(names: list[str]) -> None:
    rows: list[RowDict] = [
        {"name": text, "id": f"{text};"}
        for name in reversed(names)
        for text in (name, name.lower())
    ]
    # Case decides nothing, so both spellings of a name keep their order.
    expected = [f"{text};" for name in names for text in (name, name.lower())]
    assert _select({"sort": _sort("name")}, rows)[0] == "".join(expected)
    # Numbers stand before every text, also before one that starts with a digit.
    mixed: tuple[RowDict, ...] = tuple(
        {"id": key, "name": value} for key, value in zip("abc", ("20px", True, 100), strict=True)
    )
    assert _select({"sort": _sort("name")}, mixed)[0] == "cab"
    # Only the beginning of a very long text is compared.
    long: tuple[RowDict, ...] = tuple({"id": key, "name": "а" * 100_000 + key} for key in "ba")
    assert _select({"sort": _sort("name")}, long)[0] == "ba"


@pytest.mark.parametrize("kind", ["number", "currency"])
def test_amounts_sort_by_the_number_that_the_search_reads(
    kind: Literal["number", "currency"],
) -> None:
    amounts = ("-20 грн", "-5 грн", "007", "7", "07", "9,25 грн", "9,5 грн", "95 грн", "900 грн")
    ordered: tuple[JsonValue, ...] = (
        *amounts,
        "1 200 грн",
        1300,
        "від 1 400 грн",
        "12 500 грн",
        "n/a",
    )
    blank: tuple[JsonValue, ...] = ("-", [""], ["-"], [])
    column = GridViewColumn(id="v", label="V", type=kind)
    table = GridViewTable(id="t", columns=(column,))
    # Every third row first, so that the input is in no order but equal numbers keep theirs.
    cells = [cell for start in range(3) for cell in (*blank, *ordered)[start::3]]
    equal = [cell for cell in cells if cell in ("007", "7", "07")]
    expected = [cell for cell in ordered if cell not in equal]
    expected[2:2] = equal
    rows: list[RowDict] = [{"v": cell} for cell in cells]
    up, down, found = (
        [row["v"] for row in select_rows(rows, parse_query(table, query, locale="uk"))]
        for query in (
            {"sort": '[{"colId": "v", "sort": "asc"}]'},
            {"sort": '[{"colId": "v", "sort": "desc"}]'},
            {"q": ">1000"},
        )
    )
    empty = [cell for cell in cells if cell in blank]
    assert up == [*expected, *empty]
    expected[2 : 2 + len(equal)] = reversed(equal)
    assert down == [*reversed(expected), *empty]
    assert sorted(map(str, found)) == ["1 200 грн", "12 500 грн", "1300", "від 1 400 грн"]


def test_sections_keep_their_rows() -> None:
    rows: tuple[RowDict, ...] = (
        {"id": "a", "name": "9"},
        {"id": "S", "__section__": True, "section_label": "One"},
        {"id": "b", "name": "3"},
        {"id": "c", "name": "2"},
        {"id": "T", "__section__": True, "section_label": "Two"},
        {"id": "d", "name": "1"},
    )
    assert _select({"sort": _sort("name")}, rows)[0] == "aScbTd"
    assert _select({"q": "2..9"}, rows)[0] == "aSbc"
    assert _select({"q": "one"}, rows)[0] == ""


def test_a_plan_without_a_column_keeps_the_other_filters() -> None:
    table = GridViewTable(id="t", columns=_COLUMNS)
    query = {"q": "item", "col_q": '{"price": "10", "tags": {"values": ["lab"]}}'}
    plan = parse_query(table, query)
    for column_id, ids in (("", "abe"), ("price", "a"), ("tags", "a")):
        rows = select_rows(_ROWS, plan.without(column_id))
        assert "".join(str(row["id"]) for row in rows) == (ids if column_id else "a")


@pytest.mark.parametrize(
    ("locale", "formatter", "expected"),
    [("en", "", "a"), ("de", "", "b"), ("", "de-DE", "b"), ("en", "de-DE", "b")],
)
def test_numbers_have_the_locale_of_the_column_or_of_the_data(
    locale: str, formatter: str, expected: str
) -> None:
    column = GridViewColumn(
        id="v",
        label="V",
        type="number",
        currency_formatter=CurrencyFormatter(locale=formatter) if formatter else None,
    )
    rows: tuple[RowDict, ...] = ({"id": "a", "v": "1,234"}, {"id": "b", "v": "1.234"})
    assert _select({"col_q": {"v": ">1000"}}, rows, (column,), locale=locale)[0] == expected
    # The number in the query has the same locale, so a cell always finds itself.
    assert _select({"col_q": {"v": "=1.234"}}, rows, (column,), locale=locale)[0] == "b"
    assert _select({"sort": _sort("-v")}, rows, (column,), locale=locale)[0][0] == expected
    # A stored number has no locale; a cell with several numbers compares its digits.
    mixed: tuple[RowDict, ...] = tuple(
        {"id": key, "v": value}
        for key, value in {"d": "9 / 100", "c": "9 / 25", "b": 2, "a": 1.234}.items()
    )
    assert _select({"sort": _sort("v")}, mixed, (column,), locale=locale)[0] == "abcd"


class _Case(TypedDict):
    id: str
    expect: bool
    query: NotRequired[str]
    cell: NotRequired[JsonValue]
    model: NotRequired[JsonValue]
    tokens: NotRequired[list[JsonValue]]
    haystack: NotRequired[str]
    cells: NotRequired[list[str]]
    columns: NotRequired[list[dict[str, str]]]
    cells_by_key: NotRequired[dict[str, str]]


def _cases(name: str) -> list[_Case]:
    path = Path(__file__).parent / "fixtures" / f"{name}_conformance.json"
    cases: list[_Case] = json.loads(path.read_text("utf-8"))
    return cases


# The browser code finds nothing for a pattern without text; the plan ignores it.
_PYTHON_ANSWERS = {"wildcard_empty_middle": True}


@pytest.mark.parametrize(
    "case",
    [
        pytest.param(case, id=f"{name}-{case['id']}")
        for name in ("filter", "set_filter", "smart_search", "column_scope")
        for case in _cases(name)
    ],
)
def test_python_answers_the_examples_of_the_browser_code(case: _Case) -> None:
    cells: dict[str, JsonValue] = {"cell": case.get("tokens", case.get("cell"))}
    if "cell" not in case:
        texts = case.get("cells", [case.get("haystack", "")])
        by_key = case.get("cells_by_key", {str(i): text for i, text in enumerate(texts)})
        cells = {**by_key}
    labels = {column["key"]: column["label"] for column in case.get("columns", [])}
    columns = tuple(GridViewColumn(id=key, label=labels.get(key, key)) for key in cells)
    query: dict[str, JsonValue] = {"q": case.get("query", "")}
    if "cell" in case:
        query = {"col_q": {"cell": case.get("model", case.get("query"))}}
    ids, state = _select(query, ({"id": "x", **cells},), columns)
    assert state == "ready"
    assert (ids == "x") is _PYTHON_ANSWERS.get(case["id"], case["expect"])
