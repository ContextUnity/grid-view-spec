"""Comprehensive tests for CurrencyFormatter, wire decoding, rendering, and safety."""

from __future__ import annotations

import dataclasses
import json
import math
import re
from decimal import Decimal
from pathlib import Path
from typing import Literal

import pytest
from django.test import RequestFactory
from django.utils import translation
from pytest_django.fixtures import SettingsWrapper

from grid_view_spec.backends.django.host import DjangoGridViewHost
from grid_view_spec.backends.fragment.html import render_block_fragment
from grid_view_spec.export.payload import build_export_payload
from grid_view_spec.hosts.memory import InMemoryHost
from grid_view_spec.render import build_render_context, render_grid_view_spec
from grid_view_spec.render.ag_grid import ag_grid_spec_config
from grid_view_spec.render.bind import resolve_kpi_value
from grid_view_spec.render.charts_bind import resolve_chart_data
from grid_view_spec.search import parse_query, select_rows
from grid_view_spec.types.chart_server import ChartSpec, ChartType, KpiAggregate
from grid_view_spec.types.content import ColumnFormat, GridViewKpi, KpiSpec
from grid_view_spec.types.date_time_formatter import DateTimeFormatter
from grid_view_spec.types.export_context import ExportRequestContext
from grid_view_spec.types.formatters import CurrencyFormatter
from grid_view_spec.types.host import GridViewHost, GridViewHostConfig
from grid_view_spec.types.json import JsonObject, JsonValue, RowDict
from grid_view_spec.types.layout import GridViewArea, GridViewLayout
from grid_view_spec.types.numbers import numbers_in_text, read_number
from grid_view_spec.types.spec import GridViewSpec
from grid_view_spec.types.spec_meta import GridViewConfig
from grid_view_spec.types.table_v2 import GridViewColumn, GridViewTable, GridViewTableFooter
from grid_view_spec.validate.validate import validate_spec
from grid_view_spec.validate.wire import WireError, spec_to_wire
from grid_view_spec.wire_decode import decode_column, decode_currency_formatter, decode_spec

# --- 1. Contract & Instantiation ----------------------------------------------


def test_default_instantiation() -> None:
    formatter = CurrencyFormatter()
    assert formatter.currency == "UAH"
    assert formatter.locale == "uk-UA"
    assert formatter.precision == 2
    assert formatter.show_symbol is True
    assert formatter.empty_value == "—"
    assert formatter.strict is False


def test_custom_instantiation() -> None:
    formatter = CurrencyFormatter(
        currency="USD",
        locale="en-US",
        precision=0,
        show_symbol=False,
        empty_value="",
        strict=True,
    )
    assert formatter.currency == "USD"
    assert formatter.locale == "en-US"
    assert formatter.precision == 0
    assert formatter.show_symbol is False
    assert formatter.empty_value == ""
    assert formatter.strict is True


def test_frozen_immutability() -> None:
    formatter = CurrencyFormatter()
    with pytest.raises(dataclasses.FrozenInstanceError):
        setattr(formatter, "currency", "EUR")


# --- 2. Safety & Zero-Exception Battery ----------------------------------------


@pytest.mark.parametrize(
    "invalid_input",
    [
        None,
        "",
        "   ",
        "\t\n",
        True,
        False,
        float("nan"),
        math.nan,
        Decimal("NaN"),
        Decimal("-NaN"),
        float("inf"),
        float("-inf"),
        Decimal("Infinity"),
        Decimal("-Infinity"),
        "invalid_text",
        "foo123",
        "NaN",
        "null",
        "undefined",
        object(),
        [],
        [100],
        {"amount": 100},
        (1, 2),
    ],
)
def test_safety_invalid_inputs_return_empty_value(invalid_input: object) -> None:
    formatter = CurrencyFormatter()
    assert formatter.format(invalid_input) == "—"
    assert formatter(invalid_input) == "—"


def test_custom_empty_value_override() -> None:
    formatter = CurrencyFormatter(empty_value="N/A")
    assert formatter.format(None) == "N/A"


# --- 3. Strict Mode & String Normalization ------------------------------------


