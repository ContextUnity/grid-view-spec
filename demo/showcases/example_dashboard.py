"""A two-section operations dashboard built from host-owned sample data."""

from __future__ import annotations

from dataclasses import dataclass

from django.http import HttpRequest
from grid_view_spec import GridViewSpec, validate_spec
from grid_view_spec.search.engine import match_toolbar_query
from grid_view_spec.types.content import GridViewChart, GridViewCharts, GridViewKpi, KpiSpec
from grid_view_spec.types.filters_v2 import GridViewFilter, GridViewFilterOption, GridViewFilterState, GridViewFilters
from grid_view_spec.types.layout import GridViewArea, GridViewLayout
from grid_view_spec.types.table_v2 import GridViewColumn, GridViewTable, GridViewTableSettings
from grid_view_spec.types.toolbar import GridViewSearch, GridViewToolbar

from demo.data import get_products, get_sales


PRODUCT_CATEGORIES = {
    "Mouse": "Accessories",
    "Hub": "Accessories",
    "Keyboard": "Peripherals",
    "Monitor": "Displays",
    "Stand": "Accessories",
    "Webcam": "Peripherals",
}


@dataclass(frozen=True, slots=True)
class ExampleDashboardPage:
    orders_spec: GridViewSpec
    orders_rows: tuple[dict, ...]
    analytics_spec: GridViewSpec
    analytics_rows: tuple[dict, ...]

    @property
    def spec(self) -> GridViewSpec:
        """Export the filterable analytics section through the existing builder seam."""
        return self.analytics_spec

    @property
    def rows(self) -> tuple[dict, ...]:
        return self.analytics_rows


def _selected(request: HttpRequest, name: str) -> tuple[str, ...]:
    return tuple(value for value in request.GET.get(name, "").split(",") if value)


def _matches_query(row: dict[str, object], query: str) -> bool:
    return not query or match_toolbar_query(
        " ".join(str(value) for value in row.values()),
        query,
        cells=tuple(str(value) for value in row.values()),
        cells_by_key={key: str(value) for key, value in row.items()},
    )


def _worklist_rows() -> tuple[dict, ...]:
    return tuple(
        {**row, "category": PRODUCT_CATEGORIES[str(row["product"])]}
        for row in get_sales()
    )


def _stock_rows(products: tuple[dict, ...]) -> tuple[dict[str, object], ...]:
    grouped: dict[str, dict[str, object]] = {}
    for product in products:
        category = str(product["category"])
        summary = grouped.setdefault(category, {"category": category, "products": 0, "stock": 0})
        summary["products"] = int(summary["products"]) + 1
        summary["stock"] = int(summary["stock"]) + int(product["stock"])
    return tuple(grouped.values())


def _orders_section_spec(orders: tuple[dict, ...]) -> GridViewSpec:
    spec = GridViewSpec(
        id="example_orders_section",
        blocks=(
            GridViewKpi(
                id="orders_kpi",
                presentation="cards",
                items=(
                    KpiSpec(label="Revenue", column_key="amount", aggregate="sum", format="currency"),
                    KpiSpec(label="Orders", column_key="id", aggregate="count", format="number"),
                    KpiSpec(label="Units", column_key="qty", aggregate="sum", format="number"),
                    KpiSpec(label="Average order", column_key="amount", aggregate="avg", format="currency"),
                ),
            ),
            GridViewToolbar(
                id="orders_toolbar",
                search=GridViewSearch(bind="example_orders", backend="client", saved=False),
                filters="orders_filters",
                target="example_orders",
            ),
            GridViewFilters(
                id="orders_filters",
                target="example_orders",
                navigate_on_change=False,
                schema=(
                    GridViewFilter(
                        id="orders_status",
                        label="Status",
                        param="status",
                        type="multiselect",
                        scope="client",
                        options=(
                            GridViewFilterOption(value="pending", label="Pending"),
                            GridViewFilterOption(value="shipped", label="Shipped"),
                        ),
                    ),
                ),
            ),
            GridViewTable(
                id="example_orders",
                title="Recent orders",
                backend="simple",
                rows=orders,
                striped=True,
                settings=GridViewTableSettings(columns=True, order=True),
                columns=(
                    GridViewColumn(id="id", label="Order", field="id"),
                    GridViewColumn(id="date", label="Date", field="date"),
                    GridViewColumn(id="region", label="Region", field="region"),
                    GridViewColumn(id="product", label="Product", field="product"),
                    GridViewColumn(id="qty", label="Units", field="qty", type="number", align="right"),
                    GridViewColumn(id="amount", label="Amount", field="amount", type="currency", align="right"),
                    GridViewColumn(id="status", label="Status", field="status", renderer="badge"),
                ),
            ),
            GridViewCharts(
                id="orders_status_chart",
                presentation="single",
                charts=(
                    GridViewChart(
                        id="status_mix",
                        type="donut",
                        title="Order status mix",
                        data=orders,
                        options={
                            "label_key": "status",
                            "value_key": "qty",
                            "group_by": "status",
                            "height": 300,
                            "overlay": {"title": "Orders", "value": str(len(orders)), "tone": "green"},
                        },
                    ),
                ),
            ),
        ),
        layout=GridViewLayout(
            root=GridViewArea(
                id="root",
                blocks=("orders_kpi",),
                areas=(
                    GridViewArea(
                        id="orders_overview_row",
                        type="split",
                        areas=(
                            GridViewArea(
                                id="orders_table_area",
                                type="table-card",
                                blocks=("orders_toolbar", "example_orders"),
                            ),
                            GridViewArea(id="orders_status_area", blocks=("orders_status_chart",)),
                        ),
                    ),
                ),
            )
        ),
    )
    result = validate_spec(spec)
    assert result.ok, [item.message for item in result.diagnostics]
    return spec


