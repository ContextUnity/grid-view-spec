"""Product table: a server-rendered HTML table with search, filters, paging, and export.

The loader reads the request, filters the shared products, and returns one
page of rows with a spec that already knows the page number and total.
"""

from __future__ import annotations

import inspect
from dataclasses import dataclass

from django.conf import settings
from django.http import HttpRequest
from django.utils.translation import gettext as _
from grid_view_spec import GridViewSpec, validate_spec
from grid_view_spec.search import parse_query, select_rows
from grid_view_spec.types.actions import GridViewActions, GridViewExportAction
from grid_view_spec.types.filters_v2 import (
    GridViewFilter,
    GridViewFilterOption,
    GridViewFilters,
    GridViewFilterState,
)
from grid_view_spec.types.layout import GridViewArea, GridViewLayout
from grid_view_spec.types.table_v2 import (
    GridViewColumn,
    GridViewTable,
    GridViewTablePagination,
)
from grid_view_spec.types.toolbar import (
    GridViewSearch,
    GridViewToolbar,
    GridViewToolbarPresentation,
)

from demo.data import CATEGORIES
from demo.nav import DOCS_URL
from demo.showcases.rows import (
    AVAILABILITY_BADGE_EXTRA,
    AVAILABILITY_BADGES,
    product_rows,
)
from demo.showcases.shared import DATE, USD

PAGE_SIZES = (10, 20, 50)


@dataclass(frozen=True, slots=True)
class SimpleTablePage:
    spec: GridViewSpec
    rows: tuple[dict, ...]


def product_columns() -> tuple[GridViewColumn, ...]:
    return (
        GridViewColumn(id="sku", label=_("SKU"), field="sku", width="100px"),
        GridViewColumn(id="name", label=_("Product"), field="name"),
        GridViewColumn(id="category", label=_("Category"), field="category"),
        GridViewColumn(
            id="price", label=_("Price"), field="price", type="currency", align="right", currency_formatter=USD
        ),
        GridViewColumn(id="stock", label=_("In stock"), field="stock", type="number", align="right"),
        GridViewColumn(
            id="availability",
            label=_("Availability"),
            field="availability",
            renderer="badge",
            extra=AVAILABILITY_BADGE_EXTRA,
        ),
        GridViewColumn(id="rating", label=_("Rating"), field="rating", type="number", align="right"),
        GridViewColumn(id="updated", label=_("Updated"), field="updated", type="date", date_time_formatter=DATE),
    )


def build_simple_table_spec(
    *,
    page: int = 1,
    page_size: int = PAGE_SIZES[0],
    total: int = 0,
    search: str = "",
    category: str = "",
    availability: str = "",
    include_exports: bool = True,
    toolbar_presentation: GridViewToolbarPresentation = "default",
) -> GridViewSpec:
    filter_values = {key: value for key, value in (("category", category), ("availability", availability)) if value}
    export_params = {"builder": "products_simple"}
    actions = (
        (
            GridViewActions(
                id="products_actions",
                items=(
                    GridViewExportAction(
                        id="pdf", label="PDF", format="pdf", target="products_table", params=export_params
                    ),
                    GridViewExportAction(
                        id="xlsx", label="XLSX", format="xlsx", target="products_table", params=export_params
                    ),
                ),
            ),
        )
        if include_exports
        else ()
    )
    spec = GridViewSpec(
        id="products",
        blocks=(
            GridViewToolbar(
                id="products_toolbar",
                presentation=toolbar_presentation,
                search=GridViewSearch(
                    bind="products_table",
                    backend="server",
                    value=search,
                    placeholder=_("Search products"),
                ),
                filters="products_filters",
                actions="products_actions" if include_exports else None,
                target="products_table",
            ),
            GridViewFilters(
                id="products_filters",
                schema=(
                    GridViewFilter(
                        id="category",
                        label=_("Category"),
                        param="category",
                        type="select",
                        options=tuple(GridViewFilterOption(value=value, label=value) for value in CATEGORIES),
                    ),
                    GridViewFilter(
                        id="availability",
                        label=_("Availability"),
                        param="availability",
                        type="select",
                        options=tuple(GridViewFilterOption(value=value, label=value) for value in AVAILABILITY_BADGES),
                    ),
                ),
                state=GridViewFilterState(values=filter_values),
                target="products_table",
            ),
            GridViewTable(
                id="products_table",
                backend="simple",
                columns=product_columns(),
                striped=True,
                empty_message=_("No products match."),
                settings=("modal",),
                pagination=GridViewTablePagination(
                    page=page,
                    page_size=page_size,
                    total=total,
                    mode="fragment",
                    fragment_endpoint="/simple/fragment/",
                    fragment_target="#cm-spec-wrap-products",
                    fragment_swap="innerHTML",
                    page_size_options=PAGE_SIZES,
                ),
            ),
            *actions,
        ),
        layout=GridViewLayout(root=GridViewArea(id="root", blocks=("products_toolbar", "products_table"))),
    )
    result = validate_spec(spec)
    assert result.ok, [d.message for d in result.diagnostics]
    return spec