def test_strict_mode_rejects_strings() -> None:
    strict_formatter = CurrencyFormatter(strict=True)
    lenient_formatter = CurrencyFormatter(strict=False)

    assert strict_formatter.format("1234.50") == "—"
    assert strict_formatter.format(1234.50) == "1 234,50 ₴"

    assert lenient_formatter.format("1234.50") == "1 234,50 ₴"
    assert lenient_formatter.format("1 234,50 ₴") == "1 234,50 ₴"


@pytest.mark.parametrize(
    ("locale", "currency", "raw_string", "expected"),
    [
        # en-US: comma is grouping, dot is decimal
        ("en-US", "USD", "1,234", "$1,234.00"),
        ("en-US", "USD", "1,234.50", "$1,234.50"),
        ("en-US", "USD", "1,234,567.89", "$1,234,567.89"),
        ("en-US", "USD", "1,23", "$1.23"),
        ("en-US", "USD", "9007199254740993", "$9,007,199,254,740,993.00"),
        # de-DE: dot is grouping, comma is decimal
        ("de-DE", "EUR", "1.234", "1.234,00 €"),
        ("de-DE", "EUR", "1.234,50", "1.234,50 €"),
        ("de-DE", "EUR", "1.234.567,89", "1.234.567,89 €"),
        # uk-UA: space is grouping, comma is decimal
        ("uk-UA", "UAH", "  1250.75  ", "1 250,75 ₴"),
        ("uk-UA", "UAH", "1 234", "1 234,00 ₴"),
        ("uk-UA", "UAH", "1 234,50", "1 234,50 ₴"),
        ("uk-UA", "UAH", "1 234 567,89", "1 234 567,89 ₴"),
        ("uk-UA", "UAH", "1 250,75 ₴", "1 250,75 ₴"),
        ("uk-UA", "UAH", "$ 500.00", "500,00 ₴"),
        ("uk-UA", "UAH", "100 USD", "100,00 ₴"),
    ],
)
def test_lenient_string_normalization_valid(
    locale: str,
    currency: str,
    raw_string: str,
    expected: str,
) -> None:
    formatter = CurrencyFormatter(currency=currency, locale=locale)
    assert formatter.format(raw_string) == expected


@pytest.mark.parametrize(
    ("locale", "currency", "malformed_string"),
    [
        # Malformed group widths (en-US comma grouping)
        ("en-US", "USD", "12,34,56"),
        ("en-US", "USD", "1,2,3"),
        # Malformed group widths (de-DE dot grouping)
        ("de-DE", "EUR", "1.2.3"),
        ("de-DE", "EUR", "12.34.56"),
        # Malformed space grouping (uk-UA)
        ("uk-UA", "UAH", "12 34 56"),
        ("uk-UA", "UAH", "1 2 3"),
        ("uk-UA", "UAH", "1 234, 50"),
        ("uk-UA", "UAH", "1 234,5 0"),
        # Multiple leading signs
        ("uk-UA", "UAH", "--12"),
        ("uk-UA", "UAH", "+-12"),
        ("en-US", "USD", "--100"),
    ],
)
def test_lenient_string_normalization_malformed_rejected(
    locale: str,
    currency: str,
    malformed_string: str,
) -> None:
    formatter = CurrencyFormatter(currency=currency, locale=locale, empty_value="—")
    assert formatter.format(malformed_string) == "—"


# --- 4. Locales & Formatting Invariants ---------------------------------------


@pytest.mark.parametrize(
    ("locale", "currency", "amount", "expected"),
    [
        ("uk-UA", "UAH", 1234567.89, "1 234 567,89 ₴"),
        ("uk-UA", "UAH", -50.5, "-50,50 ₴"),
        ("uk-UA", "UAH", 0, "0,00 ₴"),
        ("en-US", "USD", 1234567.89, "$1,234,567.89"),
        ("en-US", "USD", -50.5, "-$50.50"),
        ("de-DE", "EUR", 1234567.89, "1.234.567,89 €"),
        ("de-DE", "EUR", -10, "-10,00 €"),
        ("pl-PL", "PLN", 1234.5, "1 234,50 zł"),
        ("fr-FR", "EUR", 1234.5, "1 234,50 €"),
        ("ja-JP", "JPY", 1234, "¥1,234"),
    ],
)
def test_locale_formatting_rules(
    locale: str,
    currency: str,
    amount: float | int,
    expected: str,
) -> None:
    precision = 0 if currency == "JPY" else 2
    formatter = CurrencyFormatter(currency=currency, locale=locale, precision=precision)
    assert formatter.format(amount) == expected


