"""Component catalog: one small, validated spec per building block.

Every preview reads the shared dataset in ``demo.data``. Each builder is shown
verbatim on its page (``inspect.getsource``), so the "Python spec" tab is always
the code that produced the preview.
"""

from __future__ import annotations

import inspect
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from urllib.parse import urlencode

from django.http import HttpRequest
from django.templatetags.static import static
from django.utils.functional import Promise
from django.utils.translation import gettext_lazy as _
from grid_view_spec import CurrencyFormatter, GridViewSpec, validate_spec
from grid_view_spec.export.registry import (
    GridViewExportJob,
    register_pdf_export,
    register_xlsx_export,
)
from grid_view_spec.types.actions import (
    GridViewActions,
    GridViewButtonAction,
    GridViewConfirmConfig,
    GridViewExportAction,
    GridViewLinkAction,
)
from grid_view_spec.types.content import (
    GridViewCard,
    GridViewCards,
    GridViewChart,
    GridViewCharts,
    GridViewContent,
    GridViewKpi,
    GridViewTab,
    GridViewTabs,
    KpiSpec,
)
from grid_view_spec.types.filters_v2 import (
    GridViewFilter,
    GridViewFilterOption,
    GridViewFilters,
)
from grid_view_spec.types.layout import GridViewArea, GridViewLayout, GridViewStyle
from grid_view_spec.types.media import GridViewGallery, GridViewImageSource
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
    get_products,
    get_recent_orders,
    revenue_by_month,
    sum_by,
)
from demo.showcases.ag_grid import build_ag_grid_spec, load_ag_grid_page
from demo.showcases.shared import CHART_THEME, DATE, STATUS_LABELS, USD, USD_WHOLE
from demo.showcases.tree import build_product_tree_nav, build_product_tree_spec
from demo.showcases.workflows import build_workflow_spec, load_workflow_page

Rows = Sequence[dict]
Built = tuple[GridViewSpec, Rows]

# Badge renderer config: value -> package badge class, value -> display label.
STATUS_BADGE = {
    "badges": {
        "pending": "badge-amber",
        "processing": "badge-blue",
        "shipped": "badge-purple",
        "delivered": "badge-green",
        "returned": "badge-red",
    },
    "badge_labels": STATUS_LABELS,
}
AVAILABILITY_BADGE = {
    "badges": {"in_stock": "badge-green", "low_stock": "badge-amber", "out_of_stock": "badge-red"},
    "badge_labels": {"in_stock": "In stock", "low_stock": "Low stock", "out_of_stock": "Out of stock"},
}
EXPORT_BUILDER = "catalog_orders"


def sample_orders() -> tuple[dict, ...]:
    """Twenty recent orders spread over the last days, so every status appears."""
    return get_recent_orders(60)[::3]


def _checked(spec: GridViewSpec) -> GridViewSpec:
    result = validate_spec(spec)
    assert result.ok, [item.message for item in result.diagnostics]
    return spec


def _order_columns() -> tuple[GridViewColumn, ...]:
    """The order columns reused by the toolbar, actions, and filter previews."""
    return (
        GridViewColumn(id="number", label="Order", field="number", width="130"),
        GridViewColumn(id="date", label="Date", field="date", type="date", date_time_formatter=DATE),
        GridViewColumn(id="customer", label="Customer", field="customer"),
        GridViewColumn(id="region", label="Region", field="region"),
        GridViewColumn(id="channel", label="Channel", field="channel"),
        GridViewColumn(id="qty", label="Qty", field="qty", type="number", align="right"),
        GridViewColumn(
            id="amount", label="Amount", field="amount", type="currency", align="right", currency_formatter=USD
        ),
        GridViewColumn(id="status", label="Status", field="status", renderer="badge", extra=STATUS_BADGE),
    )


# ── Tables ─────────────────────────────────────────────────────────────────


def build_simple_table(request: HttpRequest) -> Built:
    rows = get_products()[:12]
    spec = GridViewSpec(
        id="catalog_simple_table",
        blocks=(
            GridViewTable(
                id="products",
                backend="simple",
                striped=True,
                columns=(
                    GridViewColumn(id="sku", label="SKU", field="sku", width="130"),
                    GridViewColumn(id="name", label="Product", field="name"),
                    GridViewColumn(id="category", label="Category", field="category"),
                    GridViewColumn(
                        id="price", label="Price", field="price", type="currency", align="right", currency_formatter=USD
                    ),
                    GridViewColumn(id="stock", label="In stock", field="stock", type="number", align="right"),
                    GridViewColumn(
                        id="availability",
                        label="Availability",
                        field="availability",
                        renderer="badge",
                        extra=AVAILABILITY_BADGE,
                    ),
                ),
                empty_message="No products match.",
            ),
        ),
        layout=GridViewLayout(root=GridViewArea(id="root", blocks=("products",))),
    )
    return _checked(spec), rows


def build_ag_grid(request: HttpRequest) -> Built:
    # The same spec as the "Orders grid" showcase: rows come from its JSON datasource.
    return load_ag_grid_page(request)


