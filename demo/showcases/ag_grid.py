"""AG Grid showcase: host endpoint + validated structural spec."""

from __future__ import annotations

from django.http import HttpRequest
from grid_view_spec import DateTimeFormatter, GridViewSpec, validate_spec
from grid_view_spec.types import GridViewConfig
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
    GridViewDataSource,
    GridViewTable,
)
from grid_view_spec.types.toolbar import GridViewSearch, GridViewToolbar

REGION_OPTIONS = (
    GridViewFilterOption(value="East", label="East"),
    GridViewFilterOption(value="North", label="North"),
    GridViewFilterOption(value="South", label="South"),
    GridViewFilterOption(value="West", label="West"),
)


def build_ag_grid_spec(*, region: str = "", backend: str = "ag_grid") -> GridViewSpec:
    selected_regions = tuple(item for item in region.split(",") if item)
    spec = GridViewSpec(
        id="sales_grid",
        config=GridViewConfig(page_state_scope="ag-grid-showcase"),
        blocks=(
            GridViewToolbar(
                id="sales_grid_toolbar",
                search=GridViewSearch(bind="sales_grid_table", backend="ag_grid"),
                filters="sales_grid_filters",
                actions="sales_grid_actions",
                target="sales_grid_table",
            ),
            GridViewFilters(
                id="sales_grid_filters",
                schema=(
                    GridViewFilter(
                        id="region",
                        label="Region",
                        param="region",
                        type="multiselect",
                        scope="server",
                        options=REGION_OPTIONS,
                    ),
                ),
                state=GridViewFilterState(values={"region": selected_regions} if selected_regions else {}),
                target="sales_grid_table",
                navigate_on_change=False,
            ),
            GridViewActions(
                id="sales_grid_actions",
                items=(
                    GridViewExportAction(
                        id="sales_grid_pdf",
                        label="PDF",
                        format="pdf",
                        target="sales_grid_table",
                        params={"builder": "sales_grid"},
                    ),
                    GridViewExportAction(
                        id="sales_grid_xlsx",
                        label="XLSX",
                        format="xlsx",
                        target="sales_grid_table",
                        params={"builder": "sales_grid"},
                    ),
                ),
            ),
            GridViewTable(
                id="sales_grid_table",
                backend=backend,
                datasource=(
                    GridViewDataSource(endpoint="/data-grid/rows/", row_id="id")
                    if backend == "ag_grid"
                    else None
                ),
                extra=(
                    {"cache_block_size": 100, "filters_selector": "#block-sales_grid_toolbar"}
                    if backend == "ag_grid"
                    else {}
                ),
        settings=("modal",),
                columns=(
                    GridViewColumn(id="id", label="Order", field="id", type="number"),
                    GridViewColumn(
                        id="date",
                        label="Date",
                        field="date",
                        type="date",
                        date_time_formatter=DateTimeFormatter(
                            format="date",
                            locale="en-US",
                            timezone="UTC",
                            empty_value="<invalid date>",
                        ),
                    ),
                    GridViewColumn(
                        id="region",
                        label="Region",
                        field="region",
                        filter=GridViewFilter(
                            id="region_column_filter",
                            label="Region",
                            param="region",
                            type="set",
                            scope="server",
                            options=REGION_OPTIONS,
                        ),
                    ),
                    GridViewColumn(
                        id="product",
                        label="Product",
                        field="product",
                        filter=GridViewFilter(
                            id="product_column_filter",
                            label="Product",
                            param="product",
                            type="text",
                            scope="server",
                        ),
                    ),
                    GridViewColumn(id="qty", label="Quantity", field="qty", type="number"),
                    GridViewColumn(id="amount", label="Amount", field="amount", type="currency"),
                    GridViewColumn(id="status", label="Status", field="status"),
                ),
            ),
        ),
        layout=GridViewLayout(
            root=GridViewArea(id="root", blocks=("sales_grid_toolbar", "sales_grid_table"))
        ),
    )
    result = validate_spec(spec)
    assert result.ok, [item.message for item in result.diagnostics]
    return spec


def load_ag_grid_page(request: HttpRequest) -> tuple[GridViewSpec, tuple[dict[str, object], ...]]:
    return build_ag_grid_spec(region=request.GET.get("region", "")), ()


def load_ag_grid_export_page(request: HttpRequest) -> tuple[GridViewSpec, tuple[dict[str, object], ...]]:
    """Use the current AG Grid query to produce a normal table export job."""
    region = request.GET.get("region", "")
    selected_regions = {item for item in region.split(",") if item}
    query = request.GET.get("q", "").casefold().strip()
    from demo.data import get_grid_sales

    rows = tuple(
        row
        for row in get_grid_sales()
        if (not selected_regions or row["region"] in selected_regions)
        and (not query or query in " ".join(str(value) for value in row.values()).casefold())
    )
    return build_ag_grid_spec(region=region, backend="simple"), rows
