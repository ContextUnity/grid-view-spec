"""Orders grid on AG Grid: a validated spec plus the host side of the infinite row model.

The spec declares columns, filters, and export actions. The host answers the
datasource requests (`startRow`, `endRow`, `sort`, `filters`, `q`, toolbar
params) and the set-filter dictionary requests.
"""

from __future__ import annotations

import inspect
from collections.abc import Sequence
from functools import lru_cache

from django.http import HttpRequest
from django.utils.translation import gettext as _
from grid_view_spec import GridViewSpec, validate_spec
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
from grid_view_spec.types.toolbar import (
    GridViewCounter,
    GridViewSearch,
    GridViewToolbar,
)

from demo.data import CATEGORIES, CHANNELS, ORDER_STATUSES, REGIONS, get_grid_sales
from demo.nav import DOCS_URL
from demo.showcases.rows import (
    Row,
    filter_grid_rows,
    grid_block,
    grid_dictionary,
    sort_grid_rows,
)
from demo.showcases.shared import DATE, STATUS_BADGES, STATUS_LABELS, USD

ROWS_ENDPOINT = "/data-grid/rows/"
EXPORT_ROW_LIMIT = 500

# Badge classes shipped by the package stylesheet, keyed by order status.
# The grid rows carry the readable status, so the cell, the set-filter list,
# the search, and the export all show the same word.
_STATUS_NAMES = tuple(STATUS_LABELS[status] for status in ORDER_STATUSES)
STATUS_BADGE_EXTRA = {"badges": {STATUS_LABELS[status]: badge for status, badge in STATUS_BADGES.items()}}


def _options(values: Sequence[str]) -> tuple[GridViewFilterOption, ...]:
    return tuple(GridViewFilterOption(value=value, label=value) for value in values)


def _set_filter(column: str, label: str, values: Sequence[str]) -> GridViewFilter:
    return GridViewFilter(
        id=f"{column}_column_filter",
        label=label,
        param=column,
        type="set",
        scope="server",
        options=_options(values),
    )


def order_columns() -> tuple[GridViewColumn, ...]:
    """Columns of the orders grid; the host endpoint filters and sorts by the same list."""
    return (
        GridViewColumn(id="number", label=_("Order"), field="number", width="100", min_width="100"),
        GridViewColumn(
            id="date",
            label=_("Date"),
            field="date",
            type="date",
            width="105",
            min_width="105",
            date_time_formatter=DATE,
        ),
        GridViewColumn(id="customer", label=_("Customer"), field="customer", width="175", min_width="150"),
        GridViewColumn(
            id="region",
            label=_("Region"),
            field="region",
            width="130",
            min_width="125",
            filter=_set_filter("region", _("Region"), REGIONS),
        ),
        GridViewColumn(
            id="channel",
            label=_("Channel"),
            field="channel",
            width="110",
            min_width="105",
            filter=_set_filter("channel", _("Channel"), CHANNELS),
        ),
        GridViewColumn(id="product", label=_("Product"), field="product", width="200", min_width="170"),
        # Hidden by default; the gear button brings it back.
        GridViewColumn(id="category", label=_("Category"), field="category", width="125", min_width="120", hidden=True),
        GridViewColumn(id="qty", label=_("Qty"), field="qty", type="number", align="right", width="70", min_width="65"),
        GridViewColumn(
            id="amount",
            label=_("Amount"),
            field="amount",
            type="currency",
            align="right",
            width="110",
            min_width="105",
            currency_formatter=USD,
        ),
        GridViewColumn(
            id="status",
            label=_("Status"),
            field="status",
            renderer="badge",
            width="120",
            min_width="115",
            filter=_set_filter("status", _("Status"), _STATUS_NAMES),
            extra=STATUS_BADGE_EXTRA,
        ),
    )


def build_ag_grid_spec(*, category: str = "", backend: str = "ag_grid", total: int = 0) -> GridViewSpec:
    selected = tuple(item for item in category.split(",") if item in CATEGORIES)
    is_grid = backend == "ag_grid"
    spec = GridViewSpec(
        id="sales_grid",
        config=GridViewConfig(page_state_scope="ag-grid-showcase"),
        blocks=(
            GridViewToolbar(
                id="sales_grid_toolbar",
                search=GridViewSearch(bind="sales_grid_table", backend="ag_grid", placeholder=_("Search orders")),
                filters="sales_grid_filters",
                actions="sales_grid_actions",
                target="sales_grid_table",
                # The runtime updates the counter from each response's `lastRow`.
                counters=(GridViewCounter(id="orders", label=_("Orders"), value=total, total=total),),
            ),
            GridViewFilters(
                id="sales_grid_filters",
                schema=(
                    GridViewFilter(
                        id="category",
                        label=_("Category"),
                        param="category",
                        type="multiselect",
                        scope="server",
                        options=_options(CATEGORIES),
                    ),
                ),
                state=GridViewFilterState(values={"category": selected} if selected else {}),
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
                datasource=GridViewDataSource(endpoint=ROWS_ENDPOINT, row_id="id") if is_grid else None,
                extra=(
                    {
                        "cache_block_size": 100,
                        "row_height": 36,
                        "fit_columns": True,
                        "filters_selector": "#block-sales_grid_toolbar",
                        "dictionary_url": f"{ROWS_ENDPOINT}?action=dictionary",
                    }
                    if is_grid
                    else {}
                ),
                settings=("modal",),
                columns=order_columns(),
            ),
        ),
        layout=GridViewLayout(root=GridViewArea(id="root", blocks=("sales_grid_toolbar", "sales_grid_table"))),
    )
    result = validate_spec(spec)
    assert result.ok, [item.message for item in result.diagnostics]
    return spec