def _int_param(request: HttpRequest, name: str, default: int) -> int:
    try:
        return int(request.GET.get(name, default))
    except ValueError:
        return default


def load_simple_table_page(request: HttpRequest, *, all_rows: bool = False) -> SimpleTablePage:
    """Filter, search, and page the products; ``all_rows`` skips paging for exports."""
    search = request.GET.get("q", "").strip()
    category = request.GET.get("category", "")
    availability = request.GET.get("availability", "")
    rows = [
        row
        for row in product_rows()
        if (not category or row["category"] == category) and (not availability or row["availability"] == availability)
    ]
    table = GridViewTable(id="products_table", columns=product_columns())
    rows = select_rows(rows, parse_query(table, {"q": search}, locale=settings.LANGUAGE_CODE))
    page_size = _int_param(request, "page_size", PAGE_SIZES[0])
    if page_size not in PAGE_SIZES:
        page_size = PAGE_SIZES[0]
    last_page = max(1, -(-len(rows) // page_size))
    page = min(max(1, _int_param(request, "page", 1)), last_page)
    spec = build_simple_table_spec(
        page=page,
        page_size=page_size,
        total=len(rows),
        search=search,
        category=category,
        availability=availability,
    )
    visible = rows if all_rows else rows[(page - 1) * page_size : page * page_size]
    return SimpleTablePage(spec=spec, rows=tuple(visible))


def simple_table_page_copy() -> dict[str, object]:
    """Texts for the page around the table."""
    return {
        "badge": _("Server-rendered HTML table"),
        "page_title": _("Product table"),
        "page_subtitle": _(
            "36 products rendered as plain HTML by Django. Search, filters, and paging run on the server "
            "and swap only the table fragment."
        ),
        "docs_url": DOCS_URL + "tables/simple-table/",
        "highlights": [
            {
                "title": _("Smart search"),
                "desc": _("Type category:Climbing, price:>200, or -tent and press Enter. Scopes use the column label."),
            },
            {
                "title": _("Filters and paging"),
                "desc": _(
                    "Pick a category or availability, then change the page or the rows per page: the URL keeps the state."
                ),
            },
            {
                "title": _("Column settings"),
                "desc": _(
                    "The gear button reorders, hides, and pins columns; the layout is remembered in this browser."
                ),
            },
            {
                "title": _("Export"),
                "desc": _(
                    "PDF and XLSX contain every row that matches the current search and filters, not just this page."
                ),
            },
        ],
        "host_boundary": _(
            "Reads q, category, availability, page, and page_size from the request, filters the products, "
            "and returns one page of rows. The same loader feeds the export endpoints."
        ),
        "spec_boundary": _(
            "Renders the toolbar, filters, typed cells, badges, and pager as HTML; keeps column settings "
            "in the browser; builds fragment and export links that carry the current state."
        ),
        "contract": inspect.getsource(product_columns) + "\n\n" + inspect.getsource(build_simple_table_spec),
    }
