"""Django views: each visible page calls a validated, host-owned loader."""

from __future__ import annotations

import json

from django.http import Http404, HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.utils.translation import gettext_lazy as _
from django.views.decorators.http import require_POST
from grid_view_spec import GridViewSpec, spec_to_wire

from demo.data import get_grid_sales, get_sales
from demo.showcases.ag_grid import load_ag_grid_page
from demo.showcases.product_catalog import build_product_catalog_spec
from demo.showcases.catalog import (
    build_composition_spec,
    build_install_spec,
)
from demo.showcases.collections import build_collections_grid_spec
from demo.showcases.collections_data import get_demo_collection_products
from demo.showcases.element_specs import get_element_entry
from demo.showcases.example_dashboard import load_example_dashboard
from demo.showcases.filter_lab import load_filter_lab_page
from demo.showcases.formatters import build_formatter_showcase
from demo.showcases.schema_renderer import load_schema_renderer_page
from demo.showcases.simple_table import load_simple_table_page
from demo.showcases.tree import (
    build_product_tree_spec,
    get_product_tree_detail,
    move_product_tree_item,
    save_product_tree_state,
)
from demo.showcases.workflows import load_workflow_page

_DEFAULTS_TO_STRIP = {
    "sortable": True,
    "searchable": True,
    "exportable": True,
    "wrap": False,
    "editable": False,
    "hidden": False,
    "align": "left",
    "reload": False,
    "saved": False,
    "compact": False,
    "exclusive": False,
    "disabled": False,
    "select_all": False,
    "select_all_value": "__all__",
    "all_exclusive": False,
    "navigate_on_change": False,
    "facets": False,
    "per_page": 0,
    "search_mode": "global",
    "hide_sole_section_header": True,
    "param": "q",
}


def _clean_wire_dict(obj: object, parent_key: str | None = None) -> object:
    if isinstance(obj, dict):
        cleaned: dict[str, object] = {}
        for k, v in obj.items():
            if k == "rows":
                continue  # rows are host domain data, not structural spec
            if k == "config" and isinstance(v, dict):
                lazy = v.get("lazy", {})
                if not lazy.get("enabled") and v.get("htmx") is True:
                    continue
            if k == "presets" and isinstance(v, dict) and v == {
                "select_all": True,
                "empty": False,
                "non_empty": False,
                "auto_empty": True,
            }:
                continue
            if k in _DEFAULTS_TO_STRIP and v == _DEFAULTS_TO_STRIP[k]:
                continue
            if k == "type" and parent_key == "columns" and v == "text":
                continue
            if k == "tone" and v in ("default", ""):
                continue
            if k == "presentation" and v == "default":
                continue
            if k == "scope" and v == "client":
                continue
            if k == "data" and isinstance(v, (list, tuple)) and len(v) > 0:
                continue
            res = _clean_wire_dict(v, k)
            if res is None or res == "" or res == [] or res == {}:
                continue
            if k == "style" and isinstance(res, dict) and not res:
                continue
            cleaned[k] = res
        return cleaned
    elif isinstance(obj, list):
        cleaned_list = [_clean_wire_dict(item, parent_key) for item in obj]
        return [
            item
            for item in cleaned_list
            if item is not None and item != "" and item != {}
        ]
    return obj


def _spec_wire(spec: GridViewSpec) -> str:
    cleaned = _clean_wire_dict(spec_to_wire(spec))
    return json.dumps(cleaned, indent=2, sort_keys=True)


