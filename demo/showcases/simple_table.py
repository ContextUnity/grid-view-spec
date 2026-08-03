"""Showcase 1: Simple table.

Demonstrates:
- GridViewTable(backend="simple")
- Column types (number, currency)
- Basic formatting, striped, empty state
- Client-side sort / search / column settings (via JS runtime)
"""

from __future__ import annotations

from dataclasses import dataclass

from django.http import HttpRequest
from grid_view_spec import GridViewSpec, validate_spec
from grid_view_spec.search.engine import match_toolbar_query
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
    GridViewTableSettings,
)
from grid_view_spec.types.toolbar import GridViewSearch, GridViewToolbar, GridViewToolbarPresentation

from demo.data import get_products


@dataclass(frozen=True, slots=True)
class SimpleTablePage:
    spec: GridViewSpec
    rows: tuple[dict, ...]


def build_simple_table_spec(
    *,
    page: int = 1,
    page_size: int = 5,
    total: int = 0,
    search: str = "",
    category: str = "",
    include_exports: bool = True,
    toolbar_presentation: GridViewToolbarPresentation = "default",
) -> GridViewSpec:
    filter_values = {"category": category} if category else {}
    actions = (
        GridViewActions(
            id="products_actions",
            items=(
                GridViewExportAction(
                    id="pdf", label="PDF", format="pdf", target="products_table",
                    params={"builder": "products_simple"},
                ),
                GridViewExportAction(
                    id="xlsx", label="XLSX", format="xlsx", target="products_table",
                    params={"builder": "products_simple"},
                ),
            ),
        ),
    ) if include_exports else ()
    spec = GridViewSpec(
        id="products",
        blocks=(
            GridViewToolbar(
                id="products_toolbar",
                presentation=toolbar_presentation,
                search=GridViewSearch(bind="products_table", backend="server", value=search),
                filters="products_filters",
                actions="products_actions" if include_exports else None,
                target="products_table",
            ),
            GridViewFilters(
                id="products_filters",
                schema=(
                    GridViewFilter(
                        id="category",
                        label="Category",
                        param="category",
                        type="select",
                        options=(
                            GridViewFilterOption(value="Accessories", label="Accessories"),
                            GridViewFilterOption(value="Peripherals", label="Peripherals"),
                            GridViewFilterOption(value="Displays", label="Displays"),
                        ),
                    ),
                ),
                state=GridViewFilterState(values=filter_values),
                target="products_table",
            ),
            GridViewTable(
                id="products_table",
                backend="simple",
                columns=(
                    GridViewColumn(id="sku", label="SKU", field="sku", width="90px"),
                    GridViewColumn(id="name", label="Product", field="name"),
                    GridViewColumn(id="category", label="Category", field="category"),
                    GridViewColumn(
                        id="stock",
                        label="In Stock",
                        field="stock",
                        type="number",
                        align="right",
                    ),
                    GridViewColumn(
                        id="price",
                        label="Price",
                        field="price",
                        type="currency",
                        align="right",
                    ),
                    GridViewColumn(id="updated", label="Last Updated", field="updated"),
                ),
                striped=True,
                empty_message="No products found.",
                settings=GridViewTableSettings(columns=True, order=True),
                pagination=GridViewTablePagination(
                    page=page,
                    page_size=page_size,
                    total=total,
                    mode="fragment",
                    fragment_endpoint="/simple/fragment/",
                    fragment_target="#cm-spec-wrap-products",
                    fragment_swap="innerHTML",
                    page_size_options=(5, 10, 25),
                ),
            ),
            *actions,
        ),
        layout=GridViewLayout(
            root=GridViewArea(id="root", blocks=("products_toolbar", "products_table"))
        ),
    )
    result = validate_spec(spec)
    assert result.ok, [d.message for d in result.diagnostics]
    return spec


def load_simple_table_page(request: HttpRequest) -> SimpleTablePage:
    search = request.GET.get("q", "").strip()
    category = request.GET.get("category", "")
    filtered = [
        row
        for row in get_products()
        if not search
        or match_toolbar_query(
            " ".join(str(value) for value in row.values()),
            search,
            cells=tuple(str(value) for value in row.values()),
            cells_by_key={key: str(value) for key, value in row.items()},
        )
    ]
    if category:
        filtered = [row for row in filtered if row["category"] == category]
    try:
        page = max(1, int(request.GET.get("page", "1")))
        page_size = max(1, min(25, int(request.GET.get("page_size", "5"))))
    except ValueError:
        page, page_size = 1, 5
    rows = tuple(filtered[(page - 1) * page_size : page * page_size])
    spec = build_simple_table_spec(
        page=page,
        page_size=page_size,
        total=len(filtered),
        search=search,
        category=category,
    )
    return SimpleTablePage(spec=spec, rows=rows)
