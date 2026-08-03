"""Showcase 2: Rich dashboard.

Demonstrates correct integrated UI:
- GridViewFilters
- GridViewToolbar containing search + export buttons (PDF + XLSX)
- Column settings gear (provided by the runtime in table header)
- GridViewKpi + GridViewCharts
- GridViewTable
- Export actions live inside the toolbar (not as separate block)
"""

from __future__ import annotations

from dataclasses import dataclass

from django.http import HttpRequest

from grid_view_spec import GridViewSpec, validate_spec
from grid_view_spec.types.actions import GridViewActions, GridViewExportAction
from grid_view_spec.types.content import (
    GridViewChart,
    GridViewCharts,
    GridViewKpi,
    KpiSpec,
)
from grid_view_spec.types.filters_v2 import (
    GridViewFilter,
    GridViewFilterOption,
    GridViewFilterState,
    GridViewFilters,
)
from grid_view_spec.types.layout import GridViewArea, GridViewLayout
from grid_view_spec.types.table_v2 import (
    GridViewColumn,
    GridViewTable,
    GridViewTableSettings,
)
from grid_view_spec.types.toolbar import GridViewSearch, GridViewToolbar

from demo.data import get_sales, group_sales_by_region


@dataclass(frozen=True, slots=True)
class DashboardPage:
    spec: GridViewSpec
    rows: tuple[dict, ...]
    # extra context for template / export title if needed
    title: str = "Sales Dashboard"


def build_dashboard_spec(
    region_chart_data: list[dict] | None = None,
    filter_values: dict | None = None,
    facet_options: tuple[
        tuple[GridViewFilterOption, ...], tuple[GridViewFilterOption, ...]
    ]
    | None = None,
    fragment_endpoint: str = "",
) -> GridViewSpec:
    """Build the dashboard spec. chart data is prepared by the loader (host side)."""
    chart_data = region_chart_data or []
    fv = filter_values or {}
    region_options, status_options = facet_options or (
        (
            GridViewFilterOption(value="West", label="West"),
            GridViewFilterOption(value="East", label="East"),
            GridViewFilterOption(value="South", label="South"),
            GridViewFilterOption(value="North", label="North"),
        ),
        (
            GridViewFilterOption(value="shipped", label="Shipped"),
            GridViewFilterOption(value="pending", label="Pending"),
        ),
    )
    spec = GridViewSpec(
        id="sales_dashboard",
        blocks=(
            # Filters (page-wide bar above toolbar; server-side for demo so filtering + state work)
            GridViewFilters(
                id="sales_filters",
                schema=(
                    GridViewFilter(
                        id="region",
                        label="Region",
                        param="region",
                        type="multiselect",
                        options=region_options,
                    ),
                    GridViewFilter(
                        id="status",
                        label="Status",
                        param="status",
                        type="select",
                        options=status_options,
                    ),
                ),
                state=GridViewFilterState(values=fv),
                target="sales_table",
                fragment_endpoint=fragment_endpoint,
                fragment_target="filters-demo" if fragment_endpoint else "",
                facets=bool(fragment_endpoint),
            ),
            # Toolbar with search + export buttons (PDF/XLSX) + column settings button
            GridViewToolbar(
                id="sales_toolbar",
                search=GridViewSearch(bind="sales_table", backend="client"),
                filters="sales_filters",
                actions="sales_actions",
                target="sales_table",
            ),
            # KPI (values computed from rows at render time)
            GridViewKpi(
                id="sales_kpi",
                items=(
                    KpiSpec(
                        label="Revenue",
                        column_key="amount",
                        aggregate="sum",
                        format="currency",
                    ),
                    KpiSpec(
                        label="Orders",
                        column_key="id",
                        aggregate="count",
                        format="number",
                    ),
                    KpiSpec(
                        label="Units Sold",
                        column_key="qty",
                        aggregate="sum",
                        format="number",
                    ),
                ),
                presentation="strip",
            ),
            # Charts - data supplied by host
            GridViewCharts(
                id="sales_charts",
                charts=(
                    GridViewChart(
                        id="by_region",
                        type="bar",
                        title="Revenue by Region",
                        x="region",
                        y=("revenue",),
                        data=chart_data,
                    ),
                ),
                presentation="grid",
            ),
            # Main table
            GridViewTable(
                id="sales_table",
                backend="simple",
                columns=(
                    GridViewColumn(id="id", label="#", field="id", width="50px"),
                    GridViewColumn(id="date", label="Date", field="date"),
                    GridViewColumn(id="region", label="Region", field="region"),
                    GridViewColumn(id="product", label="Product", field="product"),
                    GridViewColumn(
                        id="qty", label="Qty", field="qty", type="number", align="right"
                    ),
                    GridViewColumn(
                        id="amount",
                        label="Amount",
                        field="amount",
                        type="currency",
                        align="right",
                    ),
                    GridViewColumn(id="status", label="Status", field="status"),
                ),
                striped=True,
                settings=GridViewTableSettings(
                    columns=True, order=True
                ),  # explicit column settings
            ),
            # Actions block referenced by the toolbar (export buttons appear in the toolbar)
            GridViewActions(
                id="sales_actions",
                items=(
                    GridViewExportAction(
                        id="pdf",
                        label="PDF",
                        format="pdf",
                        target="sales_table",
                        params={"builder": "sales_dashboard"},
                    ),
                    GridViewExportAction(
                        id="xlsx",
                        label="XLSX",
                        format="xlsx",
                        target="sales_table",
                        params={"builder": "sales_dashboard"},
                    ),
                ),
            ),
        ),
        layout=GridViewLayout(
            root=GridViewArea(
                id="root",
                blocks=(
                    "sales_toolbar",  # toolbar with search + export + columns gear
                    "sales_kpi",
                    "sales_charts",
                    "sales_table",
                ),
            )
        ),
    )
    result = validate_spec(spec)
    assert result.ok, [d.message for d in result.diagnostics]
    return spec


def load_dashboard_page(
    request: HttpRequest, *, fragment_endpoint: str = ""
) -> DashboardPage:
    all_rows = list(get_sales())

    # Parse filters from GET for server-side filtering and state
    region_vals = request.GET.getlist("region")
    status_val = request.GET.get("status")
    fv: dict = {}
    if region_vals:
        fv["region"] = tuple(region_vals)
    if status_val:
        fv["status"] = status_val  # scalar for select

    # Filter rows server side
    rows = all_rows
    if region_vals:
        rows = [r for r in rows if r["region"] in region_vals]
    if status_val:
        rows = [r for r in rows if r["status"] == status_val]
    rows = tuple(rows)

    # Chart from filtered for demo
    region_data = group_sales_by_region(list(rows))

    facet_rows = all_rows
    facet_options = (
        tuple(
            GridViewFilterOption(
                value=region,
                label=region,
                count=sum(row["region"] == region for row in facet_rows),
                disabled=not any(row["region"] == region for row in facet_rows),
            )
            for region in ("West", "East", "South", "North")
        ),
        tuple(
            GridViewFilterOption(
                value=status,
                label=status.title(),
                count=sum(row["status"] == status for row in facet_rows),
                disabled=not any(row["status"] == status for row in facet_rows),
            )
            for status in ("shipped", "pending")
        ),
    )
    spec = build_dashboard_spec(
        region_chart_data=region_data,
        filter_values=fv,
        facet_options=facet_options if fragment_endpoint else None,
        fragment_endpoint=fragment_endpoint,
    )

    return DashboardPage(spec=spec, rows=rows)