DOCS_URL_MAP: dict[str, str] = {
    "tables": "https://alpiua.github.io/grid-view-spec/tables/simple-table/",
    "ag-grid": "https://alpiua.github.io/grid-view-spec/tables/ag-grid/",
    "columns": "https://alpiua.github.io/grid-view-spec/tables/columns/",
    "column-filters": "https://alpiua.github.io/grid-view-spec/filtering/semantics/",
    "pagination": "https://alpiua.github.io/grid-view-spec/tables/simple-table/#pagination",
    "column-settings": "https://alpiua.github.io/grid-view-spec/tables/settings/",
    "info-blocks": "https://alpiua.github.io/grid-view-spec/blocks/content-callout/",
    "cards": "https://alpiua.github.io/grid-view-spec/visualization/cards-gallery/",
    "gallery": "https://alpiua.github.io/grid-view-spec/visualization/cards-gallery/",
    "toolbar": "https://alpiua.github.io/grid-view-spec/blocks/toolbar-filters-actions/",
    "actions": "https://alpiua.github.io/grid-view-spec/blocks/toolbar-filters-actions/#actions-and-export",
    "filters": "https://alpiua.github.io/grid-view-spec/filtering/facets/",
    "kpi-cards": "https://alpiua.github.io/grid-view-spec/visualization/kpi-charts/",
    "charts": "https://alpiua.github.io/grid-view-spec/visualization/kpi-charts/#echarts-integration",
    "layout": "https://alpiua.github.io/grid-view-spec/spec/layout/",
    "inline-edit": "https://alpiua.github.io/grid-view-spec/tables/editing/",
}


def _element_page(request: HttpRequest, slug: str) -> dict[str, object] | None:
    entry = get_element_entry(request, slug)
    if not entry:
        return None
    slugs = (
        ("tables", _("Tables"), _("Simple table"), "Tables"),
        ("ag-grid", _("Tables"), _("AG Grid"), "Tables"),
        ("columns", _("Tables"), _("Columns & Formats"), "Tables"),
        ("currency-formatting", _("Tables"), _("Currency formatting"), "Tables"),
        ("column-filters", _("Tables"), _("Column search"), "Tables"),
        ("pagination", _("Tables"), _("Pagination"), "Tables"),
        ("column-settings", _("Tables"), _("Column settings"), "Tables"),
        ("info-blocks", _("Content & Info"), _("Info blocks & Callouts"), "Content"),
        ("cards", _("Content & Info"), _("Cards & Status"), "Content"),
        ("gallery", _("Content & Info"), _("Gallery & Lightbox"), "Content"),
        ("tree", _("Content & Info"), _("Product tree template"), "Content"),
        ("toolbar", _("Toolbar & Actions"), _("Toolbar & Smart Search"), "Toolbar"),
        ("actions", _("Toolbar & Actions"), _("Action bars & Modals"), "Toolbar"),
        ("filters", _("Filtering"), _("Filters & Facets"), "Filtering"),
        ("kpi-cards", _("Analytics"), _("KPI & Metrics"), "Analytics"),
        ("charts", _("Analytics"), _("ECharts Visualization"), "Analytics"),
        ("layout", _("Layout & Composition"), _("Layout engine & Area tree"), "Layout"),
        ("inline-edit", _("Workflows"), _("Inline editing"), "Workflows"),
    )
    group_order = {"Tables": 0, "Content": 1, "Toolbar": 2, "Filtering": 3, "Analytics": 4, "Layout": 5, "Workflows": 6}
    navigation = tuple(sorted(
        [{"slug": s[0], "group": s[1], "label": s[2], "raw_group": s[3]} for s in slugs],
        key=lambda item: (group_order[item["raw_group"]], str(item["label"])),
    ))
    active_slug = "toolbar" if slug in ("toolbar", "toolbar-inline", "toolbar-panel", "smart-search", "saved-searches", "exports", "toolbar-icons") else slug
    return {
        "navigation": navigation,
        "active_slug": active_slug,
        "group": entry["group"],
        "title": entry["title"],
        "description": entry["description"],
        "how_it_works": entry["how_it_works"],
        "python_contract": entry["python_contract"],
        "spec": entry["spec"],
        "rows": entry["rows"],
        "spec_wire": _spec_wire(entry["spec"]),
        "docs_url": DOCS_URL_MAP.get(active_slug, "https://alpiua.github.io/grid-view-spec/"),
        "controls_reference": entry.get("controls_reference"),
        "callout_reference": entry.get("callout_reference"),
        "cards_reference": entry.get("cards_reference"),
        "actions_reference": entry.get("actions_reference"),
        "layout_guide": entry.get("layout_guide"),
    }