def test_precision_handling_and_rounding() -> None:
    f_zero = CurrencyFormatter(currency="USD", locale="en-US", precision=0)
    assert f_zero.format(1234.4) == "$1,234"
    assert f_zero.format(1234.5) == "$1,235"  # ROUND_HALF_UP

    f_four = CurrencyFormatter(currency="USD", locale="en-US", precision=4)
    assert f_four.format(12.34567) == "$12.3457"


def test_show_symbol_toggle() -> None:
    f_no_sym = CurrencyFormatter(currency="UAH", locale="uk-UA", show_symbol=False)
    assert f_no_sym.format(1234.5) == "1 234,50"
    assert f_no_sym.format(-1234.5) == "-1 234,50"


# --- 5. Wire Decoding & Spec Roundtrip ----------------------------------------


def test_decode_currency_formatter_valid() -> None:
    raw = {
        "currency": "EUR",
        "locale": "de-DE",
        "precision": 3,
        "show_symbol": False,
        "empty_value": "N/A",
        "strict": True,
    }
    decoded = decode_currency_formatter(raw)
    assert decoded.currency == "EUR"
    assert decoded.locale == "de-DE"
    assert decoded.precision == 3
    assert decoded.show_symbol is False
    assert decoded.empty_value == "N/A"
    assert decoded.strict is True


def test_decode_currency_formatter_bounds() -> None:
    assert decode_currency_formatter({"precision": 99}).precision == 2


@pytest.mark.parametrize(
    ("formatter", "path"),
    (("not a map", "currency_formatter"), ({"precision": True}, "currency_formatter.precision")),
)
def test_decode_column_refuses_a_malformed_currency_formatter(formatter: object, path: str) -> None:
    column: dict[str, object] = {"id": "price", "label": "Price"}
    assert decode_column({**column, "currency_formatter": None}).currency_formatter is None
    with pytest.raises(WireError) as refused:
        decode_column({**column, "currency_formatter": formatter})
    assert refused.value.path == path


def test_decode_column_with_currency_formatter() -> None:
    col = decode_column(
        {
            "id": "price",
            "label": "Price",
            "type": "currency",
            "currency_formatter": {
                "currency": "USD",
                "locale": "en-US",
                "precision": 2,
            },
        }
    )
    assert col.currency_formatter is not None
    assert col.currency_formatter.currency == "USD"
    assert col.currency_formatter.locale == "en-US"


@pytest.mark.parametrize("empty_value", ["—", "", "N/A"])
def test_spec_to_wire_and_decode_roundtrip(empty_value: str) -> None:
    formatter = CurrencyFormatter(
        currency="USD",
        locale="en-US",
        precision=2,
        show_symbol=True,
        empty_value=empty_value,
        strict=True,
    )
    table = GridViewTable(
        id="prices_table",
        columns=(
            GridViewColumn(
                id="amount",
                label="Amount",
                type="currency",
                currency_formatter=formatter,
            ),
        ),
    )
    spec = GridViewSpec(id="prices_spec", blocks=(table,))
    wire = spec_to_wire(spec)
    decoded = decode_spec(wire)
    assert decoded == spec
    decoded_table = decoded.blocks[0]
    assert isinstance(decoded_table, GridViewTable)
    assert decoded_table.columns[0].currency_formatter is not None
    assert decoded_table.columns[0].currency_formatter.empty_value == empty_value


# --- 6. Rendering Integration -------------------------------------------------