def build_columns(request: HttpRequest) -> Built:
    rows = sample_orders()[::2]
    spec = GridViewSpec(
        id="catalog_columns",
        blocks=(
            GridViewToolbar(id="orders_toolbar", target="orders"),
            GridViewTable(
                id="orders",
                backend="simple",
                striped=True,
                columns=(
                    # text (the default type), fixed width
                    GridViewColumn(id="number", label="Order", field="number", width="130"),
                    # date: ISO string in the row, formatted for display
                    GridViewColumn(id="date", label="Date", field="date", type="date", date_time_formatter=DATE),
                    # long text that may wrap instead of being cut
                    GridViewColumn(id="product", label="Product", field="product", wrap=True),
                    # number and currency, right-aligned
                    GridViewColumn(id="qty", label="Qty", field="qty", type="number", align="right"),
                    GridViewColumn(
                        id="unit_price",
                        label="Unit price",
                        field="unit_price",
                        type="currency",
                        align="right",
                        currency_formatter=USD,
                    ),
                    GridViewColumn(
                        id="amount",
                        label="Amount",
                        field="amount",
                        type="currency",
                        align="right",
                        currency_formatter=USD,
                    ),
                    # badge renderer: value -> colour class and label
                    GridViewColumn(
                        id="status",
                        label="Status",
                        field="status",
                        renderer="badge",
                        align="center",
                        extra=STATUS_BADGE,
                    ),
                    # not sortable, and hidden until the user enables it in column settings
                    GridViewColumn(id="rep", label="Sales rep", field="rep", sortable=False),
                    GridViewColumn(id="sku", label="SKU", field="sku", hidden=True),
                ),
                settings=("modal",),
            ),
        ),
        layout=GridViewLayout(root=GridViewArea(id="root", blocks=("orders_toolbar", "orders"))),
    )
    return _checked(spec), rows


def build_currency_formatting(request: HttpRequest) -> Built:
    # Each row repeats one real order amount; "discount" is absent on purpose.
    rows = tuple(
        {"number": order["number"], "amount": order["amount"], "discount": None} for order in get_recent_orders(5)
    )

    def money(column_id: str, label: str, formatter: CurrencyFormatter, field: str = "amount") -> GridViewColumn:
        return GridViewColumn(
            id=column_id, label=label, field=field, type="currency", align="right", currency_formatter=formatter
        )

    spec = GridViewSpec(
        id="catalog_currency",
        blocks=(
            GridViewTable(
                id="amounts",
                backend="simple",
                striped=True,
                columns=(
                    GridViewColumn(id="number", label="Order", field="number", width="130"),
                    money("usd", "USD · en-US", CurrencyFormatter(currency="USD", locale="en-US")),
                    money("eur", "EUR · de-DE", CurrencyFormatter(currency="EUR", locale="de-DE")),
                    money("uah", "UAH · uk-UA", CurrencyFormatter(currency="UAH", locale="uk-UA")),
                    money("jpy", "JPY · ja-JP", CurrencyFormatter(currency="JPY", locale="ja-JP", precision=0)),
                    money("plain", "No symbol", CurrencyFormatter(locale="en-US", show_symbol=False)),
                    money(
                        "missing",
                        "Missing value",
                        CurrencyFormatter(currency="USD", locale="en-US", empty_value="Not supplied"),
                        field="discount",
                    ),
                ),
            ),
        ),
        layout=GridViewLayout(root=GridViewArea(id="root", blocks=("amounts",))),
    )
    return _checked(spec), rows


def build_column_filters(request: HttpRequest) -> Built:
    rows = sample_orders()

    def set_filter(column_id: str, label: str) -> GridViewFilter:
        # "set": a checklist of the distinct values found in the loaded rows.
        return GridViewFilter(id=f"{column_id}_filter", label=label, param=column_id, type="set", scope="client")

    spec = GridViewSpec(
        id="catalog_column_filters",
        blocks=(
            GridViewTable(
                id="orders",
                backend="simple",
                striped=True,
                search_mode="column",
                columns=(
                    GridViewColumn(id="number", label="Order", field="number", width="130"),
                    GridViewColumn(id="customer", label="Customer", field="customer"),
                    GridViewColumn(id="region", label="Region", field="region", filter=set_filter("region", "Region")),
                    GridViewColumn(
                        id="category", label="Category", field="category", filter=set_filter("category", "Category")
                    ),
                    GridViewColumn(id="qty", label="Qty", field="qty", type="number", align="right"),
                    GridViewColumn(
                        id="amount",
                        label="Amount",
                        field="amount",
                        type="currency",
                        align="right",
                        currency_formatter=USD,
                    ),
                    GridViewColumn(
                        id="status",
                        label="Status",
                        field="status",
                        renderer="badge",
                        extra=STATUS_BADGE,
                        filter=set_filter("status", "Status"),
                    ),
                ),
            ),
        ),
        layout=GridViewLayout(root=GridViewArea(id="root", blocks=("orders",))),
    )
    return _checked(spec), rows