def index(request: HttpRequest) -> HttpResponse:
    return render(request, "demo/index.html")


def elements(request: HttpRequest, slug: str) -> HttpResponse:
    context = _element_page(request, slug)
    if context is None:
        return redirect("demo_index")
    return render(request, "demo/components.html", context)


def example_dashboard(request: HttpRequest) -> HttpResponse:
    page = load_example_dashboard(request)
    return render(
        request,
        "demo/info.html",
        {
            "orders_spec": page.orders_spec,
            "orders_rows": page.orders_rows,
            "analytics_spec": page.analytics_spec,
            "analytics_rows": page.analytics_rows,
            "dashboard_contracts": (
                (_("Orders section"), _spec_wire(page.orders_spec)),
                (_("Analytics section"), _spec_wire(page.analytics_spec)),
            ),
            "badge": _("📊 Full Enterprise Showcase"),
            "page_title": _("SaaS Financial Dashboard"),
            "page_subtitle": _(
                "Multi-surface executive workspace combining local order tracking, filterable financial analytics, interactive ECharts visual trends, and PDF/XLSX export."
            ),
            "highlights": [
                {
                    "icon": "📈",
                    "title": _("ECharts Visual Trends"),
                    "desc": _("Dynamic revenue MRR/ARR trends and active subscriber cohort visualizations that update with the dataset."),
                },
                {
                    "icon": "🔀",
                    "title": _("Dual Operations Surfaces"),
                    "desc": _("A local order overview side-by-side with an independently filterable financial analytics worklist."),
                },
                {
                    "icon": "📄",
                    "title": _("PDF & Excel Exports"),
                    "desc": _("Instant document generation reflecting active column filters, formatting, and visible order status."),
                },
                {
                    "icon": "⚙️",
                    "title": _("Per-Table Settings"),
                    "desc": _("Independent column reordering, pinning, and visibility modals for each table on the dashboard."),
                },
            ],
            "host_boundary": _(
                "Fetches DB querysets, computes financial metrics (MRR/ARR/churn), handles tenancy, and executes WeasyPrint/XlsxWriter export endpoints."
            ),
            "spec_boundary": _(
                "Declares the multi-area dashboard layout, links toolbar targets, binds ECharts options, and manages browser-local column state."
            ),
        },
    )


def _table_context(request: HttpRequest) -> dict[str, object]:
    page = load_simple_table_page(request)
    return {
        "spec": page.spec,
        "spec_wire": _spec_wire(page.spec),
        "rows": page.rows,
        "badge": _("⚡ Server-Rendered HTML (0 JS Dependencies)"),
        "page_title": _("Simple Table & Smart Search"),
        "page_subtitle": _(
            "Lightweight, accessible standard HTML table with progressive client enhancements: "
            "smart query syntax, column filters, and browser-local settings."
        ),
        "highlights": [
            {
                "icon": "🔍",
                "title": _("Smart Search Query"),
                "desc": _("Try typing 'category:Peripherals', 'price:>100', or '-desk' in the search bar for instant evaluated filtering."),
            },
            {
                "icon": "⚙️",
                "title": _("Column Settings Modal"),
                "desc": _("Click the gear icon to reorder columns with drag & drop (SortableJS), toggle visibility, and pin left/right."),
            },
            {
                "icon": "📑",
                "title": _("Server-Side Pagination"),
                "desc": _("Snappy page switching and page size selection (10, 25, 50) without transferring full database tables."),
            },
            {
                "icon": "📄",
                "title": _("Direct File Exports"),
                "desc": _("Download formatted PDF reports or Excel spreadsheets that match active search terms and visible columns."),
            },
        ],
        "host_boundary": _(
            "Queries database rows with pagination (LIMIT/OFFSET), validates permissions, and generates PDF/Excel binary files."
        ),
        "spec_boundary": _(
            "Generates semantic HTML with typed cells, evaluates search operators, manages settings modal, and stores preferences in localStorage."
        ),
        "contract": (
            "page = load_simple_table_page(request)\n"
            "assert validate_spec(page.spec).ok\n"
            "return render(request, 'demo/info.html', {'spec': page.spec, 'rows': page.rows})"
        ),
    }


