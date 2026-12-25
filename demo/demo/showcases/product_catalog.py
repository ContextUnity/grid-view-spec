"""Master-detail: a product table whose selected row fills a host-rendered detail panel.

The table, toolbar, and filters come from the spec. The panel is a host
template placed in the layout; a registered row action swaps its content.
"""

from __future__ import annotations

import inspect
from functools import lru_cache

from django.http import HttpRequest
from django.utils.translation import gettext as _
from grid_view_spec import GridViewSpec, validate_spec
from grid_view_spec.types import GridViewConfig
from grid_view_spec.types.actions import GridViewButtonAction
from grid_view_spec.types.content import GridViewTemplate
from grid_view_spec.types.date_time_formatter import format_datetime_value
from grid_view_spec.types.filters_v2 import (
    GridViewFilter,
    GridViewFilterOption,
    GridViewFilters,
    GridViewFilterState,
)
from grid_view_spec.types.json import JsonObject
from grid_view_spec.types.layout import GridViewArea, GridViewLayout
from grid_view_spec.types.table_v2 import GridViewColumn, GridViewTable
from grid_view_spec.types.toolbar import GridViewSearch, GridViewToolbar

from demo.data import CATEGORIES, get_orders
from demo.nav import DOCS_URL
from demo.showcases.product_copy import detail_copy
from demo.showcases.rows import (
    AVAILABILITY_BADGE_EXTRA,
    AVAILABILITY_BADGES,
    product_rows,
)
from demo.showcases.shared import DATE, USD, USD_WHOLE

SELECT_ACTION = "demo.catalog.select"


@lru_cache(maxsize=1)
def _sales_by_sku() -> dict[str, tuple[int, int, float]]:
    """Order count, units, and revenue per SKU from the shared orders."""
    totals: dict[str, list[float]] = {}
    for order in get_orders():
        entry = totals.setdefault(order["sku"], [0, 0, 0.0])
        entry[0] += 1
        entry[1] += order["qty"]
        entry[2] += order["amount"]
    return {sku: (int(entry[0]), int(entry[1]), entry[2]) for sku, entry in totals.items()}


def product_detail(sku: str, *, category: str = "") -> JsonObject | None:
    """Display-ready detail record for the panel template; ``None`` for an unknown SKU."""
    row = next((item for item in product_rows() if item["sku"] == sku), None)
    if row is None:
        return None
    orders, units, revenue = _sales_by_sku().get(sku, (0, 0, 0.0))
    return {
        "kind": _("Product"),
        "title": row["name"],
        "subtitle": sku,
        "badge": row["availability"],
        "badge_class": AVAILABILITY_BADGES[str(row["availability"])],
        "facts": [
            {"label": _("Category"), "value": category or row["category"]},
            {"label": _("Price"), "value": USD.format(row["price"])},
            {"label": _("In stock"), "value": f"{row['stock']} ({_('reorder at')} {row['reorder_level']})"},
            {"label": _("Rating"), "value": f"{row['rating']} / 5"},
            {"label": _("Updated"), "value": format_datetime_value(row["updated"], DATE)},
            {"label": _("Orders this year"), "value": f"{orders:,}"},
            {"label": _("Units sold"), "value": f"{units:,}"},
            {"label": _("Revenue"), "value": USD_WHOLE.format(revenue)},
        ],
        **detail_copy(str(row["category"])),
    }


