"""The live example on the overview page: its source is shown next to its output."""

from __future__ import annotations

import inspect

from grid_view_spec import GridViewSpec, validate_spec
from grid_view_spec.types.content import (
    GridViewChart,
    GridViewCharts,
    GridViewKpi,
    KpiSpec,
)
from grid_view_spec.types.layout import GridViewArea, GridViewLayout
from grid_view_spec.types.table_v2 import GridViewColumn, GridViewTable

from demo.data import get_orders, sum_by
from demo.showcases.shared import CHART_THEME, USD_WHOLE


def build_home_example(rows: tuple[dict, ...]) -> GridViewSpec:
    return GridViewSpec(
        id="home_example",
        blocks=(
            GridViewKpi(
                id="totals",
                presentation="cards",
                items=(
                    KpiSpec(
                        label="Revenue",
                        value=sum(row["revenue"] for row in rows),
                        format="currency",
                        currency_formatter=USD_WHOLE,
                        delta="+12.4%",
                        delta_tone="success",
                        subtitle="vs previous period",
                        tooltip="Sum of revenue across all categories",
                        href="#categories",
                    ),
                    KpiSpec(
                        label="Orders",
                        column_key="orders",
                        aggregate="sum",
                        format="number",
                        delta="+38",
                        delta_tone="default",
                        subtitle="across all categories",
                        tooltip="Total order count summed from the table below",
                        href="#categories",
                    ),
                ),
            ),
            GridViewCharts(
                id="by_category",
                charts=(
                    GridViewChart(
                        id="revenue_chart",
                        type="bar",
                        x="category",
                        y=("revenue",),
                        data=rows,
                        options={"height": 240, **CHART_THEME},
                    ),
                ),
            ),
            GridViewTable(
                id="categories",
                backend="simple",
                rows=rows,
                columns=(
                    GridViewColumn(
                        id="category",
                        label="Category",
                        field="category",
                        copyable=True,
                        header_tooltip="Click any cell to copy the category name",
                    ),
                    GridViewColumn(
                        id="orders",
                        label="Orders",
                        field="orders",
                        type="number",
                        align="right",
                        header_tooltip="Total number of orders in this category",
                    ),
                    GridViewColumn(
                        id="revenue",
                        label="Revenue",
                        field="revenue",
                        type="currency",
                        align="right",
                        currency_formatter=USD_WHOLE,
                    ),
                ),
            ),
        ),
        layout=GridViewLayout(
            root=GridViewArea(id="root", blocks=("totals", "by_category", "categories")),
        ),
    )


def load_home_example() -> tuple[GridViewSpec, tuple[dict, ...], str]:
    """Return the spec, its rows, and the builder source shown beside it."""
    rows = tuple(sum_by(get_orders(), "category"))
    spec = build_home_example(rows)
    result = validate_spec(spec)
    assert result.ok, [item.message for item in result.diagnostics]
    return spec, rows, inspect.getsource(build_home_example)