def simple_table(request: HttpRequest) -> HttpResponse:
    return render(request, "demo/info.html", _table_context(request))


def simple_table_fragment(request: HttpRequest) -> HttpResponse:
    return render(request, "demo/spec_fragment.html", _table_context(request))


def formatters(request: HttpRequest) -> HttpResponse:
    spec, rows = build_formatter_showcase()
    return render(
        request,
        "demo/info.html",
        {
            "spec": spec,
            "spec_wire": _spec_wire(spec),
            "rows": rows,
            "badge": _("Explicit locale and timezone"),
            "page_title": _("Dates, times & locales"),
            "page_subtitle": _(
                "Compare the same ISO instants in Ukrainian and US formats, "
                "show a time-only value, and format per-row currencies."
            ),
            "highlights": [
                {
                    "icon": "🌍",
                    "title": _("Stable locale output"),
                    "desc": _("Each column declares its locale and timezone, independent of the visitor's browser settings."),
                },
                {
                    "icon": "🕒",
                    "title": _("Date, time, and ISO formats"),
                    "desc": _("DateTimeFormatter handles date/time values, UTC instants, and a time-only format."),
                },
                {
                    "icon": "💱",
                    "title": _("Per-row currencies"),
                    "desc": _("CurrencyFormatter uses row currency metadata for UAH, USD, and JPY precision."),
                },
            ],
            "host_boundary": _(
                "The host supplies JSON-safe ISO values and per-row currency codes; it keeps the original data unchanged."
            ),
            "spec_boundary": _(
                "Typed column formatters define display locale, timezone, output format, currency, and precision."
            ),
        },
    )


def ag_grid(request: HttpRequest) -> HttpResponse:
    spec, rows = load_ag_grid_page(request)
    return render(
        request,
        "demo/info.html",
        {
            "spec": spec,
            "spec_wire": _spec_wire(spec),
            "rows": rows,
            "badge": _("🚀 High-Throughput Virtualized Grid"),
            "page_title": _("AG Grid (1,000+ Rows)"),
            "page_subtitle": _(
                "High-throughput virtualized data grid streaming a 1,000-order Django JSON datasource with infinite scrolling, server-side set filtering, and column sorting."
            ),
            "highlights": [
                {
                    "icon": "⚡",
                    "title": _("Infinite Scrolling"),
                    "desc": _("Scroll smoothly through 1,000+ records with on-demand chunk fetching from the Django JSON datasource."),
                },
                {
                    "icon": "🎯",
                    "title": _("Column Set Filters"),
                    "desc": _("Click the filter icon on the 'Region' column header to filter rows by selectable checkboxes."),
                },
                {
                    "icon": "🗓️",
                    "title": _("Locale-aware date cells"),
                    "desc": _("Dates use en-US in UTC. Invalid values fall back to the escaped text <invalid date>."),
                },
                {
                    "icon": "↕️",
                    "title": _("Server-Side Sorting"),
                    "desc": _("Click any column header to sort ascending or descending directly through the Django backend API."),
                },
                {
                    "icon": "📊",
                    "title": _("Live Slice Export"),
                    "desc": _("Export the current filtered and sorted data slice into a formatted spreadsheet."),
                },
                {
                    "icon": "💾",
                    "title": _("Browser-local Page State"),
                    "desc": _("Reload the page to keep table settings and the host-owned inspector layout below."),
                },
                {
                    "icon": "🧩",
                    "title": _("Named presets include host layout"),
                    "desc": _("Save a column preset to capture the inspector's open state and width, then restore them when the preset is applied."),
                },
            ],
            "host_boundary": _(
                "Provides Django JSON endpoint (/grid/sales/rows/), handles startRow/endRow slicing, and executes SQL/Python filtering."
            ),
            "spec_boundary": _(
                "Provides AG Grid integration, localized dates with escaped invalid-value fallbacks, infinite data loading, column presets, and the PageState browser API."
            ),
            "page_state_demo": True,
            "contract": (
                "spec = GridViewSpec(\n"
                "    id='sales_grid',\n"
                "    config=GridViewConfig(page_state_scope='ag-grid-showcase'),\n"
                ")\n"
                "state = GridView.PageState.forRoot(spec_root)\n"
                "state.put('layout.inspector', {'open': True, 'width': 360})\n"
                "settings = GridView.byId.get('sales_grid_table')._colSettings\n"
                "settings.setPageStateHooks({\n"
                "    getPageState: () => ({ inspector: readInspectorState() }),\n"
                "    applyPageState: ({ inspector }) => applyInspectorState(inspector),\n"
                "})\n"
                "assert validate_spec(spec).ok\n"
                "return render(request, 'demo/info.html', {'spec': spec, 'rows': rows})"
            ),
        },
    )


