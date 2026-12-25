"""Sales dashboard: two specs that share one request-aware loader.

The loader reads the request (filters, search, page), filters the order book once,
and derives every number on the page from that slice: ``example_dashboard`` shows
the filter bar, KPIs, and charts; ``example_orders`` shows the paginated order list.
Facet counts follow the exclude-own rule, so a filter can still be widened.

The order list is a separate spec on purpose: a simple table refreshes the charts
of its own spec from its visible rows, which would replace the pre-aggregated
year totals with the ten rows on the current page.
"""

from __future__ import annotations

import inspect
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from django.http import HttpRequest
from django.utils.translation import gettext as _
from grid_view_spec import GridViewSpec, validate_spec
from grid_view_spec.search.engine import match_toolbar_query
from grid_view_spec.search.facets import apply_faceted_options, compute_row_facets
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
    GridViewCounter,
    GridViewSearch,
    GridViewToolbar,
)

from demo.data import (
    CATEGORIES,
    CHANNELS,
    ORDER_STATUSES,
    REGIONS,
    get_orders,
    revenue_by_month,
    sum_by,
)
from demo.showcases.shared import (
    CHART_THEME,
    DATE,
    STATUS_BADGES,
    STATUS_LABELS,
    USD,
    USD_WHOLE,
)

FACET_PARAMS: tuple[str, ...] = ("region", "status", "category", "channel")
# Search covers the columns the order list shows by default, so an export of the
# same query (the export re-applies ``q`` to the exported columns) returns the same rows.
SEARCH_FIELDS: tuple[str, ...] = ("number", "date", "customer", "region", "product", "status")
PAGE_SIZES: tuple[int, ...] = (10, 25, 50)

CHANNEL_COLORS = {"Wholesale": "#d9803f", "Online": "#4a86cf", "Retail": "#3aa574"}
REVENUE_COLOR = "#d9803f"

Selections = Mapping[str, tuple[str, ...]]


@dataclass(frozen=True, slots=True)
class ExampleDashboardPage:
    dashboard_spec: GridViewSpec
    orders_spec: GridViewSpec
    rows: tuple[dict, ...]  # every order in the filtered slice (what an export contains)
    page_rows: tuple[dict, ...]  # the slice of ``rows`` rendered on the current page

    @property
    def spec(self) -> GridViewSpec:
        """The spec that owns the exported table."""
        return self.orders_spec

    source: str = ""  # builder source shown in the "View code" tab


def selected_values(request: HttpRequest, name: str) -> tuple[str, ...]:
    """Read a multiselect parameter sent as ``?a=x&a=y`` or ``?a=x,y``."""
    return tuple(value for item in request.GET.getlist(name) for value in item.split(",") if value)


def matches_query(row: Mapping[str, object], query: str) -> bool:
    if not query:
        return True
    cells = {key: str(row[key]) for key in SEARCH_FIELDS}
    return match_toolbar_query(" ".join(cells.values()), query, cells=tuple(cells.values()), cells_by_key=cells)


def filter_orders(
    orders: Sequence[dict], selections: Selections, query: str, *, exclude: str | None = None
) -> tuple[dict, ...]:
    """Apply every active facet and the search; ``exclude`` skips one facet (exclude-own)."""
    active = [(param, values) for param, values in selections.items() if values and param != exclude]
    return tuple(
        row for row in orders if all(row[param] in values for param, values in active) and matches_query(row, query)
    )


def order_filter_schema(params: Sequence[str] = FACET_PARAMS) -> tuple[GridViewFilter, ...]:
    labels = {
        "region": (_("Region"), tuple((value, value) for value in REGIONS)),
        "status": (_("Status"), tuple((value, STATUS_LABELS[value]) for value in ORDER_STATUSES)),
        "category": (_("Category"), tuple((value, value) for value in CATEGORIES)),
        "channel": (_("Channel"), tuple((value, value) for value in CHANNELS)),
    }
    return tuple(
        GridViewFilter(
            id=param,
            label=labels[param][0],
            param=param,
            type="multiselect",
            options=tuple(GridViewFilterOption(value=value, label=label) for value, label in labels[param][1]),
        )
        for param in params
    )


def faceted_order_filters(
    orders: Sequence[dict], selections: Selections, query: str, params: Sequence[str] = FACET_PARAMS
) -> tuple[GridViewFilter, ...]:
    """Filter schema whose option counts reflect the other filters and the search."""
    schema = order_filter_schema(params)
    facets = compute_row_facets(
        schema,
        apply_filters=lambda exclude: filter_orders(orders, selections, query, exclude=exclude),
    )
    return apply_faceted_options(schema, facets)