def test_ag_grid_spec_config_serializes_currency_formatter() -> None:
    table = GridViewTable(
        id="prices_table",
        columns=(
            GridViewColumn(
                id="amount",
                label="Amount",
                type="currency",
                currency_formatter=CurrencyFormatter(
                    currency="USD",
                    locale="en-US",
                    precision=2,
                    show_symbol=False,
                ),
            ),
            GridViewColumn(id="plain", label="Plain", type="text"),
        ),
    )
    config = ag_grid_spec_config(table, "prices_table")
    assert config["columns"] == [
        {
            "id": "amount",
            "field": "amount",
            "label": "Amount",
            "hidden": False,
            "type": "currency",
            "renderer": "",
            "editable": False,
            "width": "",
            "minWidth": "",
            "sortable": True,
            "pinned": "",
            "menuGroup": "",
            "agFilter": "",
            "columnFilter": "numeric",
            "checkboxSelection": False,
            "extra": {},
            "currencyFormatter": {
                "currency": "USD",
                "locale": "en-US",
                "precision": 2,
                "showSymbol": False,
                "emptyValue": "—",
                "strict": False,
            },
        },
        {
            "id": "plain",
            "field": "plain",
            "label": "Plain",
            "hidden": False,
            "type": "text",
            "renderer": "",
            "editable": False,
            "width": "",
            "minWidth": "",
            "sortable": True,
            "pinned": "",
            "menuGroup": "",
            "agFilter": "",
            "columnFilter": "default",
            "checkboxSelection": False,
            "extra": {},
        },
    ]


def test_simple_table_renders_currency_formatter() -> None:
    table = GridViewTable(
        id="prices",
        columns=(
            GridViewColumn(
                id="price",
                label="Price",
                field="price",
                type="currency",
                currency_formatter=CurrencyFormatter(
                    currency="USD", locale="en-US", precision=2, empty_value="N/A"
                ),
            ),
        ),
        rows=({"price": 1234.5}, {"price": None}),
        footer=GridViewTableFooter(
            row=True,
            label="Total",
        ),
        extra={"footer_row": {"price": None}},
    )
    spec = GridViewSpec(
        id="currency_spec",
        blocks=(table,),
        layout=GridViewLayout(root=GridViewArea(id="root", blocks=(table.id,))),
    )

    html = render_grid_view_spec(
        spec,
        (),
        host=InMemoryHost(),
        backend="html",
    )
    assert "$1,234.50" in html
    assert "N/A" in html


def test_spec_currency_formatter_is_the_default_for_columns_and_kpis() -> None:
    euro = CurrencyFormatter(currency="EUR", locale="en-US", precision=0)
    table = GridViewTable(
        id="prices",
        columns=(
            GridViewColumn(id="price", label="Price", field="price", type="currency"),
            GridViewColumn(
                id="cost", label="Cost", field="cost", type="currency", currency_formatter=euro
            ),
            GridViewColumn(id="qty", label="Qty", field="qty", type="number"),
        ),
        rows=({"price": 1234.5, "cost": 700, "qty": 9876},),
    )
    kpi = GridViewKpi(
        id="totals",
        items=(
            KpiSpec(label="Revenue", format=ColumnFormat.CURRENCY, value=5000),
            KpiSpec(label="Cost", format=ColumnFormat.CURRENCY, value=700, currency_formatter=euro),
        ),
    )
    spec = GridViewSpec(
        id="currency_default",
        config=GridViewConfig(
            currency_formatter=CurrencyFormatter(currency="USD", locale="en-US", precision=2)
        ),
        blocks=(table, kpi),
        layout=GridViewLayout(root=GridViewArea(id="root", blocks=(table.id, kpi.id))),
    )
    for candidate in (spec, decode_spec(spec_to_wire(spec))):
        html = render_grid_view_spec(candidate, (), host=InMemoryHost(), backend="html")
        assert "$1,234.50" in html
        assert "$5,000.00" in html
        assert html.count("€700") == 2
        assert "$9,876" not in html


def test_row_currency_uses_column_locale_and_optional_symbol_color() -> None:
    formatter = CurrencyFormatter(
        currency="UAH",
        locale="uk-UA",
        precision=2,
        precision_by_currency={"UAH": 0},
        symbol_colors={"USD": "#22c55e"},
        empty_value="INVALID",
        strict=True,
    )
    assert formatter.format(1234.5) == "1 235 ₴"
    assert formatter.format(1234.5, currency="USD") == "1 234,50 $"
    assert formatter.format_parts(1234.5, currency="USD") == ("1 234,50 ", "$", "", "#22c55e")
    assert formatter.format_parts(1234.5) == ("1 235 ", "₴", "", "")
    assert formatter.format("1234.5", currency="USD") == "INVALID"
    assert formatter.format(1234.5, currency="<img>") == "INVALID"
    assert formatter.format(1234.5, currency=24) == "INVALID"
    assert (
        CurrencyFormatter(symbol_colors={"USD": "red;injection"}).format(3, currency="USD") == "—"
    )


