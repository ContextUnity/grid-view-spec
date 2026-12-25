"""Dates and currencies: one raw value, several explicit display policies.

Each column names its own locale, timezone, and currency rule, so the output
does not depend on the server's or the visitor's settings.
"""

from __future__ import annotations

import dataclasses
import inspect
from functools import lru_cache

from django.utils.translation import gettext as _
from grid_view_spec import (
    CurrencyFormatter,
    DateTimeFormatter,
    GridViewSpec,
    validate_spec,
)
from grid_view_spec.types.content import GridViewContent
from grid_view_spec.types.json import JsonObject
from grid_view_spec.types.layout import GridViewArea, GridViewLayout
from grid_view_spec.types.table_v2 import GridViewColumn, GridViewTable

from demo.data import get_orders
from demo.nav import DOCS_URL
from demo.showcases.shared import USD

# Invoice currency by customer country, with illustrative fixed rates per US dollar.
_INVOICE_CURRENCY: dict[str, tuple[str, float]] = {
    "United States": ("USD", 1.0),
    "Germany": ("EUR", 0.92),
    "United Kingdom": ("GBP", 0.79),
    "Poland": ("PLN", 3.95),
    "Ukraine": ("UAH", 41.5),
    "Japan": ("JPY", 150.0),
}


@lru_cache(maxsize=1)
def load_formatter_rows() -> tuple[JsonObject, ...]:
    """The newest order from one customer per invoice currency, with a UTC timestamp."""
    newest: dict[str, JsonObject] = {}
    for order in reversed(get_orders()):
        country = order["country"]
        if country not in _INVOICE_CURRENCY or country in newest:
            continue
        currency, rate = _INVOICE_CURRENCY[country]
        # Orders carry a date only; derive a stable time of day from the order id.
        hour, minute = 6 + order["id"] * 5 % 16, order["id"] * 7 % 60
        newest[country] = {
            "id": order["id"],
            "number": order["number"],
            "country": country,
            "placed_at": f"{order['date']}T{hour:02d}:{minute:02d}:00Z",
            "amount": order["amount"],
            "invoice": round(order["amount"] * rate, 2),
            "invoice_currency": currency,
        }
    return tuple(newest[country] for country in _INVOICE_CURRENCY if country in newest)


def build_formatter_showcase() -> tuple[GridViewSpec, tuple[JsonObject, ...]]:
    rows = load_formatter_rows()
    row_currency = CurrencyFormatter(currency="USD", locale="en-US", precision=2, precision_by_currency={"JPY": 0})
    spec = GridViewSpec(
        id="formatter_showcase",
        blocks=(
            GridViewContent(id="dates_caption", body=_("One stored timestamp, four displays")),
            # Four columns read the same `placed_at` field, each with its own policy.
            GridViewTable(
                id="formatter_dates",
                backend="simple",
                columns=(
                    GridViewColumn(id="number", label=_("Order"), field="number", width="110px"),
                    GridViewColumn(id="country", label=_("Customer country"), field="country"),
                    GridViewColumn(
                        id="iso",
                        label=_("Stored value, UTC"),
                        field="placed_at",
                        type="datetime",
                        date_time_formatter=DateTimeFormatter(format="iso", timezone="UTC"),
                    ),
                    GridViewColumn(
                        id="new_york",
                        label=_("New York, en-US"),
                        field="placed_at",
                        type="datetime",
                        date_time_formatter=DateTimeFormatter(
                            format="datetime", locale="en-US", timezone="America/New_York"
                        ),
                    ),
                    GridViewColumn(
                        id="kyiv",
                        label=_("Kyiv, uk-UA"),
                        field="placed_at",
                        type="datetime",
                        date_time_formatter=DateTimeFormatter(
                            format="datetime", locale="uk-UA", timezone="Europe/Kyiv"
                        ),
                    ),
                    GridViewColumn(
                        id="tokyo_time",
                        label=_("Tokyo, time only"),
                        field="placed_at",
                        type="datetime",
                        date_time_formatter=DateTimeFormatter(format="time", locale="ja-JP", timezone="Asia/Tokyo"),
                    ),
                ),
            ),
            GridViewContent(
                id="money_caption",
                body=_("Stored amounts: a fixed currency, then the row's own currency in two locales"),
            ),
            # The invoice columns take the currency from each row's `invoice_currency`.
            GridViewTable(
                id="formatter_money",
                backend="simple",
                columns=(
                    GridViewColumn(id="number", label=_("Order"), field="number", width="110px"),
                    GridViewColumn(id="country", label=_("Customer country"), field="country"),
                    GridViewColumn(id="invoice_currency", label=_("Row currency"), field="invoice_currency"),
                    GridViewColumn(
                        id="amount",
                        label=_("Amount, fixed USD"),
                        field="amount",
                        type="currency",
                        align="right",
                        currency_formatter=USD,
                    ),
                    GridViewColumn(
                        id="invoice",
                        label=_("Invoice, en-US"),
                        field="invoice",
                        type="currency",
                        align="right",
                        currency_formatter=row_currency,
                    ),
                    GridViewColumn(
                        id="invoice_uk",
                        label=_("Invoice, uk-UA"),
                        field="invoice",
                        type="currency",
                        align="right",
                        currency_formatter=dataclasses.replace(row_currency, locale="uk-UA"),
                    ),
                ),
            ),
        ),
        layout=GridViewLayout(
            root=GridViewArea(
                id="root", blocks=("dates_caption", "formatter_dates", "money_caption", "formatter_money")
            )
        ),
    )
    result = validate_spec(spec)
    assert result.ok, [diagnostic.message for diagnostic in result.diagnostics]
    return spec, rows


def formatters_page_copy() -> dict[str, object]:
    """Texts for the page around the table."""
    return {
        "badge": _("Column formatters"),
        "page_title": _("Dates & currencies"),
        "page_subtitle": _(
            "Six orders, one stored timestamp and one stored amount each. Every column declares its own "
            "locale, timezone, and currency rule."
        ),
        "docs_url": DOCS_URL + "tables/columns/",
        "highlights": [
            {
                "title": _("Read one row across"),
                "desc": _(
                    "In the first table the UTC, New York, Kyiv, and Tokyo columns all format the same placed_at field."
                ),
            },
            {
                "title": _("Per-row currency"),
                "desc": _(
                    "In the second table the invoice columns take the currency from each row; the yen row has no decimals."
                ),
            },
            {
                "title": _("Locale changes the layout"),
                "desc": _(
                    "Compare the two invoice columns: en-US puts the symbol first, uk-UA puts it last and swaps separators."
                ),
            },
        ],
        "host_boundary": _(
            "Supplies raw values: an ISO 8601 UTC timestamp, a numeric amount, and a currency code per row."
        ),
        "spec_boundary": _(
            "Formats each cell on the server with the column's DateTimeFormatter or CurrencyFormatter; "
            "sorting and export keep using the raw value."
        ),
        "contract": inspect.getsource(build_formatter_showcase),
    }