def status_column() -> GridViewColumn:
    return GridViewColumn(
        id="status",
        label=_("Status"),
        field="status",
        renderer="badge",
        extra={"badges": STATUS_BADGES, "badge_labels": STATUS_LABELS},
    )


def _thousands(value: float) -> int:
    return round(value / 1000)


def _chart(chart: GridViewChart) -> GridViewCharts:
    return GridViewCharts(id=f"{chart.id}_block", presentation="single", charts=(chart,))


def build_dashboard_spec(
    *,
    slice_rows: Sequence[dict],
    filters: tuple[GridViewFilter, ...],
    selections: Selections,
    query: str,
) -> GridViewSpec:
    revenue = sum(row["amount"] for row in slice_rows)
    count = len(slice_rows)
    returned = sum(row["status"] == "returned" for row in slice_rows)
    by_channel = {item["channel"]: item["orders"] for item in sum_by(slice_rows, "channel")}
    channel_by_region = [
        {
            "region": region,
            **{
                channel: _thousands(
                    sum(r["amount"] for r in slice_rows if r["region"] == region and r["channel"] == channel)
                )
                for channel in CHANNELS
            },
        }
        for region in REGIONS
    ]
    return GridViewSpec(
        id="example_dashboard",
        blocks=(
            GridViewFilters(
                id="dashboard_filters",
                schema=filters,
                state=GridViewFilterState(values={k: v for k, v in selections.items() if v}),
                facets=True,
            ),
            GridViewToolbar(
                id="dashboard_toolbar",
                search=GridViewSearch(
                    backend="server",
                    value=query,
                    placeholder=_("Search orders, e.g. tent+europe"),
                    saved=False,
                ),
                filters="dashboard_filters",
            ),
            GridViewKpi(
                id="dashboard_kpi",
                presentation="cards",
                items=(
                    KpiSpec(label=_("Revenue"), value=USD_WHOLE.format(revenue)),
                    KpiSpec(label=_("Orders"), value=f"{count:,}"),
                    KpiSpec(label=_("Average order value"), value=USD.format(revenue / count) if count else "—"),
                    KpiSpec(
                        label=_("Return rate"),
                        value=f"{returned / count:.1%}" if count else "—",
                        tone="warning" if count and returned / count > 0.05 else "default",
                    ),
                ),
            ),
            _chart(
                GridViewChart(
                    id="revenue_trend",
                    type="line",
                    title=_("Monthly revenue, USD thousands"),
                    x="month",
                    data=tuple({**m, "revenue_k": _thousands(m["revenue"])} for m in revenue_by_month(slice_rows)),
                    options={
                        "series": [{"key": "revenue_k", "label": _("Revenue"), "color": REVENUE_COLOR}],
                        "y_axis_format": "symbol",
                        "y_axis_symbol": "K",
                        "height": 300,
                        **CHART_THEME,
                    },
                )
            ),
            _chart(
                GridViewChart(
                    id="channel_mix",
                    type="donut",
                    title=_("Orders by channel"),
                    data=tuple(
                        {"channel": channel, "orders": by_channel[channel], "color": CHANNEL_COLORS[channel]}
                        for channel in CHANNELS
                        if by_channel.get(channel)
                    ),
                    options={
                        "label_key": "channel",
                        "value_key": "orders",
                        "pie_variant": "center-total",
                        "overlay": {"title": _("Orders"), "value": f"{count:,}"},
                        "height": 300,
                        **CHART_THEME,
                    },
                )
            ),
            _chart(
                GridViewChart(
                    id="revenue_by_category",
                    type="bar",
                    title=_("Revenue by category, USD thousands"),
                    x="category",
                    data=tuple(
                        {"category": item["category"], "revenue_k": _thousands(item["revenue"])}
                        for item in reversed(sum_by(slice_rows, "category"))
                    ),
                    options={
                        "series": [{"key": "revenue_k", "label": _("Revenue"), "color": REVENUE_COLOR}],
                        "orientation": "horizontal",
                        "y_axis_format": "symbol",
                        "y_axis_symbol": "K",
                        "height": 300,
                        **CHART_THEME,
                    },
                )
            ),
            _chart(
                GridViewChart(
                    id="channel_by_region",
                    type="bar",
                    title=_("Revenue by region and channel, USD thousands"),
                    x="region",
                    data=tuple(channel_by_region),
                    options={
                        "series": [
                            {"key": channel, "label": channel, "color": CHANNEL_COLORS[channel]} for channel in CHANNELS
                        ],
                        "y_axis_format": "symbol",
                        "y_axis_symbol": "K",
                        "height": 300,
                        **CHART_THEME,
                    },
                )
            ),
        ),
        layout=GridViewLayout(
            root=GridViewArea(
                id="root",
                blocks=("dashboard_toolbar", "dashboard_kpi"),
                areas=(
                    GridViewArea(
                        id="dashboard_trend_row",
                        type="split",
                        areas=(
                            GridViewArea(id="dashboard_trend_area", blocks=("revenue_trend_block",)),
                            GridViewArea(id="dashboard_status_area", blocks=("channel_mix_block",)),
                        ),
                    ),
                    GridViewArea(
                        id="dashboard_breakdown_row",
                        type="split",
                        areas=(
                            GridViewArea(id="dashboard_category_area", blocks=("revenue_by_category_block",)),
                            GridViewArea(id="dashboard_channel_area", blocks=("channel_by_region_block",)),
                        ),
                    ),
                ),
            )
        ),
    )