def ag_grid_rows(request: HttpRequest) -> JsonResponse:
    rows = list(get_grid_sales())
    regions = {item for item in request.GET.get("region", "").split(",") if item}
    if regions:
        rows = [row for row in rows if row["region"] in regions]
    try:
        column_filters = json.loads(request.GET.get("filters", "{}"))
    except json.JSONDecodeError:
        column_filters = {}
    if isinstance(column_filters, dict):
        region_filter = column_filters.get("region")
        if isinstance(region_filter, dict):
            region_values = region_filter.get("values", ())
            if isinstance(region_values, list):
                rows = [row for row in rows if row["region"] in region_values]
        product_filter = column_filters.get("product")
        if isinstance(product_filter, dict):
            product_query = str(product_filter.get("filter", "")).casefold().strip()
            if product_query:
                rows = [row for row in rows if product_query in str(row["product"]).casefold()]
    query = request.GET.get("q", "").casefold().strip()
    if query:
        rows = [
            row
            for row in rows
            if query in " ".join(str(value) for value in row.values()).casefold()
        ]
    try:
        sort_model = json.loads(request.GET.get("sort", "[]"))
    except json.JSONDecodeError:
        sort_model = []
    if (
        rows
        and isinstance(sort_model, list)
        and sort_model
        and isinstance(sort_model[0], dict)
    ):
        field = sort_model[0].get("colId")
        if isinstance(field, str) and field in rows[0]:
            rows.sort(
                key=lambda row: row[field], reverse=sort_model[0].get("sort") == "desc"
            )
    try:
        start, end = (
            max(0, int(request.GET.get("startRow", "0"))),
            max(1, int(request.GET.get("endRow", "100"))),
        )
    except ValueError:
        start, end = 0, 100
    return JsonResponse({"data": rows[start:end], "lastRow": len(rows)})
_DEMO_PRODUCTS = get_demo_collection_products()


def collections_showcase(request: HttpRequest) -> HttpResponse:
    spec = build_collections_grid_spec()
    return render(
        request,
        "demo/collections.html",
        {
            "spec": spec,
            "spec_wire": _spec_wire(spec),
            "rows": (),
            "page_title": _("Collections & Batch Drag-and-Drop"),
            "page_subtitle": _(
                "Assigning catalog products to collections via AG Grid multi-select checkboxes, "
                "batch drag-and-drop into HTML drop targets, and unified feedback dialogs."
            ),
        },
    )


def collections_products_rows(request: HttpRequest) -> JsonResponse:
    rows = list(_DEMO_PRODUCTS)
    collection = request.GET.get("collection", "").strip()
    if collection and collection != "all":
        rows = [r for r in rows if r["collection_id"] == collection]
    q = request.GET.get("q", "").casefold().strip()
    if q:
        rows = [r for r in rows if q in r["title"].casefold() or q in r["upc"].casefold()]

    try:
        sort_model = json.loads(request.GET.get("sort", "[]"))
    except json.JSONDecodeError:
        sort_model = []
    if (
        rows
        and isinstance(sort_model, list)
        and sort_model
        and isinstance(sort_model[0], dict)
    ):
        field = sort_model[0].get("colId")
        if isinstance(field, str) and field in rows[0]:
            rows.sort(
                key=lambda row: row[field],
                reverse=sort_model[0].get("sort") == "desc",
            )

    try:
        start = max(0, int(request.GET.get("startRow", 0)))
        end = max(start, int(request.GET.get("endRow", start + 50)))
    except ValueError:
        return JsonResponse({"error": "Invalid row range"}, status=400)
    return JsonResponse({"data": rows[start:end], "lastRow": len(rows)})