def _analytics_section_spec(
    rows: tuple[dict, ...],
    stock_rows: tuple[dict[str, object], ...],
    filters: dict[str, tuple[str, ...]],
    query: str,
) -> GridViewSpec:
    spec = GridViewSpec(
        id="example_analytics_section",
        blocks=(
            GridViewFilters(
                id="analytics_filters",
                target="example_worklist",
                facets=True,
                schema=(
                    GridViewFilter(id="region", label="Region", param="region", type="multiselect", options=tuple(GridViewFilterOption(value=value, label=value) for value in ("West", "East", "South", "North"))),
                    GridViewFilter(id="status", label="Status", param="status", type="multiselect", options=tuple(GridViewFilterOption(value=value, label=value.title()) for value in ("pending", "shipped"))),
                    GridViewFilter(id="category", label="Category", param="category", type="multiselect", options=tuple(GridViewFilterOption(value=value, label=value) for value in ("Accessories", "Peripherals", "Displays"))),
                ),
                state=GridViewFilterState(values=filters),
            ),
            GridViewToolbar(
                id="analytics_toolbar",
                search=GridViewSearch(bind="example_worklist", backend="server", value=query),
                filters="analytics_filters",
                target="example_worklist",
            ),
            GridViewTable(
                id="example_worklist",
                title="Filtered order worklist",
                backend="simple",
                rows=rows,
                striped=True,
                settings=GridViewTableSettings(columns=True, order=True),
                columns=(
                    GridViewColumn(id="id", label="Order", field="id"),
                    GridViewColumn(id="date", label="Date", field="date"),
                    GridViewColumn(id="region", label="Region", field="region"),
                    GridViewColumn(id="product", label="Product", field="product"),
                    GridViewColumn(id="category", label="Category", field="category"),
                    GridViewColumn(id="qty", label="Units", field="qty", type="number", align="right"),
                    GridViewColumn(id="amount", label="Amount", field="amount", type="currency", align="right"),
                    GridViewColumn(id="status", label="Status", field="status", renderer="badge"),
                ),
            ),
            GridViewCharts(
                id="analytics_trend_chart",
                presentation="single",
                charts=(
                    GridViewChart(
                        id="orders_trend",
                        type="line",
                        title="Order value by date",
                        x="date",
                        y=("amount",),
                        data=rows,
                        options={"height": 380},
                    ),
                ),
            ),
            GridViewKpi(
                id="analytics_kpi",
                presentation="cards",
                items=(
                    KpiSpec(label="Revenue", column_key="amount", aggregate="sum", format="currency"),
                    KpiSpec(label="Orders", column_key="id", aggregate="count", format="number"),
                    KpiSpec(label="Units", column_key="qty", aggregate="sum", format="number"),
                    KpiSpec(label="Average order", column_key="amount", aggregate="avg", format="currency"),
                ),
            ),
            GridViewTable(
                id="stock_by_category",
                title="Stock by category",
                backend="simple",
                rows=stock_rows,
                striped=True,
                columns=(
                    GridViewColumn(id="category", label="Category", field="category"),
                    GridViewColumn(id="products", label="Products", field="products", type="number", align="right"),
                    GridViewColumn(id="stock", label="In stock", field="stock", type="number", align="right"),
                ),
            ),
        ),
        layout=GridViewLayout(
            root=GridViewArea(
                id="root",
                areas=(
                    GridViewArea(
                        id="analytics_table_area",
                        type="table-card",
                        blocks=("analytics_toolbar", "example_worklist"),
                    ),
                    GridViewArea(id="analytics_trend_area", blocks=("analytics_trend_chart",)),
                    GridViewArea(
                        id="analytics_summary_row",
                        type="split",
                        areas=(
                            GridViewArea(id="analytics_kpi_area", blocks=("analytics_kpi",)),
                            GridViewArea(id="analytics_stock_area", blocks=("stock_by_category",)),
                        ),
                    ),
                ),
            )
        ),
    )
    result = validate_spec(spec)
    assert result.ok, [item.message for item in result.diagnostics]
    return spec


def load_example_dashboard(request: HttpRequest) -> ExampleDashboardPage:
    regions, statuses, categories = (
        _selected(request, "region"),
        _selected(request, "status"),
        _selected(request, "category"),
    )
    query = request.GET.get("q", "").strip()
    worklist = tuple(
        row
        for row in _worklist_rows()
        if (not regions or row["region"] in regions)
        and (not statuses or row["status"] in statuses)
        and (not categories or row["category"] in categories)
        and _matches_query(row, query)
    )
    products = tuple(
        row
        for row in get_products()
        if (not categories or row["category"] in categories) and _matches_query(row, query)
    )
    filters = {key: values for key, values in (("region", regions), ("status", statuses), ("category", categories)) if values}
    orders = get_sales()
    return ExampleDashboardPage(
        orders_spec=_orders_section_spec(orders),
        orders_rows=orders,
        analytics_spec=_analytics_section_spec(worklist, _stock_rows(products), filters, query),
        analytics_rows=worklist,
    )