def test_mixed_currency_simple_table_preserves_numeric_sort_and_wire() -> None:
    formatter = CurrencyFormatter(
        locale="en-US",
        currency="UAH",
        precision=2,
        precision_by_currency={"UAH": 0},
        symbol_colors={"USD": "#22c55e"},
        empty_value="<missing>",
    )
    table = GridViewTable(
        id="prices",
        columns=(
            GridViewColumn(
                id="price", label="Price", type="currency", currency_formatter=formatter
            ),
        ),
        rows=(
            {"price": 1234.5, "price_currency": "USD"},
            {"price": 45.5, "price_currency": "UAH"},
            {"price": 1, "price_currency": "<script>"},
        ),
    )
    spec = GridViewSpec(
        id="prices",
        blocks=(table,),
        layout=GridViewLayout(root=GridViewArea(id="root", blocks=("prices",))),
    )
    assert decode_spec(spec_to_wire(spec)) == spec
    assert validate_spec(spec).ok
    config = ag_grid_spec_config(table, "prices")["columns"]
    assert isinstance(config, list)
    assert config[0]["currencyFormatter"]["symbolColors"] == {"USD": "#22c55e"}
    assert config[0]["currencyFormatter"]["precisionByCurrency"] == {"UAH": 0}
    html = render_grid_view_spec(spec, (), host=InMemoryHost(), backend="html")
    assert 'data-cm-sort-val="1234.5"' in html
    assert 'data-cm-export-raw="45.5"' in html
    assert '<span style="color:#22c55e">$</span>' in html
    assert "₴46" in html or "46₴" in html
    assert "&lt;missing&gt;" in html
    assert "<script>" not in html


# --- One reading of a cell in every place -------------------------------------


def _cells(column: GridViewColumn, row: RowDict, locale: str = "uk") -> list[str]:
    """HTML of column ``v`` in the body and the footer, equal in a page and in a fragment."""
    table = GridViewTable(
        id="t",
        columns=(GridViewColumn(id="name", label="Name"), column),
        rows=(dict(row),),
        footer=GridViewTableFooter(row=True, label="Total"),
        extra={"footer_row": dict(row)},
    )
    spec = GridViewSpec(
        id="s",
        blocks=(table,),
        layout=GridViewLayout(root=GridViewArea(id="root", blocks=(table.id,))),
    )
    host = InMemoryHost(config=GridViewHostConfig(default_locale=locale))
    page = render_grid_view_spec(spec, (), host=host, backend="html")
    fragment = render_block_fragment(build_render_context(spec, (), host=host), "t", host=host)
    found = [
        re.findall(r'<td[^>]*data-cm-col-key="v".*?</td>', html, re.S) for html in (page, fragment)
    ]
    assert found[0] == found[1]
    assert len(found[0]) == 2
    return found[0]


def _text(cell: str) -> str:
    return " ".join(re.sub(r"<[^>]+>", "", cell).split())


@pytest.mark.parametrize(
    ("value", "shown", "tone", "number"),
    [
        ("-1 234,56", "-1 235 ₴", "cm-val-negative", -1234.56),
        ("\u22121\u202f234,56 ₴", "-1 235 ₴", "cm-val-negative", -1234.56),
        ("1,234.56", "1 235 ₴", "cm-val-positive", 1234.56),
        ("1.234,56", "1 235 ₴", "cm-val-positive", 1234.56),
        ("50 UAH", "50 ₴", "cm-val-positive", 50.0),
        (1234, "1 234 ₴", "cm-val-positive", 1234.0),
        (0, "0 ₴", "", 0.0),
        ("free", "free", "", None),
        ("1 23", "1 23", "", None),
        ("2024-05-03", "2024-05-03", "", None),
        ("  ", "—", "", None),
        ("-", "—", "", None),
        ("\u2013", "—", "", None),
        ([], "—", "", None),
        (None, "—", "", None),
        (float("nan"), "nan", "", None),
    ],
)
def test_a_cell_has_one_value_in_the_table_kpi_chart_and_search(
    value: JsonValue, shown: str, tone: str, number: float | None
) -> None:
    row: RowDict = {"name": "a", "v": value}
    column = GridViewColumn(id="v", label="V", type="currency", extra={"value_color": "signed"})
    for cell in _cells(column, row):
        assert _text(cell) == shown
        assert "".join(re.findall(r"cm-val-\w+", cell)) == tone

    total = KpiSpec(label="V", aggregate=KpiAggregate.SUM, column_key="v")
    assert resolve_kpi_value(total, (row,)) == (number or 0)
    chart = ChartSpec(id="c", chart_type=ChartType.PIE, label_key="name", value_key="v")
    slices = [item.get("value") for item in resolve_chart_data(chart, (row,)).get("slices", [])]
    assert slices == ([number] if number and number > 0 else [])
    if number is not None:
        assert _finds(value, f"={number}")