def build_orders_spec(*, total: int, page: int, page_size: int) -> GridViewSpec:
    return GridViewSpec(
        id="example_orders",
        blocks=(
            GridViewToolbar(
                id="orders_toolbar",
                counters=(GridViewCounter(id="orders_in_slice", label=_("Orders in this slice"), value=f"{total:,}"),),
                actions="orders_exports",
                clear_all=False,
                target="example_worklist",
            ),
            GridViewActions(
                id="orders_exports",
                items=tuple(
                    GridViewExportAction(
                        id=fmt,
                        label=fmt.upper(),
                        format=fmt,
                        target="example_worklist",
                        params={"builder": "example_dashboard"},
                    )
                    for fmt in ("pdf", "xlsx")
                ),
            ),
            GridViewTable(
                id="example_worklist",
                title=_("Orders"),
                backend="simple",
                striped=True,
                settings=("modal",),
                empty_message=_("No orders match the current filters."),
                columns=(
                    GridViewColumn(id="number", label=_("Order"), field="number", width="120px"),
                    GridViewColumn(
                        id="date", label=_("Date"), field="date", type="date", date_time_formatter=DATE, width="120px"
                    ),
                    GridViewColumn(id="customer", label=_("Customer"), field="customer"),
                    GridViewColumn(id="region", label=_("Region"), field="region"),
                    GridViewColumn(id="country", label=_("Country"), field="country", hidden=True),
                    GridViewColumn(id="channel", label=_("Channel"), field="channel", hidden=True),
                    GridViewColumn(id="product", label=_("Product"), field="product"),
                    GridViewColumn(id="sku", label=_("SKU"), field="sku", hidden=True),
                    GridViewColumn(id="category", label=_("Category"), field="category", hidden=True),
                    GridViewColumn(id="rep", label=_("Sales rep"), field="rep", hidden=True),
                    GridViewColumn(id="qty", label=_("Units"), field="qty", type="number", align="right"),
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
                pagination=GridViewTablePagination(
                    page=page,
                    page_size=page_size,
                    total=total,
                    mode="fragment",
                    fragment_endpoint="/example/",
                    page_endpoint="/example/",
                    fragment_target="#dashboard-orders",
                    fragment_swap="innerHTML",
                    page_size_options=PAGE_SIZES,
                ),
            ),
        ),
        layout=GridViewLayout(
            root=GridViewArea(
                id="root",
                areas=(
                    GridViewArea(
                        id="orders_card",
                        type="table-card",
                        blocks=("orders_toolbar", "example_worklist"),
                    ),
                ),
            )
        ),
    )


def _int_param(request: HttpRequest, name: str, default: int) -> int:
    try:
        return int(request.GET.get(name, default))
    except ValueError:
        return default


def load_example_dashboard(request: HttpRequest) -> ExampleDashboardPage:
    orders = tuple(reversed(get_orders()))  # newest first
    selections = {param: selected_values(request, param) for param in FACET_PARAMS}
    query = request.GET.get("q", "").strip()
    slice_rows = filter_orders(orders, selections, query)

    page_size = _int_param(request, "page_size", PAGE_SIZES[0])
    if page_size not in PAGE_SIZES:
        page_size = PAGE_SIZES[0]
    last_page = max(1, -(-len(slice_rows) // page_size))
    page = min(max(1, _int_param(request, "page", 1)), last_page)

    dashboard_spec = build_dashboard_spec(
        slice_rows=slice_rows,
        filters=faceted_order_filters(orders, selections, query),
        selections=selections,
        query=query,
    )
    orders_spec = build_orders_spec(total=len(slice_rows), page=page, page_size=page_size)
    for spec in (dashboard_spec, orders_spec):
        result = validate_spec(spec)
        assert result.ok, [item.message for item in result.diagnostics]
    return ExampleDashboardPage(
        dashboard_spec=dashboard_spec,
        orders_spec=orders_spec,
        rows=slice_rows,
        page_rows=slice_rows[(page - 1) * page_size : page * page_size],
        source=inspect.getsource(build_dashboard_spec) + "\n\n" + inspect.getsource(build_orders_spec),
    )