def collections_products_assign(request: HttpRequest) -> JsonResponse:
    if request.method != "POST":
        return JsonResponse({"error": "POST required"}, status=405)
    try:
        body = json.loads(request.body.decode("utf-8"))
    except ValueError:
        return JsonResponse({"error": "Invalid JSON"}, status=400)
    p_ids = body.get("product_ids") if isinstance(body, dict) else None
    target_id = body.get("collection_id") if isinstance(body, dict) else None
    product_ids = {row["id"] for row in _DEMO_PRODUCTS}
    target = next((p for p in get_demo_collection_products() if p["collection_id"] == target_id), None)
    if not isinstance(p_ids, list) or target is None or any(
        not isinstance(product_id, str) or product_id not in product_ids for product_id in p_ids
    ):
        return JsonResponse({"error": "Invalid assignment"}, status=400)
    target_name = target["collection_name"]

    for r in _DEMO_PRODUCTS:
        if r["id"] in p_ids:
            r["collection_id"] = target_id
            r["collection_name"] = target_name

    return JsonResponse({"ok": True, "updated": len(p_ids)})



def filters(request: HttpRequest) -> HttpResponse:
    page = load_filter_lab_page(request)
    return render(
        request,
        "demo/info.html",
        {
            "spec": page.spec,
            "spec_wire": _spec_wire(page.spec),
            "rows": page.rows,
            "badge": _("🔬 Server-Side Facets & Debounce"),
            "page_title": _("Faceted Filtering Lab"),
            "page_subtitle": _(
                "Interactive filtering laboratory demonstrating server-side facet recalculation (exclude-own model) and 350ms debounced multiselect menus."
            ),
            "highlights": [
                {
                    "icon": "🔬",
                    "title": _("Dynamic Facet Counters"),
                    "desc": _("Select a Region or Status to see remaining matching counts update dynamically using the exclude-own rule."),
                },
                {
                    "icon": "⏱️",
                    "title": _("350ms Debounced Batching"),
                    "desc": _("Click multiple checkboxes quickly; requests are batched to avoid overwhelming the server."),
                },
                {
                    "icon": "🔄",
                    "title": _("HTMX Partial Swaps"),
                    "desc": _("Results and facet counts refresh seamlessly via lightweight HTML fragment swaps without full page reloads."),
                },
                {
                    "icon": "📊",
                    "title": _("KPI Result Cards"),
                    "desc": _("Summary cards update in real time to reflect the total revenue and order volume for current filter selections."),
                },
            ],
            "host_boundary": _(
                "Reads active filter parameters, executes exclude-own facet aggregations, filters source records, and renders fragment HTML."
            ),
            "spec_boundary": _(
                "Renders dropdown menus, handles 350ms input debouncing, maintains menu open state across swaps, and binds target cards."
            ),
            "contract": (
                "page = load_filter_lab_page(request)\n"
                "assert validate_spec(page.spec).ok\n"
                "return render(request, 'demo/spec_fragment.html', {'spec': page.spec, 'rows': page.rows})"
            ),
        },
    )


def filters_fragment(request: HttpRequest) -> HttpResponse:
    page = load_filter_lab_page(request)
    return render(request, "demo/spec_fragment.html", {"spec": page.spec, "rows": page.rows})