def build_product_catalog_spec(request: HttpRequest | None = None) -> tuple[GridViewSpec, tuple[JsonObject, ...]]:
    rows = product_rows()
    params = request.GET if request is not None else {}
    category = params.get("category", "")
    availability = params.get("availability", "")
    matching = [
        row
        for row in rows
        if (not category or row["category"] == category) and (not availability or row["availability"] == availability)
    ]
    selected = product_detail(str((matching or rows)[0]["sku"]))
    spec = GridViewSpec(
        id="product_catalog",
        config=GridViewConfig(page_state_scope="product-catalog"),
        blocks=(
            GridViewToolbar(
                id="catalog_toolbar",
                target="catalog_table",
                filters="catalog_filters",
                search=GridViewSearch(
                    bind="catalog_table",
                    mode="smart",
                    backend="client",
                    placeholder=_("Search products"),
                ),
            ),
            GridViewFilters(
                id="catalog_filters",
                target="catalog_table",
                state=GridViewFilterState(
                    values={
                        key: value for key, value in (("category", category), ("availability", availability)) if value
                    }
                ),
                navigate_on_change=False,
                schema=(
                    GridViewFilter(
                        id="category",
                        label=_("Category"),
                        param="category",
                        type="select",
                        scope="client",
                        options=tuple(GridViewFilterOption(value=value, label=value) for value in CATEGORIES),
                    ),
                    GridViewFilter(
                        id="availability",
                        label=_("Availability"),
                        param="availability",
                        type="select",
                        scope="client",
                        options=tuple(GridViewFilterOption(value=value, label=value) for value in AVAILABILITY_BADGES),
                    ),
                ),
            ),
            GridViewTable(
                id="catalog_table",
                backend="simple",
                rows=rows,
                striped=True,
                empty_message=_("No products match."),
                # Clicking a row calls the host function registered under this name.
                row_action=GridViewButtonAction(id="select_product", action=SELECT_ACTION),
                columns=(
                    GridViewColumn(id="sku", label=_("SKU"), field="sku", width="96px"),
                    GridViewColumn(id="name", label=_("Product"), field="name"),
                    GridViewColumn(id="category", label=_("Category"), field="category"),
                    GridViewColumn(
                        id="price",
                        label=_("Price"),
                        field="price",
                        type="currency",
                        align="right",
                        currency_formatter=USD,
                    ),
                    GridViewColumn(
                        id="availability",
                        label=_("Availability"),
                        field="availability",
                        renderer="badge",
                        extra=AVAILABILITY_BADGE_EXTRA,
                    ),
                ),
            ),
            # Host-owned panel: an ordinary Django template with its own context.
            GridViewTemplate(
                id="catalog_details",
                mode="file",
                template="demo/_catalog_details.html",
                context={"detail": selected},
            ),
        ),
        layout=GridViewLayout(
            root=GridViewArea(
                id="root",
                type="split",
                areas=(
                    GridViewArea(
                        id="catalog_table_area", type="table-card", blocks=("catalog_toolbar", "catalog_table")
                    ),
                    GridViewArea(id="catalog_details_area", blocks=("catalog_details",)),
                ),
            )
        ),
    )
    result = validate_spec(spec)
    assert result.ok, [item.message for item in result.diagnostics]
    return spec, rows


def product_catalog_page_copy() -> dict[str, object]:
    """Texts for the page around the catalog."""
    return {
        "badge": _("Split layout with a host panel"),
        "page_title": _("Master-detail"),
        "page_subtitle": _(
            "A product table on the left, a detail panel on the right. The spec places both; "
            "the panel is a plain Django template."
        ),
        "docs_url": DOCS_URL + "spec/layout/",
        "highlights": [
            {
                "title": _("Select a row"),
                "desc": _(
                    "Click any product: the panel shows its stock, rating, and sales totals from the 2,400 orders."
                ),
            },
            {
                "title": _("Narrow the list"),
                "desc": _("Filter by category or availability, or search for harness. All three run in the browser."),
            },
            {
                "title": _("Sort"),
                "desc": _("Click the Price header to sort; the selected row stays highlighted."),
            },
        ],
        "host_boundary": _(
            "Supplies the product rows, the detail records with sales totals, the panel template, and the "
            "small function that fills the panel when a row is clicked."
        ),
        "spec_boundary": _(
            "Declares the split layout, toolbar, filters, and table; filters and searches rows in the "
            "browser; calls the registered row action with the clicked row id."
        ),
        "contract": inspect.getsource(build_product_catalog_spec),
    }