def build_pagination(request: HttpRequest) -> Built:
    orders = get_orders()[::-1]  # newest first
    sizes = (10, 25, 50)
    try:
        page_size = int(request.GET.get("page_size", sizes[0]))
        page = int(request.GET.get("page", 1))
    except ValueError:
        page_size, page = sizes[0], 1
    if page_size not in sizes:
        page_size = sizes[0]
    last_page = max(1, -(-len(orders) // page_size))
    page = min(max(page, 1), last_page)
    # The host slices; the spec only reports where the slice sits in the total.
    rows = orders[(page - 1) * page_size : page * page_size]
    spec = GridViewSpec(
        id="catalog_pagination",
        blocks=(
            GridViewTable(
                id="orders",
                backend="simple",
                striped=True,
                columns=(
                    GridViewColumn(id="number", label="Order", field="number", width="130", sortable=False),
                    GridViewColumn(
                        id="date", label="Date", field="date", type="date", date_time_formatter=DATE, sortable=False
                    ),
                    GridViewColumn(id="customer", label="Customer", field="customer", sortable=False),
                    GridViewColumn(id="product", label="Product", field="product", sortable=False),
                    GridViewColumn(
                        id="amount",
                        label="Amount",
                        field="amount",
                        type="currency",
                        align="right",
                        currency_formatter=USD,
                        sortable=False,
                    ),
                ),
                pagination=GridViewTablePagination(
                    page=page,
                    page_size=page_size,
                    total=len(orders),
                    page_size_options=sizes,
                    mode="server",  # plain links: ?page=3&page_size=10
                ),
            ),
        ),
        layout=GridViewLayout(root=GridViewArea(id="root", blocks=("orders",))),
    )
    return _checked(spec), rows


def build_column_settings(request: HttpRequest) -> Built:
    rows = get_products()[:10]
    spec = GridViewSpec(
        id="catalog_column_settings",
        blocks=(
            GridViewToolbar(
                id="products_toolbar",
                target="products",
                search=GridViewSearch(bind="products", backend="client", saved=False),
            ),
            GridViewTable(
                id="products",
                backend="simple",
                striped=True,
                settings=("modal",),  # adds the gear button and the settings dialog
                columns=(
                    GridViewColumn(id="sku", label="SKU", field="sku", width="130", pinned="left"),
                    GridViewColumn(id="name", label="Product", field="name"),
                    GridViewColumn(id="category", label="Category", field="category"),
                    GridViewColumn(
                        id="price", label="Price", field="price", type="currency", align="right", currency_formatter=USD
                    ),
                    GridViewColumn(id="stock", label="In stock", field="stock", type="number", align="right"),
                    GridViewColumn(
                        id="reorder_level", label="Reorder at", field="reorder_level", type="number", align="right"
                    ),
                    GridViewColumn(id="rating", label="Rating", field="rating", type="number", align="right"),
                    GridViewColumn(
                        id="updated",
                        label="Updated",
                        field="updated",
                        type="date",
                        date_time_formatter=DATE,
                        hidden=True,
                    ),
                ),
            ),
        ),
        layout=GridViewLayout(root=GridViewArea(id="root", blocks=("products_toolbar", "products"))),
    )
    return _checked(spec), rows


# ── Content ────────────────────────────────────────────────────────────────


def build_info_blocks(request: HttpRequest) -> Built:
    products, orders = get_products(), get_orders()
    out_of_stock = sum(1 for product in products if product["availability"] == "out_of_stock")
    low_stock = sum(1 for product in products if product["availability"] == "low_stock")
    pending = sum(1 for order in orders if order["status"] == "pending")
    delivered = sum(1 for order in orders if order["status"] == "delivered")
    spec = GridViewSpec(
        id="catalog_info_blocks",
        blocks=(
            GridViewContent(
                id="note_info",
                role="callout",
                tone="info",
                title="Info",
                body=f"{pending} orders are waiting to be processed.",
            ),
            GridViewContent(
                id="note_success",
                role="callout",
                tone="success",
                title="Success",
                body=f"{delivered} of {len(orders)} orders have been delivered this year.",
                dismissible=True,
            ),
            GridViewContent(
                id="note_warning",
                role="callout",
                tone="warning",
                title="Warning",
                body=f"{low_stock} products are at or below their reorder level.",
            ),
            GridViewContent(
                id="note_danger",
                role="callout",
                tone="danger",
                title="Danger",
                body=f"{out_of_stock} products are out of stock and cannot be ordered.",
            ),
            GridViewContent(
                id="note_banner",
                role="banner",
                title="Banner",
                body="A banner spans the full width of its area and suits page-level announcements.",
            ),
            GridViewContent(id="note_text", role="text", body="Plain text content has no frame at all."),
        ),
        layout=GridViewLayout(
            root=GridViewArea(
                id="root",
                blocks=("note_info", "note_success", "note_warning", "note_danger", "note_banner", "note_text"),
            )
        ),
    )
    return _checked(spec), ()


def build_cards(request: HttpRequest) -> Built:
    by_category = sum_by(get_orders(), "category")
    by_region = sum_by(get_orders(), "region")
    best = by_category[0]["category"]
    spec = GridViewSpec(
        id="catalog_cards",
        blocks=(
            GridViewCards(
                id="category_cards",
                title="Revenue by category",
                presentation="grid",
                cards=tuple(
                    GridViewCard(
                        id=f"category_{index}",
                        title=row["category"],
                        value=USD_WHOLE.format(row["revenue"]),
                        subtitle=f"{row['orders']} orders · open in the orders grid",
                        tone="success" if row["category"] == best else "",
                        badge="Top" if row["category"] == best else "",
                        delta="+14%" if row["category"] == best else f"{row['orders']} ord",
                        delta_tone="success" if row["category"] == best else "muted",
                        tooltip=f"Click to filter orders for {row['category']}",
                        # a card with href renders as a link; the orders grid reads ?category=
                        href=f"/data-grid/?{urlencode({'category': row['category']})}",
                    )
                    for index, row in enumerate(by_category[:4])
                ),
            ),
            GridViewCards(
                id="region_cards",
                title="Regions",
                presentation="list",
                cards=tuple(
                    GridViewCard(
                        id=f"region_{index}",
                        title=row["region"],
                        value=USD_WHOLE.format(row["revenue"]),
                        subtitle=f"{row['orders']} orders",
                    )
                    for index, row in enumerate(by_region)
                ),
            ),
        ),
        layout=GridViewLayout(root=GridViewArea(id="root", blocks=("category_cards", "region_cards"))),
    )
    return _checked(spec), ()


def build_gallery(request: HttpRequest) -> Built:
    # The host resolves URLs (here: local static SVG files, one per product category).
    images = tuple(
        GridViewImageSource(
            id=slug,
            url=static(f"demo/img/gallery-{slug}.svg"),
            alt=category,
            width=1200,
            height=800,
        )
        for slug, category in zip(
            ("tents", "sleep-systems", "packs", "climbing", "lighting", "camp-kitchen"), CATEGORIES, strict=True
        )
    )
    spec = GridViewSpec(
        id="catalog_gallery",
        blocks=(
            GridViewGallery(
                id="category_photos",
                presentation="grid",
                columns=3,
                aspect="3 / 2",
                lightbox=True,
                images=images,
            ),
        ),
        layout=GridViewLayout(root=GridViewArea(id="root", blocks=("category_photos",))),
    )
    return _checked(spec), ()


def build_tree(request: HttpRequest) -> Built:
    return build_product_tree_spec(request, spec_id="catalog_tree", draggable=False), ()


# ── Toolbar & actions ──────────────────────────────────────────────────────


def build_toolbar(request: HttpRequest) -> Built:
    rows = sample_orders()
    spec = GridViewSpec(
        id="catalog_toolbar",
        blocks=(
            GridViewToolbar(
                id="orders_toolbar",
                target="orders",
                search=GridViewSearch(
                    bind="orders",
                    backend="client",  # filter the rendered rows in the browser
                    mode="smart",  # operators: status:shipped  -online  +amount:>900  "exact phrase"
                    saved=True,  # bookmark button + saved-search menu (browser-local)
                    placeholder="Search orders",
                ),
                counters=(GridViewCounter(id="order_count", label="orders", value=len(rows)),),
                actions="orders_exports",
            ),
            GridViewActions(
                id="orders_exports",
                items=(
                    GridViewExportAction(
                        id="pdf", format="pdf", label="PDF", target="orders", params={"builder": EXPORT_BUILDER}
                    ),
                    GridViewExportAction(
                        id="xlsx", format="xlsx", label="XLSX", target="orders", params={"builder": EXPORT_BUILDER}
                    ),
                ),
            ),
            GridViewTable(
                id="orders",
                backend="simple",
                striped=True,
                settings=("modal",),
                columns=_order_columns(),
            ),
        ),
        layout=GridViewLayout(root=GridViewArea(id="root", blocks=("orders_toolbar", "orders"))),
    )
    return _checked(spec), rows


def build_actions(request: HttpRequest) -> Built:
    rows = sample_orders()[::2]
    spec = GridViewSpec(
        id="catalog_actions",
        blocks=(
            GridViewActions(
                id="order_actions",
                items=(
                    # export: a download link to the host's export route
                    GridViewExportAction(
                        id="xlsx", format="xlsx", label="XLSX", target="orders", params={"builder": EXPORT_BUILDER}
                    ),
                    # link: plain navigation
                    GridViewLinkAction(id="open_grid", label="Open orders grid", href="/data-grid/", variant="ghost"),
                    # button: calls a handler the page registered with GridView.registerAction
                    GridViewButtonAction(
                        id="notify", label="Show a toast", action="catalog.notify", target="orders", variant="primary"
                    ),
                    # confirm: the handler runs only after the dialog is confirmed
                    GridViewButtonAction(
                        id="archive",
                        label="Archive delivered",
                        action="catalog.archive",
                        target="orders",
                        tone="danger",
                        confirm=GridViewConfirmConfig(
                            title="Archive delivered orders?",
                            message="This demo only shows a toast; nothing is changed.",
                            tone="danger",
                            confirm_text="Archive",
                        ),
                    ),
                    # disabled: the reason is shown as a tooltip
                    GridViewButtonAction(
                        id="refund",
                        label="Refund",
                        action="catalog.notify",
                        disabled=True,
                        reason="Select an order first",
                    ),
                ),
            ),
            GridViewTable(id="orders", backend="simple", striped=True, columns=_order_columns()),
        ),
        layout=GridViewLayout(root=GridViewArea(id="root", blocks=("order_actions", "orders"))),
    )
    return _checked(spec), rows


# ── Filtering ──────────────────────────────────────────────────────────────


def build_filters(request: HttpRequest) -> Built:
    rows = sample_orders()

    def options(values: Sequence[str], labels: dict[str, str] | None = None) -> tuple[GridViewFilterOption, ...]:
        return tuple(GridViewFilterOption(value=value, label=(labels or {}).get(value, value)) for value in values)

    spec = GridViewSpec(
        id="catalog_filters",
        blocks=(
            GridViewToolbar(
                id="orders_toolbar",
                target="orders",
                filters="orders_filters",  # the toolbar hosts the filter controls
                clear_all=True,
                search=GridViewSearch(bind="orders", backend="client", saved=False),
            ),
            GridViewFilters(
                id="orders_filters",
                target="orders",
                navigate_on_change=False,  # no page reload
                schema=(
                    # scope="client": the runtime filters the rendered rows itself
                    GridViewFilter(
                        id="region",
                        label="Region",
                        param="region",
                        type="multiselect",
                        scope="client",
                        options=options(REGIONS),
                    ),
                    GridViewFilter(
                        id="channel",
                        label="Channel",
                        param="channel",
                        type="select",
                        scope="client",
                        options=options(CHANNELS),
                    ),
                    GridViewFilter(
                        id="status",
                        label="Status",
                        param="status",
                        type="multiselect",
                        scope="client",
                        options=options(ORDER_STATUSES, STATUS_LABELS),
                    ),
                ),
            ),
            GridViewTable(id="orders", backend="simple", striped=True, columns=_order_columns()),
        ),
        layout=GridViewLayout(root=GridViewArea(id="root", blocks=("orders_toolbar", "orders"))),
    )
    return _checked(spec), rows


# ── Analytics ──────────────────────────────────────────────────────────────


def build_kpi_cards(request: HttpRequest) -> Built:
    rows = sample_orders()
    year = get_orders()
    spec = GridViewSpec(
        id="catalog_kpi",
        blocks=(
            # Explicit values: the host computed and formatted them (e.g. in SQL).
            GridViewKpi(
                id="year_totals",
                title="Server-computed values",
                presentation="cards",
                items=(
                    KpiSpec(label="Revenue, full year", value=USD_WHOLE.format(sum(row["amount"] for row in year))),
                    KpiSpec(label="Orders, full year", value=f"{len(year):,}"),
                    KpiSpec(
                        label="Returned",
                        value=sum(1 for row in year if row["status"] == "returned"),
                        format="number",
                        tone="danger",
                    ),
                ),
            ),
            # Aggregates: computed from the rows passed to the renderer (the table below).
            GridViewKpi(
                id="slice_totals",
                title="Aggregated from the 20 rows below",
                presentation="strip",
                items=(
                    KpiSpec(label="Orders", column_key="id", aggregate="count", format="number"),
                    KpiSpec(label="Units", column_key="qty", aggregate="sum", format="number"),
                    KpiSpec(label="Largest quantity", column_key="qty", aggregate="max", format="number"),
                    KpiSpec(label="Smallest quantity", column_key="qty", aggregate="min", format="number"),
                ),
            ),
            GridViewTable(id="orders", backend="simple", striped=True, columns=_order_columns()),
        ),
        layout=GridViewLayout(root=GridViewArea(id="root", blocks=("year_totals", "slice_totals", "orders"))),
    )
    return _checked(spec), rows


def build_charts(request: HttpRequest) -> Built:
    orders = get_orders()
    # The host aggregates; every chart gets exactly the points it draws.
    by_month = tuple(revenue_by_month(orders))  # {"month", "revenue", "orders", "units"}
    by_category = tuple(sum_by(orders, "category"))  # {"category", "revenue", "orders"}
    by_region = tuple(sum_by(orders, "region"))
    by_status = tuple(
        {"status": STATUS_LABELS[row["status"]], "orders": row["orders"]} for row in sum_by(orders, "status")
    )
    money_axis = {"y_axis_format": "symbol", "y_axis_symbol": " $"}
    revenue_series = ({"key": "revenue", "label": "Revenue"},)
    spec = GridViewSpec(
        id="catalog_charts",
        blocks=(
            GridViewCharts(
                id="sales_charts",
                presentation="grid",
                charts=(
                    GridViewChart(
                        id="revenue_by_month",
                        type="line",
                        title="Revenue by month",
                        x="month",
                        y=("revenue",),
                        data=by_month,
                        options={"height": 280, "series": revenue_series, **money_axis, **CHART_THEME},
                    ),
                    GridViewChart(
                        id="revenue_by_category",
                        type="bar",
                        title="Revenue by category",
                        x="category",
                        y=("revenue",),
                        data=by_category,
                        options={"height": 280, "series": revenue_series, **money_axis, **CHART_THEME},
                    ),
                    GridViewChart(
                        id="orders_by_status",
                        type="donut",
                        title="Orders by status",
                        data=by_status,
                        # pie and donut read their keys from options, not from x / y
                        options={"height": 280, "label_key": "status", "value_key": "orders", **CHART_THEME},
                    ),
                    GridViewChart(
                        id="orders_by_region",
                        type="bar",
                        title="Orders by region",
                        x="region",
                        y=("orders",),
                        data=by_region,
                        options={
                            "height": 280,
                            "orientation": "horizontal",
                            "series": ({"key": "orders", "label": "Orders"},),
                            **CHART_THEME,
                        },
                    ),
                ),
            ),
        ),
        layout=GridViewLayout(root=GridViewArea(id="root", blocks=("sales_charts",))),
    )
    return _checked(spec), ()


# ── Layout ─────────────────────────────────────────────────────────────────


def build_layout(request: HttpRequest) -> Built:
    orders = get_orders()
    rows = sample_orders()[::2]
    by_region = tuple(sum_by(orders, "region"))
    spec = GridViewSpec(
        id="catalog_layout",
        blocks=(
            GridViewKpi(
                id="totals",
                presentation="strip",
                items=(
                    KpiSpec(label="Revenue", value=USD_WHOLE.format(sum(row["amount"] for row in orders))),
                    KpiSpec(label="Orders", value=f"{len(orders):,}"),
                    KpiSpec(label="Regions", value=len(by_region), format="number"),
                ),
            ),
            GridViewTabs(
                id="views",
                tabs=(
                    GridViewTab(id="overview", label="Split", area="overview_area", active=True),
                    GridViewTab(id="chart", label="Chart", area="chart_area"),
                ),
            ),
            GridViewTable(
                id="orders",
                title="Latest orders",
                backend="simple",
                striped=True,
                columns=(
                    GridViewColumn(id="number", label="Order", field="number"),
                    GridViewColumn(id="customer", label="Customer", field="customer"),
                    GridViewColumn(
                        id="amount",
                        label="Amount",
                        field="amount",
                        type="currency",
                        align="right",
                        currency_formatter=USD,
                    ),
                ),
            ),
            GridViewCards(
                id="regions",
                title="Regions",
                presentation="list",
                cards=tuple(
                    GridViewCard(id=f"region_{index}", title=row["region"], value=USD_WHOLE.format(row["revenue"]))
                    for index, row in enumerate(by_region)
                ),
            ),
            GridViewCharts(
                id="region_chart",
                charts=(
                    GridViewChart(
                        id="amount_by_region",
                        type="bar",
                        title="Listed orders by region",
                        # No data: a chart next to a simple table is computed from that table's rows.
                        options={
                            "height": 280,
                            "group_by": "region",
                            "value_key": "amount",
                            "aggregate": "sum",
                            **CHART_THEME,
                        },
                    ),
                ),
            ),
        ),
        # Blocks are declared once above; the area tree only places them.
        layout=GridViewLayout(
            root=GridViewArea(
                id="root",
                type="stack",
                blocks=("totals", "views"),
                areas=(
                    GridViewArea(
                        id="overview_area",
                        type="split",
                        areas=(
                            GridViewArea(id="main", blocks=("orders",), style=GridViewStyle(width="full")),
                            GridViewArea(
                                id="side", blocks=("regions",), style=GridViewStyle(width="content", surface="panel")
                            ),
                        ),
                    ),
                    GridViewArea(id="chart_area", blocks=("region_chart",)),
                ),
            )
        ),
    )
    return _checked(spec), rows


# ── Editing ────────────────────────────────────────────────────────────────


def build_inline_edit(request: HttpRequest) -> Built:
    # The same spec as the "Inline editing" showcase, including its commit endpoint.
    return load_workflow_page(request)


# ── Registry ───────────────────────────────────────────────────────────────


@dataclass(frozen=True, slots=True)
class Element:
    slug: str
    group: Promise | str
    label: Promise | str
    description: Promise | str
    build: Callable[[HttpRequest], Built]
    host_owns: Promise | str
    spec_owns: Promise | str
    try_it: tuple[Promise | str, ...] = ()
    # Functions whose source is shown in the "Python spec" tab; defaults to ``build``.
    source: tuple[Callable[..., object], ...] = ()
    # (url name, link label) of the full-page showcase for this block, if one exists.
    showcase: tuple[str, Promise | str] | None = None
    reference_title: Promise | str = ""
    reference: tuple[tuple[str, Promise | str], ...] = ()
    # Variant chips shown above the preview: (slug, label).
    variants: tuple[tuple[str, Promise | str], ...] = ()
    nav_slug: str = ""  # catalog entry a variant page belongs to

    def python_source(self) -> str:
        sources = self.source or (self.build,)
        return "\n\n".join(inspect.getsource(item).rstrip() for item in sources)


_TABLES, _CONTENT, _TOOLBAR, _FILTERING, _ANALYTICS, _LAYOUT, _EDITING = (
    _("Tables"),
    _("Content"),
    _("Toolbar & actions"),
    _("Filtering"),
    _("Analytics"),
    _("Layout"),
    _("Editing"),
)

_TOOLBAR_COMMON = {
    "group": _TOOLBAR,
    "label": _("Toolbar & smart search"),
    "host_owns": _(
        "The rows; the export route (the PDF and XLSX links call a builder the host registered, which "
        "receives the current search text); and the preferences route that stores saved searches."
    ),
    "spec_owns": _(
        "Which controls exist and which table they act on. The runtime runs the search in the browser, "
        "posts saved searches to the preferences route, and opens the column settings dialog."
    ),
    "try_it": (
        _("Type status:shipped, then add -online, then +amount:>900: each term narrows the rows as you type."),
        _(
            "Type a search, click the bookmark next to the search box, then Save: the search is listed there and one click applies it again."
        ),
        _("PDF and XLSX download the same 20 orders, filtered by the search text."),
        _("The gear opens column settings: hide, reorder, or pin columns."),
    ),
    "reference_title": _("Smart search syntax"),
    "reference": (
        ("granite", _("Rows containing the text in any searchable column.")),
        ("europe+retail", _("AND: both terms must match.")),
        ("europe,retail", _("OR: either term may match.")),
        ("-online", _("Exclude rows containing the term.")),
        ('"Tatra Wspinaczka"', _("An exact phrase.")),
        ("status:shipped", _("Limit the term to the column whose label matches.")),
        ("amount:>500", _("Numeric comparison in one column; <, >=, <= work the same way.")),
        ("amount:100..300", _("Inclusive numeric range in one column.")),
    ),
}

ELEMENTS: tuple[Element, ...] = (
    Element(
        slug="tables",
        group=_TABLES,
        label=_("Simple table"),
        description=_(
            "A server-rendered HTML table: typed cells, badges, and click-to-sort headers, with no grid library."
        ),
        build=build_simple_table,
        host_owns=_("The rows: which products, in which order, and what the current user may see."),
        spec_owns=_("Columns, cell types and formatting, the empty message, and sorting in the browser."),
        try_it=(
            _("Click a column header to sort; click again to reverse."),
            _("Price is a number in the row; the column's formatter renders the dollar amount."),
        ),
        showcase=("demo_simple_table", _("Product table showcase")),
    ),
    Element(
        slug="ag-grid",
        group=_TABLES,
        label=_("AG Grid"),
        description=_("The same table contract rendered by AG Grid, loading rows from a JSON endpoint as you scroll."),
        build=build_ag_grid,
        source=(build_ag_grid_spec,),
        host_owns=_("The JSON rows endpoint: it filters, sorts, and pages every request on the server."),
        spec_owns=_("Grid configuration, the datasource wiring, column settings, and loading the AG Grid assets."),
        try_it=(
            _("Scroll the grid: rows load in blocks from the server."),
            _("Sort a column or use the search box; the request goes back to the host endpoint."),
        ),
        showcase=("demo_ag_grid", _("Orders grid showcase")),
    ),
    Element(
        slug="columns",
        group=_TABLES,
        label=_("Columns & formats"),
        description=_("One column per row field: type, formatter, alignment, width, wrapping, badges, and visibility."),
        build=build_columns,
        host_owns=_("The row dictionaries. Values stay raw (numbers, ISO dates, status codes)."),
        spec_owns=_("How each field is presented, and whether it can be sorted, searched, exported, or hidden."),
        try_it=(
            _("Dates are ISO strings in the rows; the Date column formats them."),
            _("Sales rep cannot be sorted; every other header can."),
            _("Open the gear and enable the hidden SKU column."),
        ),
        reference_title=_("Column types"),
        reference=(
            ('type="text"', _("The default. Rendered as is.")),
            ('type="number"', _("Numeric sort; usually right-aligned.")),
            ('type="currency"', _("Formatted by currency_formatter (currency, locale, precision).")),
            ('type="date" / "datetime"', _("Formatted by date_time_formatter.")),
            ('renderer="badge"', _("A status chip; extra maps values to colours and labels.")),
        ),
    ),
    Element(
        slug="currency-formatting",
        group=_TABLES,
        label=_("Currency formatting"),
        description=_(
            "One amount per row shown under different currency and locale rules. Formatting only: no exchange rates are applied."
        ),
        build=build_currency_formatting,
        host_owns=_("The numeric amount, and any currency conversion before it reaches the row."),
        spec_owns=_("Symbol, grouping, decimal separator, precision, and the text shown for a missing value."),
        try_it=(
            _("Compare the separators: 1,234.50 in en-US, 1.234,50 in de-DE."),
            _("The JPY column uses precision 0; the last column has no value and shows its empty text."),
        ),
        showcase=("demo_formatters", _("Dates & currencies showcase")),
    ),
    Element(
        slug="column-filters",
        group=_TABLES,
        label=_("Column filters"),
        description=_(
            "Filters that live in the column headers: a checklist of values for some columns, a text expression for the rest."
        ),
        build=build_column_filters,
        host_owns=_(
            "The rows. With a client scope nothing else is needed; a server scope sends the filter model to the host."
        ),
        spec_owns=_(
            "Which columns get a filter and of which kind; the runtime builds the value list and filters the rows."
        ),
        try_it=(
            _("Open the filter icon in the Region header and untick a region: its rows disappear."),
            _("In the Amount header filter type >500."),
            _("Combine a Region and a Status filter: conditions across columns are joined with AND."),
        ),
    ),
    Element(
        slug="pagination",
        group=_TABLES,
        label=_("Pagination"),
        description=_(
            "Server-side paging over all 2,400 orders: the host returns one page, the footer links to the rest."
        ),
        build=build_pagination,
        host_owns=_("Reading page and page_size from the request, validating them, and slicing the rows."),
        spec_owns=_("The footer: row range, page links, and page-size options built from the pagination numbers."),
        try_it=(
            _("Go to the next page or jump to the last one; the URL carries ?page=."),
            _("Switch the page size to 25 or 50."),
        ),
        showcase=("demo_simple_table", _("Product table showcase")),
    ),
    Element(
        slug="column-settings",
        group=_TABLES,
        label=_("Column settings"),
        description=_("A per-user dialog to hide, reorder, and pin columns. Choices are kept in this browser."),
        build=build_column_settings,
        host_owns=_("Nothing by default. A host can persist the preferences through the package's preferences route."),
        spec_owns=_(
            "The initial column order, pinning, and hidden columns, plus the dialog and its localStorage state."
        ),
        try_it=(
            _("Open the gear button at the right of the toolbar to open Column settings."),
            _("Enable the hidden Updated column, or drag a column to a new position."),
            _("Reload the page: your layout is restored. Reset it from the same dialog."),
        ),
    ),
    Element(
        slug="info-blocks",
        group=_CONTENT,
        label=_("Callouts & banners"),
        description=_(
            "Short messages in four tones, a full-width banner, and plain text. The numbers come from the sample data."
        ),
        build=build_info_blocks,
        host_owns=_("The message text, here computed from product stock and order statuses."),
        spec_owns=_("Role, tone, and whether the reader can dismiss the message."),
        try_it=(_("Dismiss the Success callout with its close button."),),
    ),
    Element(
        slug="cards",
        group=_CONTENT,
        label=_("Cards"),
        description=_(
            "Summary cards with a title, a value, and a subtitle, as a grid or a list. A card with a link is clickable."
        ),
        build=build_cards,
        host_owns=_("The totals and their formatting; the link target of each card."),
        spec_owns=_("Presentation (grid, list, tiles, panel), tone, and the responsive card layout."),
        try_it=(_("Click a category card: it opens the orders grid with that category selected in its filter."),),
    ),
    Element(
        slug="gallery",
        group=_CONTENT,
        label=_("Gallery & lightbox"),
        description=_(
            "A thumbnail grid that opens a full-size viewer. The images are local files, one per product category."
        ),
        build=build_gallery,
        host_owns=_("Image URLs and alt text. The package never fetches or resizes images."),
        spec_owns=_("Grid columns and aspect ratio, and the lightbox with keyboard navigation."),
        try_it=(
            _("Click a thumbnail to open the lightbox."),
            _("Use the arrow keys to move between images and Escape to close."),
        ),
    ),
    Element(
        slug="tree",
        group=_CONTENT,
        label=_("Tree navigation"),
        description=_("The product catalogue as a searchable category tree with a detail card."),
        build=build_tree,
        source=(build_product_tree_spec, build_product_tree_nav),
        host_owns=_("Turning products into tree nodes, and what happens when a node is selected or moved."),
        spec_owns=_("Rendering the tree, expand and collapse, search, and the active node."),
        try_it=(
            _("Click a category or a product: its card opens next to the tree."),
            _("Type part of a product name in the search box."),
        ),
        showcase=("demo_product_tree", _("Tree navigation showcase with drag and drop")),
    ),
    Element(
        slug="toolbar",
        build=build_toolbar,
        description=_(
            "One bar above a table: smart search, saved searches, a row counter, exports, and column settings."
        ),
        **_TOOLBAR_COMMON,
    ),
    Element(
        slug="actions",
        group=_TOOLBAR,
        label=_("Actions"),
        description=_(
            "Buttons, links, exports, and menus declared as data. Button actions call handlers the page registers."
        ),
        build=build_actions,
        host_owns=_("The JavaScript handler behind each button action, the link targets, and the export route."),
        spec_owns=_("Labels, variants, tones, disabled state with a reason, confirmation dialogs, and menus."),
        try_it=(
            _("Show a toast runs a registered handler that calls GridView.notify."),
            _("Archive delivered asks for confirmation first; the handler runs only if you confirm."),
            _("XLSX downloads the order list; Refund is disabled and explains why on hover."),
        ),
        reference_title=_("Action types"),
        reference=(
            ("GridViewExportAction", _("Download link to the host's PDF, XLSX, or CSV export.")),
            ("GridViewLinkAction", _("Plain navigation to href.")),
            ("GridViewButtonAction", _("Calls the handler registered under its action name.")),
            ("GridViewSelectAction", _("A value picker with a submit button, for batch operations.")),
            ("GridViewOverlayAction", _("Opens a GridViewOverlay block (modal, drawer, or popover).")),
        ),
    ),
    Element(
        slug="filters",
        group=_FILTERING,
        label=_("Filters"),
        description=_("Select and multiselect filters in the toolbar, applied in the browser to the 20 loaded orders."),
        build=build_filters,
        host_owns=_(
            "The option lists. For server-scoped filters, also parsing the parameters and returning the filtered rows."
        ),
        spec_owns=_("The filter controls, their state, and client-side filtering of the target table."),
        try_it=(
            _("Pick two regions in the Region filter: the table narrows immediately."),
            _("Add a Status filter, then use the clear button to reset everything."),
        ),
        showcase=("demo_filters", _("Faceted filters showcase with server-side counts")),
    ),
    Element(
        slug="kpi-cards",
        group=_ANALYTICS,
        label=_("KPI cards"),
        description=_("Headline numbers, either computed by the host or aggregated from the rows on the page."),
        build=build_kpi_cards,
        host_owns=_("Explicit values and their formatting, for totals that cover more than the loaded rows."),
        spec_owns=_(
            "Labels, tones, presentation (cards, strip, compact), and count, sum, average, min, and max over the rows."
        ),
        try_it=(
            _("The first row covers the whole year and is computed on the server."),
            _("The second row is aggregated from the 20 orders in the table underneath."),
        ),
        showcase=("demo_example_dashboard", _("Sales dashboard showcase")),
    ),
    Element(
        slug="charts",
        group=_ANALYTICS,
        label=_("Charts"),
        description=_("Line, bar, donut, and horizontal bar charts drawn from totals of all 2,400 orders."),
        build=build_charts,
        host_owns=_("Aggregating the data: each chart receives the exact points it draws."),
        spec_owns=_("Chart type, axes, title, height, axis formatting, and a palette that follows the page theme."),
        try_it=(
            _("Hover a point, bar, or slice to see its value."),
            _("Switch the theme with the button in the top bar: the charts redraw in the new palette."),
        ),
        showcase=("demo_example_dashboard", _("Sales dashboard showcase")),
    ),
    Element(
        slug="layout",
        group=_LAYOUT,
        label=_("Layout areas"),
        description=_(
            "Blocks are declared once and placed by a tree of areas: here a stack, two tabs, and a split with a side panel."
        ),
        build=build_layout,
        host_owns=_("The data behind each block. No page-specific CSS or template is written for this arrangement."),
        spec_owns=_(
            "The area tree, tab switching, surfaces, and collapsing the split into one column on narrow screens."
        ),
        try_it=(
            _("Switch to the Chart tab: its area is shown and the chart sums the ten listed orders by region."),
            _("Narrow the window: the side panel moves below the table."),
        ),
        showcase=("demo_composition", _("Tabs & split layouts showcase")),
        reference_title=_("Area types"),
        reference=(
            ('type="stack"', _("Blocks and child areas one below another. The default.")),
            ('type="split"', _("Child areas side by side; one column on narrow screens.")),
            ('type="grid"', _("Child areas in a responsive grid.")),
            ('type="sidebar"', _("A narrow column beside the main area, used with split.")),
            ('type="table-card"', _("A framed surface that fuses a toolbar with its table.")),
            ('type="tabs" / "modal"', _("Containers used by tab and overlay blocks.")),
        ),
    ),
    Element(
        slug="inline-edit",
        group=_EDITING,
        label=_("Inline editing"),
        description=_(
            "Click Edit to turn the Status column into selects; each change is posted to a host endpoint that accepts or rejects it."
        ),
        build=build_inline_edit,
        source=(build_workflow_spec,),
        host_owns=_("The commit endpoint: validation, permissions, and saving the change."),
        spec_owns=_("Which columns are editable, the editor and its options, and the commit request."),
        try_it=(
            _(
                "Click Edit above the table, change a Pending order to Processing, then click Done: the new status is saved."
            ),
            _("Change a Pending order straight to Delivered: the host rejects it and the cell goes back."),
        ),
        showcase=("demo_workflows", _("Inline editing showcase")),
    ),
)

# Older links to individual toolbar features land on the toolbar page.
ELEMENT_ALIASES: dict[str, str] = {
    "smart-search": "toolbar",
    "saved-searches": "toolbar",
    "exports": "toolbar",
    "toolbar-icons": "toolbar",
    "toolbar-inline": "toolbar",
    "toolbar-panel": "toolbar",
}

_BY_SLUG: dict[str, Element] = {element.slug: element for element in ELEMENTS}


def get_element(slug: str) -> Element | None:
    """Return the catalog entry for ``slug``."""
    return _BY_SLUG.get(slug)


# ── Export builder for the toolbar and actions previews ────────────────────


def _catalog_orders_job(host: object, ctx: object) -> GridViewExportJob:
    # The export pipeline replays the request's search (q) and column filters on these rows.
    spec, rows = build_toolbar(ctx.request)  # ctx: DjangoExportContext
    return GridViewExportJob(spec=spec, rows=tuple(rows), table_id="orders")


# Registered on import (demo.views imports this module at start-up).
register_pdf_export(EXPORT_BUILDER, _catalog_orders_job)
register_xlsx_export(EXPORT_BUILDER, _catalog_orders_job)
