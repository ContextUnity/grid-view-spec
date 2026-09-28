"""Product catalog showcase backed by the demo's shared product rows."""

from __future__ import annotations

from django.http import HttpRequest
from django.utils.translation import gettext as _
from grid_view_spec import GridViewSpec, validate_spec
from grid_view_spec.types import GridViewConfig
from grid_view_spec.types.content import GridViewTemplate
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

from demo.data import get_products


def load_catalog_rows() -> tuple[JsonObject, ...]:
    rows: list[JsonObject] = []
    for product in get_products():
        stock = int(product["stock"])
        rows.append(
            {
                **product,
                "id": str(product["sku"]),
                "availability": (
                    "Out of stock" if stock == 0 else "Low stock" if stock < 10 else "In stock"
                ),
            }
        )
    return tuple(rows)


def build_product_catalog_spec(request: HttpRequest) -> tuple[GridViewSpec, tuple[JsonObject, ...]]:
    rows = load_catalog_rows()
    category = request.GET.get("category", "")
    availability = request.GET.get("availability", "")
    matching = tuple(
        row for row in rows
        if (not category or row["category"] == category)
        and (not availability or row["availability"] == availability)
    )
    selected: JsonObject = matching[0] if matching else {
        "id": "", "sku": "", "name": "", "category": "",
        "stock": "", "price": "", "updated": "", "availability": "",
    }
    spec = GridViewSpec(
        id="product_catalog",
        config=GridViewConfig(page_state_scope="product-catalog"),
        blocks=(
            GridViewFilters(
                id="catalog_filters",
                title=_("Product filters"),
                presentation="drawer",
                target="catalog_table",
                state=GridViewFilterState(values={
                    key: value for key, value in (
                        ("category", category), ("availability", availability)
                    ) if value
                }),
                navigate_on_change=False,
                schema=(
                    GridViewFilter(
                        id="category", label=_("Category"), param="category",
                        type="select", scope="client",
                        options=tuple(
                            GridViewFilterOption(value=value, label=value)
                            for value in sorted({str(row["category"]) for row in rows})
                        ),
                    ),
                    GridViewFilter(
                        id="availability", label=_("Availability"),
                        param="availability", type="select", scope="client",
                        options=(
                            GridViewFilterOption(value="In stock", label=_("In stock")),
                            GridViewFilterOption(value="Low stock", label=_("Low stock")),
                            GridViewFilterOption(value="Out of stock", label=_("Out of stock")),
                        ),
                    ),
                ),
            ),
            GridViewToolbar(
                id="catalog_toolbar", target="catalog_table",
                search=GridViewSearch(
                    bind="catalog_table", mode="smart", backend="client", saved=True,
                    placeholder=_("Search products, categories, or SKUs"),
                ),
            ),
            GridViewTable(
                id="catalog_table", title=_("Products"), backend="simple",
                rows=rows, settings=("drawer",), striped=True,
                columns=(
                    GridViewColumn(id="sku", label=_("SKU"), field="sku", width="110px"),
                    GridViewColumn(id="name", label=_("Product"), field="name"),
                    GridViewColumn(id="category", label=_("Category"), field="category"),
                    GridViewColumn(id="availability", label=_("Availability"), field="availability", hidden=True),
                    GridViewColumn(id="stock", label=_("Stock"), field="stock", type="number", align="right"),
                    GridViewColumn(id="price", label=_("Price"), field="price", type="currency", align="right"),
                ),
            ),
            GridViewTemplate(
                id="catalog_details", mode="file",
                template="demo/_catalog_details.html", context=selected,
            ),
        ),
        layout=GridViewLayout(root=GridViewArea(
            id="root", type="split", areas=(
                GridViewArea(id="catalog_filters_area", type="sidebar", blocks=("catalog_filters",)),
                GridViewArea(id="catalog_main_area", type="split", areas=(
                    GridViewArea(id="catalog_table_area", type="table-card", blocks=("catalog_toolbar", "catalog_table")),
                    GridViewArea(id="catalog_details_area", blocks=("catalog_details",)),
                )),
            ),
        )),
    )
    result = validate_spec(spec)
    assert result.ok, [item.message for item in result.diagnostics]
    return spec, rows