@pytest.mark.parametrize(
    ("kind", "row", "shown", "english"),
    [
        ("currency", {"v": 1234.5, "v_currency": "USD"}, "1 234,50 $", "$1,234.50"),
        ("date", {"v": "2024-05-03T10:20:00Z"}, "03.05.2024", "05/03/2024"),
        ("datetime", {"v": "2024-05-03T10:20:00Z"}, "03.05.2024 10:20:00", "05/03/2024 10:20:00"),
        ("currency", {"v": "1,234"}, "1 ₴", "₴1,234"),
        (
            "datetime",
            {"v": "2024-05-03T01:30:00+03:00"},
            "03.05.2024 01:30:00",
            "05/03/2024 01:30:00",
        ),
        ("date", {"v": "2024-05-03T01:30:00+03:00"}, "03.05.2024", "05/03/2024"),
        ("date", {"v": "12 May"}, "12 May", "12 May"),
        ("date", {"v": "—"}, "—", "—"),
    ],
)
def test_columns_without_a_formatter_have_a_default_format(
    kind: Literal["currency", "date", "datetime"], row: RowDict, shown: str, english: str
) -> None:
    column = GridViewColumn(id="v", label="V", type=kind)
    for locale, text in (("uk", shown), ("en", english)):
        assert [_text(cell) for cell in _cells(column, row, locale)] == [text, text]


@pytest.mark.parametrize("django", [False, True], ids=["own", "django"])
@pytest.mark.parametrize("data_locale", ["", "en", "de"])
def test_the_language_of_the_visitor_changes_no_number(
    settings: SettingsWrapper, django: bool, data_locale: str
) -> None:
    settings.LANGUAGE_CODE = "de"
    column = GridViewColumn(id="v", label="V", type="number")
    amount = GridViewColumn(id="c", label="C", field="v", type="currency")
    kpi = KpiSpec(label="Total", aggregate=KpiAggregate.SUM, column_key="v")
    spec = GridViewSpec(
        id="s",
        blocks=(GridViewKpi(id="k", items=(kpi,)), GridViewTable(id="t", columns=(column, amount))),
        layout=GridViewLayout(root=GridViewArea(id="root", blocks=("k", "t"))),
    )
    rows: tuple[RowDict, ...] = ({"v": "1.234"}, {"v": "1,234"})
    query = {"q": ">1000"}
    for language in ("uk", "de"):
        config = GridViewHostConfig(default_locale=language, data_locale=data_locale)
        host: GridViewHost = InMemoryHost(config=config, filter_state=query)
        used = data_locale or language
        if django:
            with translation.override(language):
                host = DjangoGridViewHost(RequestFactory().get("/", query), config=config)
            used = data_locale or "de"
        found = {"en": "1,234", "de": "1.234", "uk": None}[used]
        payload = build_export_payload(spec, rows, ExportRequestContext(query=query), host=host)
        assert payload.resolved is not None
        assert [row["v"] for row in payload.resolved.rows] == ([found] if found else [])
        html = render_grid_view_spec(spec, rows, host=host, backend="html")
        fragment = render_block_fragment(
            build_render_context(spec, rows, host=host), "t", host=host
        )
        assert bool(re.search(r"1\s234<", html)) is (found is not None)
        for output in (html, fragment):
            assert bool(re.search(r"1[\s.]234\s₴", output)) is (found is not None)
        chart = ChartSpec(id="c", chart_type=ChartType.PIE, value_key="v")
        slices = resolve_chart_data(chart, rows, used).get("slices", [])
        assert (1234.0 in [item.get("value") for item in slices]) is (found is not None)


