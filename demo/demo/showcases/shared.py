"""Formatting and chart defaults shared by every showcase builder."""

from __future__ import annotations

from grid_view_spec import CurrencyFormatter, DateTimeFormatter

# The package defaults to uk-UA / UAH; the demo dataset is priced in US dollars.
USD = CurrencyFormatter(currency="USD", locale="en-US", precision=2)
USD_WHOLE = CurrencyFormatter(currency="USD", locale="en-US", precision=0)
DATE = DateTimeFormatter(format="date", locale="en-US", timezone="UTC")

# "auto" follows the page's data-theme; the package default is the dark palette.
CHART_THEME = {"echarts_theme": "auto"}

STATUS_LABELS = {
    "pending": "Pending",
    "processing": "Processing",
    "shipped": "Shipped",
    "delivered": "Delivered",
    "returned": "Returned",
}
STATUS_BADGES = {
    "pending": "badge-amber",
    "processing": "badge-blue",
    "shipped": "badge-purple",
    "delivered": "badge-green",
    "returned": "badge-red",
}