def workflows(request: HttpRequest) -> HttpResponse:
    spec, rows = load_workflow_page()
    return render(
        request,
        "demo/info.html",
        {
            "spec": spec,
            "spec_wire": _spec_wire(spec),
            "rows": rows,
            "badge": _("✍️ Transactional UI & Optimistic Updates"),
            "page_title": _("Inline Editing & Workflows"),
            "page_subtitle": _(
                "Direct cell editing with optimistic client updates, validation error diagnostics, and secure POST commit endpoints."
            ),
            "highlights": [
                {
                    "icon": "✍️",
                    "title": _("One-Click Status Change"),
                    "desc": _("Click any order's status dropdown in the table to modify its state directly inline."),
                },
                {
                    "icon": "🛡️",
                    "title": _("Server Validation & Commit"),
                    "desc": _("Changes are submitted via POST JSON to a real Django endpoint with full validation and permission checks."),
                },
                {
                    "icon": "🔄",
                    "title": _("Optimistic UI & Diagnostics"),
                    "desc": _("UI updates immediately with subtle visual feedback; automatically reverts and shows an error banner if the server rejects."),
                },
                {
                    "icon": "🔄",
                    "title": _("Session Reset"),
                    "desc": _("Sample data resets on page refresh so you can safely test different workflow transitions."),
                },
            ],
            "host_boundary": _(
                "Validates POST JSON payload, enforces allowed status transitions, checks permissions, and returns JSON success/error response."
            ),
            "spec_boundary": _(
                "Declares editable columns, renders inline dropdown editor, manages optimistic UI state, and dispatches HTTP commit requests."
            ),
            "contract": (
                "spec, rows = load_workflow_page()\n"
                "assert validate_spec(spec).ok\n"
                "return JsonResponse({'status': 'ok', 'id': order_id, 'status_value': status})"
            ),
        },
    )


def sample_edit(request: HttpRequest, order_id: int) -> HttpResponse:
    if request.method != "POST":
        return JsonResponse({"detail": "POST required"}, status=405)
    try:
        payload = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse({"status": "error", "detail": "JSON body required"}, status=400)
    status = payload.get("status")
    if order_id not in {row["id"] for row in get_sales()} or status not in {"pending", "shipped"}:
        return JsonResponse({"status": "error", "detail": "Invalid order or status"}, status=400)
    return JsonResponse({"status": "ok", "id": order_id, "status_value": status})


def composition(request: HttpRequest) -> HttpResponse:
    spec = build_composition_spec()
    return render(
        request,
        "demo/info.html",
        {
            "spec": spec,
            "spec_wire": _spec_wire(spec),
            "rows": get_sales(),
            "badge": _("📑 Declarative Layout Engine"),
            "page_title": _("Split Panes & Tabbed Composition"),
            "page_subtitle": _(
                "Multi-area composition within a single declarative specification: tabs, asymmetric split panes, side-by-side worklists, and isolated KPI cards."
            ),
            "highlights": [
                {
                    "icon": "📑",
                    "title": _("Tabs Without Navigation"),
                    "desc": _("Switch between Overview, Charts, Tables, and Mixed views instantly within a single page specification."),
                },
                {
                    "icon": "🪟",
                    "title": _("Asymmetric Split Panes"),
                    "desc": _("Display complementary side-by-side worklists and charts with responsive stacking on narrower screens."),
                },
                {
                    "icon": "🧩",
                    "title": _("Unified Area Tree"),
                    "desc": _("Declare complex screen structures in pure Python without writing bespoke CSS grid layouts or custom HTML templates."),
                },
                {
                    "icon": "📊",
                    "title": _("Context-Isolated KPIs"),
                    "desc": _("KPI metrics and charts render within their own isolated scopes without interfering with adjacent table states."),
                },
            ],
            "host_boundary": _(
                "Supplies datasets for all declared blocks, handles permissions, and processes individual block data requests."
            ),
            "spec_boundary": _(
                "Defines the complete area tree, tab activation state, responsive CSS Grid layout, and DOM block mounting."
            ),
            "contract": (
                "spec = build_composition_spec()\n"
                "assert validate_spec(spec).ok\n"
                "return render(request, 'demo/info.html', {'spec': spec, 'rows': ()})"
            ),
        },
    )


