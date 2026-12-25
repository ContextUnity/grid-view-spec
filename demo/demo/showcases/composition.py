"""Tabs and split layouts: one spec, three tab panes, every block placed by the area tree."""

from __future__ import annotations

import inspect

from django.utils.translation import gettext as _
from grid_view_spec import GridViewSpec, validate_spec
from grid_view_spec.types.content import (
    GridViewChart,
    GridViewCharts,
    GridViewKpi,
    GridViewTab,
    GridViewTabs,
    KpiSpec,
)
from grid_view_spec.types.layout import GridViewArea, GridViewLayout
from grid_view_spec.types.table_v2 import GridViewColumn, GridViewTable

from demo.data import get_orders, get_products, get_recent_orders, sum_by
from demo.showcases.example_dashboard import REVENUE_COLOR, status_column
from demo.showcases.shared import CHART_THEME, USD, USD_WHOLE

AVAILABILITY_LABELS = {"low_stock": "Low stock", "out_of_stock": "Out of stock"}
AVAILABILITY_BADGES = {"low_stock": "badge-amber", "out_of_stock": "badge-red"}


def _category_rows() -> tuple[dict, ...]:
    """One row per category; the table and both charts on the Split tab read these rows."""
    orders = get_orders()
    units = {item["category"]: item["revenue"] for item in sum_by(orders, "category", value="qty")}
    return tuple(
        {
            **item,
            "units": int(units[item["category"]]),
            "revenue_k": round(item["revenue"] / 1000),
        }
        for item in sum_by(orders, "category")
    )


def build_composition_spec() -> GridViewSpec:
    orders = get_orders()
    revenue = sum(row["amount"] for row in orders)
    reorder = sorted(
        (row for row in get_products() if row["availability"] != "in_stock"),
        key=lambda row: (row["stock"], row["name"]),
    )
    spec = GridViewSpec(
        id="composition",
        blocks=(
            GridViewTabs(
                id="composition_tabs",
                tabs=(
                    GridViewTab(id="overview", label=_("Overview"), area="composition_overview_area", active=True),
                    GridViewTab(
                        id="tables",
                        label=_("Tables"),
                        area="composition_tables_area",
                        badge=str(len(reorder)),
                        badge_tone="warning",
                    ),
                    GridViewTab(id="split", label=_("Split"), area="composition_split_area"),
                ),
            ),
            # Overview tab: KPI cards above two charts.
            GridViewKpi(
                id="composition_kpi",
                presentation="cards",
                items=(
                    KpiSpec(label=_("Revenue"), value=USD_WHOLE.format(revenue)),
                    KpiSpec(label=_("Orders"), value=f"{len(orders):,}"),
                    KpiSpec(label=_("Units sold"), value=f"{sum(row['qty'] for row in orders):,}"),
                    KpiSpec(label=_("Average order value"), value=USD.format(revenue / len(orders))),
                ),
            ),
            # The first simple table of a spec feeds its charts: these six category
            # rows are what every chart below draws, on whichever tab it sits.
            GridViewTable(
                id="composition_categories",
                title=_("Sales by category"),
                backend="simple",
                rows=_category_rows(),
                columns=(
                    GridViewColumn(id="category", label=_("Category"), field="category"),
                    GridViewColumn(id="orders", label=_("Orders"), field="orders", type="number", align="right"),
                    GridViewColumn(id="units", label=_("Units"), field="units", type="number", align="right"),
                    GridViewColumn(
                        id="revenue",
                        label=_("Revenue"),
                        field="revenue",
                        type="currency",
                        align="right",
                        currency_formatter=USD_WHOLE,
                    ),
                ),
            ),
            GridViewCharts(
                id="composition_revenue_chart",
                presentation="single",
                charts=(
                    GridViewChart(
                        id="composition_revenue",
                        type="bar",
                        title=_("Revenue by category, USD thousands"),
                        x="category",
                        options={
                            "series": [{"key": "revenue_k", "label": _("Revenue"), "color": REVENUE_COLOR}],
                            "y_axis_format": "symbol",
                            "y_axis_symbol": "K",
                            "height": 320,
                            **CHART_THEME,
                        },
                    ),
                ),
            ),
            GridViewCharts(
                id="composition_units_chart",
                presentation="single",
                charts=(
                    GridViewChart(
                        id="composition_units",
                        type="donut",
                        title=_("Units sold by category"),
                        options={"label_key": "category", "value_key": "units", "height": 320, **CHART_THEME},
                    ),
                ),
            ),
            GridViewCharts(
                id="composition_orders_chart",
                presentation="single",
                charts=(
                    GridViewChart(
                        id="composition_order_count",
                        type="bar",
                        title=_("Orders by category"),
                        x="category",
                        options={
                            "series": [{"key": "orders", "label": _("Orders"), "color": "#4a86cf"}],
                            "orientation": "horizontal",
                            "height": 300,
                            **CHART_THEME,
                        },
                    ),
                ),
            ),
            # Tables tab: two independent worklists side by side.
            GridViewTable(
                id="composition_orders",
                title=_("Newest orders"),
                backend="simple",
                striped=True,
                rows=get_recent_orders(len(reorder)),
                columns=(
                    GridViewColumn(id="number", label=_("Order"), field="number"),
                    GridViewColumn(id="customer", label=_("Customer"), field="customer"),
                    GridViewColumn(
                        id="amount",
                        label=_("Amount"),
                        field="amount",
                        type="currency",
                        align="right",
                        currency_formatter=USD,
                    ),
                    status_column(),
                ),
            ),
            GridViewTable(
                id="composition_reorder",
                title=_("Products to reorder"),
                backend="simple",
                striped=True,
                rows=tuple(reorder),
                columns=(
                    GridViewColumn(id="name", label=_("Product"), field="name"),
                    GridViewColumn(id="stock", label=_("In stock"), field="stock", type="number", align="right"),
                    GridViewColumn(
                        id="availability",
                        label=_("Availability"),
                        field="availability",
                        renderer="badge",
                        extra={"badges": AVAILABILITY_BADGES, "badge_labels": AVAILABILITY_LABELS},
                    ),
                ),
            ),
        ),
        layout=GridViewLayout(
            root=GridViewArea(
                id="root",
                blocks=("composition_tabs",),
                areas=(
                    GridViewArea(
                        id="composition_overview_area",
                        blocks=("composition_kpi",),
                        areas=(
                            GridViewArea(
                                id="composition_overview_charts",
                                type="split",
                                areas=(
                                    GridViewArea(id="composition_revenue_area", blocks=("composition_revenue_chart",)),
                                    GridViewArea(id="composition_units_area", blocks=("composition_units_chart",)),
                                ),
                            ),
                        ),
                    ),
                    GridViewArea(
                        id="composition_tables_area",
                        type="split",
                        areas=(
                            GridViewArea(
                                id="composition_orders_area", type="table-card", blocks=("composition_orders",)
                            ),
                            GridViewArea(
                                id="composition_reorder_area", type="table-card", blocks=("composition_reorder",)
                            ),
                        ),
                    ),
                    GridViewArea(
                        id="composition_split_area",
                        type="split",
                        areas=(
                            GridViewArea(
                                id="composition_split_main", type="table-card", blocks=("composition_categories",)
                            ),
                            GridViewArea(id="composition_split_aside", blocks=("composition_orders_chart",)),
                        ),
                    ),
                ),
            )
        ),
    )
    result = validate_spec(spec)
    assert result.ok, [item.message for item in result.diagnostics]
    return spec


def composition_source() -> str:
    """Builder source shown in the page's "View code" tab."""
    return inspect.getsource(build_composition_spec)