# ── Host side of the infinite row model ─────────────────────────────────────

_TOOLBAR_PARAMS = {"category": "category"}
_DICTIONARY_ORDER: dict[str, Sequence[str]] = {"region": REGIONS, "channel": CHANNELS, "status": _STATUS_NAMES}


@lru_cache(maxsize=1)
def _grid_orders() -> tuple[Row, ...]:
    return tuple({**order, "status": STATUS_LABELS[str(order["status"])]} for order in get_grid_sales())


def _query_orders(request: HttpRequest, *, skip_column: str = "") -> list[Row]:
    columns = order_columns()
    rows = filter_grid_rows(
        _grid_orders(), request.GET, columns=columns, toolbar_params=_TOOLBAR_PARAMS, skip_column=skip_column
    )
    return sort_grid_rows(rows, request.GET, columns=columns)


def load_ag_grid_page(request: HttpRequest) -> tuple[GridViewSpec, tuple[Row, ...]]:
    spec = build_ag_grid_spec(category=request.GET.get("category", ""), total=len(_grid_orders()))
    return spec, ()


def load_ag_grid_rows(request: HttpRequest) -> dict[str, object] | None:
    """Answer a datasource block request or a set-filter dictionary request.

    Returns ``None`` for a dictionary request on a column that has no set filter.
    """
    if request.GET.get("action") == "dictionary":
        field = request.GET.get("field", "")
        if field not in _DICTIONARY_ORDER:
            return None
        return grid_dictionary(_query_orders(request, skip_column=field), field, _DICTIONARY_ORDER[field])
    return grid_block(_query_orders(request), request.GET)


def load_ag_grid_export_page(request: HttpRequest) -> tuple[GridViewSpec, tuple[Row, ...]]:
    """Replay the grid's current query as a server-rendered table for PDF/XLSX.

    The export carries the same search, toolbar filter, column filters, and
    sort as the grid; it is capped so a demo PDF stays small.
    """
    rows = _query_orders(request)
    spec = build_ag_grid_spec(category=request.GET.get("category", ""), backend="simple", total=len(rows))
    return spec, tuple(rows[:EXPORT_ROW_LIMIT])


def ag_grid_page_copy() -> dict[str, object]:
    """Texts for the page around the grid."""
    return {
        "badge": _("AG Grid, infinite row model"),
        "page_title": _("Orders grid"),
        "page_subtitle": _(
            "All 2,400 sample orders in one virtualized grid. The browser fetches 100 rows at a time; "
            "sorting, filtering, and search run on the Django side."
        ),
        "docs_url": DOCS_URL + "tables/ag-grid/",
        "highlights": [
            {
                "title": _("Scroll and sort"),
                "desc": _(
                    "Scroll to load further blocks, then click the Amount header: the order comes back from the server."
                ),
            },
            {
                "title": _("Filter by value"),
                "desc": _(
                    "Open the filter icon on Region, Channel, or Status. Counts follow the other active filters."
                ),
            },
            {
                "title": _("Smart search"),
                "desc": _(
                    "Type tent to match any column, region:Europe to scope a term to one column, or -returned to exclude."
                ),
            },
            {
                "title": _("Export the current slice"),
                "desc": _("PDF and XLSX repeat the active search, filters, and sort (first 500 rows)."),
            },
        ],
        "host_boundary": _(
            "Serves /data-grid/rows/: slices startRow to endRow, applies the sort model, column filters, "
            "toolbar filter, and search, returns the filtered total, and answers set-filter value requests."
        ),
        "spec_boundary": _(
            "Declares columns, formatters, and filters once; boots AG Grid with the infinite datasource, "
            "the toolbar, column settings, and export links that follow the grid state."
        ),
        "page_state_demo": True,
        "contract": inspect.getsource(order_columns) + "\n\n" + inspect.getsource(build_ag_grid_spec),
    }
