"""Locale, date, and time formatting examples for both table renderers."""

from __future__ import annotations

from django.utils.translation import gettext as _
from grid_view_spec import CurrencyFormatter, DateTimeFormatter, GridViewSpec, validate_spec
from grid_view_spec.types.json import JsonObject
from grid_view_spec.types.layout import GridViewArea, GridViewLayout
from grid_view_spec.types.table_v2 import GridViewColumn, GridViewTable

FORMATTER_ROWS: tuple[JsonObject, ...] = (
    {
        "id": "evt-1042",
        "instant": "2026-10-13T12:25:06Z",
        "clock": "14:05:06",
        "amount": 4250.5,
        "amount_currency": "UAH",
    },
    {
        "id": "evt-1043",
        "instant": "2026-03-05T14:05:06Z",
        "clock": "09:30:00",
        "amount": 1250.0,
        "amount_currency": "USD",
    },
    {
        "id": "evt-1044",
        "instant": "2026-01-22T08:10:00Z",
        "clock": "18:45:00",
        "amount": 9800,
        "amount_currency": "JPY",
    },
)


def build_formatter_showcase() -> tuple[GridViewSpec, tuple[JsonObject, ...]]:
    """Build one SSR table that makes locale and timezone choices explicit."""
    spec = GridViewSpec(
        id="formatter_showcase",
        blocks=(
            GridViewTable(
                id="formatter_examples",
                title=_("Locale and date/time formatting"),
                backend="simple",
                rows=FORMATTER_ROWS,
                striped=True,
                empty_message=_("No formatting examples."),
                columns=(
                    GridViewColumn(id="id", label=_("Event"), field="id"),
                    GridViewColumn(
                        id="kyiv",
                        label=_("Kyiv · uk-UA"),
                        field="instant",
                        type="datetime",
                        date_time_formatter=DateTimeFormatter(
                            format="datetime", locale="uk-UA", timezone="Europe/Kyiv"
                        ),
                    ),
                    GridViewColumn(
                        id="new_york",
                        label=_("New York · en-US"),
                        field="instant",
                        type="datetime",
                        date_time_formatter=DateTimeFormatter(
                            format="datetime", locale="en-US", timezone="America/New_York"
                        ),
                    ),
                    GridViewColumn(
                        id="clock",
                        label=_("Time only"),
                        field="clock",
                        type="datetime",
                        date_time_formatter=DateTimeFormatter(
                            format="time", locale="uk-UA", timezone="Europe/Kyiv"
                        ),
                    ),
                    GridViewColumn(
                        id="iso",
                        label=_("UTC ISO timestamp"),
                        field="instant",
                        type="datetime",
                        date_time_formatter=DateTimeFormatter(format="iso", timezone="UTC"),
                    ),
                    GridViewColumn(
                        id="amount",
                        label=_("Amount · per-row currency"),
                        field="amount",
                        type="currency",
                        currency_formatter=CurrencyFormatter(
                            currency="USD",
                            locale="en-US",
                            precision=2,
                            precision_by_currency={"JPY": 0},
                        ),
                    ),
                ),
            ),
        ),
        layout=GridViewLayout(root=GridViewArea(id="root", blocks=("formatter_examples",))),
    )
    result = validate_spec(spec)
    assert result.ok, [diagnostic.message for diagnostic in result.diagnostics]
    return spec, FORMATTER_ROWS