def product_catalog(request: HttpRequest) -> HttpResponse:
    spec, rows = build_product_catalog_spec(request)
    return render(
        request,
        "demo/product_catalog.html",
        {
            "spec": spec,
            "spec_wire": _spec_wire(spec),
            "rows": rows,
            "catalog_rows": rows,
            "page_title": _("Product Catalog"),
            "badge": _("🧭 Search, Filters & Details"),
            "page_subtitle": _(
                "Explore the shared sample products with smart search, category and availability filters, and a detail panel beside the table."
            ),
            "highlights": [
                {
                    "icon": "🔎",
                    "title": _("Smart Product Search"),
                    "desc": _(
                        "Search product names, categories, and SKUs from the toolbar."
                    ),
                },
                {
                    "icon": "🎛️",
                    "title": _("Category and Stock Filters"),
                    "desc": _(
                        "Narrow the table by category or availability in the filter drawer."
                    ),
                },
                {
                    "icon": "🧾",
                    "title": _("Product Details"),
                    "desc": _(
                        "Select a product row to inspect its stock, price, and update date."
                    ),
                },
            ],
            "host_boundary": _(
                "Supplies the shared sample products and resolves the initially selected detail record."
            ),
            "spec_boundary": _(
                "Declares the filter drawer, smart-search toolbar, product table, and detail area."
            ),
        },
    )


def product_tree(request: HttpRequest) -> HttpResponse:
    spec = build_product_tree_spec(request)
    return render(
        request,
        "demo/product_tree.html",
        {
            "spec": spec,
            "spec_wire": _spec_wire(spec),
            "rows": (),
            "page_title": _("Product Tree"),
            "badge": _("🌳 Categories & Products"),
            "page_subtitle": _(
                "Browse the shared sample products by category and inspect details beside the tree."
            ),
            "highlights": [
                {
                    "icon": "🌿",
                    "title": _("Searchable Product Tree"),
                    "desc": _("GridViewSpec handles tree search, category expansion, and active selection."),
                },
                {
                    "icon": "🧾",
                    "title": _("Details on Selection"),
                    "desc": _("Select a category or product to load its details in the panel beside the tree."),
                },
                {
                    "icon": "↕",
                    "title": _("Drag to Reorder"),
                    "desc": _("Move products between categories or reorder categories. The host saves the tree for this browser session."),
                },
            ],
            "host_boundary": _(
                "Groups the shared sample products, serves each detail record, and saves tree moves in a signed browser cookie."
            ),
            "spec_boundary": _(
                "Renders the native navigation tree and positions the detail area in the page layout."
            ),
        },
    )


def product_tree_details(request: HttpRequest, item_id: str) -> HttpResponse:
    detail = get_product_tree_detail(item_id, request)
    if detail is None:
        raise Http404("Product tree item not found")
    return render(request, "demo/_product_tree_details_content.html", {"detail": detail})


@require_POST
def product_tree_move(request: HttpRequest) -> HttpResponse:
    source_id = request.POST.get("source_id", "")
    target_id = request.POST.get("target_id", "")
    position = request.POST.get("position", "")
    try:
        state = move_product_tree_item(request, source_id, target_id, position)
    except ValueError as exc:
        return JsonResponse({"error": str(exc)}, status=400)
    response = JsonResponse({"ok": True, "categories": state["categories"], "products": state["products"]})
    save_product_tree_state(response, request, state)
    return response


def schema_renderer(request: HttpRequest) -> HttpResponse:
    page = load_schema_renderer_page()
    return render(
        request,
        "demo/schema_renderer.html",
        {
            "spec": page.spec,
            "wire_json": page.wire_json,
            "full_spec_json": page.full_spec_json,
            "data_sources": page.data_sources,
        },
    )


def mcp_server(request: HttpRequest) -> HttpResponse:
    return render(request, "demo/mcp.html")


def integration(request: HttpRequest) -> HttpResponse:
    return redirect("demo_install")


def install(request: HttpRequest) -> HttpResponse:
    spec = build_install_spec()
    return render(request, "demo/install.html", {"spec": spec, "spec_wire": _spec_wire(spec)})