_MARKUP = '<img src=x>"&'
_ESCAPED = "&lt;img src=x&gt;&#34;&amp;"


@pytest.mark.parametrize(
    ("column", "row", "texts"),
    [
        (GridViewColumn(id="v", label="V", type="currency"), {"v": _MARKUP}, [_ESCAPED] * 2),
        (
            GridViewColumn(id="v", label="V", type="currency"),
            {"v": 5, "v_currency": _MARKUP},
            ["5", "5"],
        ),
        (
            GridViewColumn(
                id="v",
                label="V",
                type="currency",
                currency_formatter=CurrencyFormatter(empty_value=_MARKUP),
            ),
            {"v": "free", "v_currency": _MARKUP},
            [_ESCAPED] * 2,
        ),
        (GridViewColumn(id="v", label="V", type="date"), {"v": _MARKUP}, [_ESCAPED] * 2),
        (
            GridViewColumn(
                id="v",
                label="V",
                type="date",
                date_time_formatter=DateTimeFormatter(empty_value=_MARKUP),
            ),
            {"v": _MARKUP},
            [_ESCAPED] * 2,
        ),
    ],
    ids=["amount", "currency-code", "amount-formatter", "date", "date-formatter"],
)
def test_currency_and_date_cells_escape_markup(
    column: GridViewColumn, row: RowDict, texts: list[str]
) -> None:
    # A tone and a class are only text for the attribute, also when they hold a quote.
    extra: JsonObject = {"css_class": _MARKUP, "value_color": _MARKUP}
    cells = _cells(dataclasses.replace(column, extra=extra), row)
    assert [_text(cell) for cell in cells] == texts
    assert _ESCAPED in cells[0].split(">")[1]
    assert not any("<img" in cell for cell in cells)


@pytest.mark.parametrize(
    ("text", "plain", "ukrainian", "german", "american"),
    [
        ("1.234", 1.234, 1.234, 1234, 1.234),
        ("1,234", 1.234, 1.234, 1.234, 1234),
        ("1,5", 1.5, 1.5, 1.5, 1.5),
        ("1.234.567", 1234567, 1234567, 1234567, 1234567),
        ("1e3", 1000, 1000, 1000, 1000),
        (".5", 0.5, 0.5, 0.5, 0.5),
        ("12,34,56", None, None, None, None),
        ("50%", None, None, None, None),
        ("inf", None, None, None, None),
        (True, 1, 1, 1, 1),
    ],
)
def test_separator_meaning_depends_on_the_named_locale(
    text: object,
    plain: float | None,
    ukrainian: float | None,
    german: float | None,
    american: float | None,
) -> None:
    for locale, expected in (
        ("", plain),
        ("uk-UA", ukrainian),
        ("de-DE", german),
        ("en-US", american),
    ):
        number = read_number(text, locale)
        assert (None if number is None else float(number)) == expected, locale


def _finds(cell: JsonValue, query: str) -> bool:
    table = GridViewTable(id="t", columns=(GridViewColumn(id="v", label="V"),))
    return bool(select_rows(({"v": cell},), parse_query(table, {"q": query})))


@pytest.mark.parametrize(
    ("cell", "query", "expected"),
    [
        ("2024-05-03", "<0", False),
        ("2024-05-03", "=2024", True),
        ("on 03.05.2024", "=2024", True),
        ("10-20", "<0", False),
        ("from \u22125 to 7", "=-5", True),
        ("rise 12.5%", ">12", True),
        ("1 234,56 грн", ">1000", True),
        ("sum 1\u00a0234 pcs", ">1000", True),
        ("5", "=5 7", False),
    ],
)
def test_search_finds_the_numbers_inside_a_text(cell: str, query: str, expected: bool) -> None:
    assert _finds(cell, query) is expected


def test_numbers_conformance_fixture() -> None:
    fixture = Path(__file__).parent / "fixtures" / "numbers_conformance.json"
    cases = json.loads(fixture.read_text(encoding="utf-8"))
    for case in cases:
        number = read_number(case["text"], case["locale"])
        got = None if number is None else float(number)
        assert got == case["number"], case
        assert numbers_in_text(case["text"], case["locale"]) == case["in_text"], case
