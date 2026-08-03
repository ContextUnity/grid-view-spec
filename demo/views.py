"""Django views: each visible page calls a validated, host-owned loader."""

from __future__ import annotations

import json

from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from grid_view_spec import GridViewSpec, spec_to_wire

from demo.data import get_grid_sales, get_sales
from demo.showcases.ag_grid import load_ag_grid_page
from demo.showcases.catalog import (
    build_composition_spec,
    build_home_spec,
    build_install_spec,
    build_integration_spec,
)
from demo.showcases.dashboard import load_dashboard_page
from demo.showcases.example_dashboard import load_example_dashboard
from demo.showcases.filter_lab import load_filter_lab_page
from demo.showcases.schema_renderer import load_schema_renderer_page
from demo.showcases.simple_table import load_simple_table_page
from demo.showcases.simple_table import build_simple_table_spec
from demo.showcases.workflows import load_workflow_page


def _spec_wire(spec: GridViewSpec) -> str:
    return json.dumps(spec_to_wire(spec), indent=2, sort_keys=True)


def _element_page(request: HttpRequest, slug: str) -> dict[str, object] | None:
    simple = load_simple_table_page(request)
    ag_spec, ag_rows = load_ag_grid_page(request)
    dashboard = load_dashboard_page(request)
    filters_page = load_filter_lab_page(request)
    workflow_spec, workflow_rows = load_workflow_page()
    composition_spec = build_composition_spec()
    panel_toolbar_spec = build_simple_table_spec(
        page=1,
        page_size=5,
        total=len(simple.rows),
        search=request.GET.get("q", "").strip(),
        category=request.GET.get("category", ""),
        toolbar_presentation="panel",
    )
    entries = {
        "tables": ("Tables", "Simple table", "The baseline server-rendered table: typed cells, sorting, renderers, empty state, pagination, and browser-local columns.", "The host supplies the current page of rows. The runtime adds sort, search, filter, and settings interaction without changing the structural spec.", simple.spec, simple.rows),
        "ag-grid": ("Tables", "AG Grid", "AG Grid uses a Django JSON datasource with infinite scrolling. Region uses a selectable set filter, not a free-text column search.", "The host filters, sorts, and pages JSON blocks. The package provides config, assets, browser-local settings, and datasource lifecycle.", ag_spec, ag_rows),
        "columns": ("Tables", "Columns", "A column maps a row field to a heading, formatter, alignment, width, sort behavior, and optional filter. This table shows text, number, currency, and date-like values.", "Rows stay host-owned. GridViewColumn declares how the renderer exposes each field; the host chooses the query and the serialized row shape.", simple.spec, simple.rows),
        "column-filters": ("Tables", "Column search", "Column headers can expose a normal text search or a selectable set of values. The AG Grid Region header demonstrates the set variant; a normal filter accepts a text expression.", "The spec selects the filter kind per column. The host receives the resulting model and translates it to SQL, an API query, or an in-memory predicate.", ag_spec, ag_rows),
        "pagination": ("Tables", "Pagination", "The footer exposes page sizes and page navigation. This example uses the fragment endpoint so only the table spec is swapped.", "The host reads page and page_size, slices rows, then returns the same validated spec with fresh pagination metadata.", simple.spec, simple.rows),
        "column-settings": ("Tables", "Column settings", "The gear opens a portaled modal for visibility, pinning, ordering, and presets. Escape and backdrop close it.", "Session layout state lives in localStorage. A host can opt into durable named presets through its preference backend.", simple.spec, simple.rows),
        "toolbar-inline": ("Toolbar", "Inline toolbar", "A toolbar is a sibling block placed directly above its table. Search, saved searches, filter controls, export actions, and the settings gear are presented as one operational row.", "GridViewToolbar binds every control to a target table by ID. The default presentation keeps controls inline; the host supplies request parsing and endpoints.", simple.spec, simple.rows),
        "toolbar-panel": ("Toolbar", "Panel toolbar", "The same controls can be rendered with presentation=\"panel\" when the toolbar needs its own visual surface rather than blending into the surrounding page.", "Only the presentation changes. The search, target, filters, actions, and host request contract are the same as the inline toolbar.", panel_toolbar_spec, simple.rows),
        "smart-search": ("Toolbar", "Smart search", "Search understands plain terms and the package smart-query syntax. It is server-aware here, so the host rebuilds the current result set from q.", "Typing updates the host query; the loader parses q, returns filtered rows, and the renderer keeps the toolbar state synchronized.", simple.spec, simple.rows),
        "saved-searches": ("Toolbar", "Saved searches", "The bookmark stores the current smart-search value; the folder opens the browser-local saved-search list and restores a saved query.", "The runtime persists saved queries in browser storage. A production host may additionally persist named searches through GridViewHost preferences.", simple.spec, simple.rows),
        "exports": ("Toolbar", "Export actions", "PDF and XLSX buttons belong to GridViewActions and are attached to the toolbar. They pass the active query and visible columns to a registered export builder.", "The export builder calls the same request-aware page loader through ctx.request; authorization and file delivery remain host responsibilities.", simple.spec, simple.rows),
        "toolbar-icons": ("Toolbar", "Toolbar icons", "The information icon opens smart-search syntax help; bookmark saves a query; folder loads saved queries. PDF/XLSX invoke declared exports, while the table gear opens column settings.", "Every visible control is either declared in GridViewToolbar/GridViewActions or emitted by the bound table settings. Runtime handlers use the IDs and data attributes from that wire contract.", simple.spec, simple.rows),
        "filters": ("Filtering", "Filters", "Single select closes immediately. Multiselect batches quick checkbox choices for 350 ms, then updates the server/faceted result and reopens the menu after an HTMX swap.", "The host owns filter parsing and facets; the spec describes options, scope, target, and current selection.", filters_page.spec, filters_page.rows),
        "kpi-cards": ("Analytics", "KPI and cards", "KPI values aggregate the current host row slice; cards summarize important operational states.", "The host supplies rows and aggregate inputs. The spec declares label, aggregate, formatting, tone, and placement.", dashboard.spec, dashboard.rows),
        "charts": ("Analytics", "Charts", "Charts receive host-computed datasets and render after their scope exists. The example includes bar, line, and donut variants in the dashboard.", "The host shapes chart points; the spec declares type, axes, series, and layout.", dashboard.spec, dashboard.rows),
        "layout": ("Layout", "Tabs and layout areas", "One layout spec declares isolated KPI, chart, table, and asymmetric split panes. Tabs activate a declared area; they do not navigate to a new host page.", "The host owns data and explanatory copy. The spec owns block placement, active tab state, areas, and surfaces.", composition_spec, get_sales()),
        "inline-edit": ("Workflows", "Inline editing", "Edit status exposes a real POST JSON boundary and returns an explicit success/error result. Sample data resets on refresh.", "The host validates the edit endpoint and permissions. The spec declares editable fields, editor options, and commit endpoint.", workflow_spec, workflow_rows),
    }
    entry = entries.get(slug)
    if not entry:
        return None
    group, title, description, how_it_works, spec, rows = entry
    python_contracts = {
        "tables": "GridViewTable(id=\"products_table\", backend=\"simple\", columns=(...), pagination=GridViewTablePagination(...))",
        "ag-grid": "GridViewTable(id=\"sales_grid_table\", backend=\"ag_grid\", datasource=GridViewDataSource(endpoint=\"/data-grid/rows/\"))",
        "columns": "GridViewColumn(id=\"price\", label=\"Price\", field=\"price\", type=\"currency\", align=\"right\")",
        "smart-search": "GridViewToolbar(id=\"products_toolbar\", search=GridViewSearch(bind=\"products_table\", backend=\"server\", mode=\"smart\"))",
        "saved-searches": "GridViewSearch(bind=\"products_table\", backend=\"server\", saved=True)",
        "toolbar-inline": "GridViewToolbar(id=\"products_toolbar\", presentation=\"default\", search=GridViewSearch(bind=\"products_table\"), filters=\"products_filters\", actions=\"products_actions\", target=\"products_table\")",
        "toolbar-panel": "GridViewToolbar(id=\"products_toolbar\", presentation=\"panel\", search=GridViewSearch(bind=\"products_table\"), filters=\"products_filters\", actions=\"products_actions\", target=\"products_table\")",
        "toolbar-icons": "GridViewToolbar(search=GridViewSearch(saved=True, mode=\"smart\"), actions=\"products_actions\", target=\"products_table\")",
        "filters": "GridViewFilters(id=\"sales_filters\", schema=(GridViewFilter(type=\"multiselect\", ...),), target=\"sales_table\")",
        "column-filters": "GridViewColumn(id=\"region\", filter=GridViewFilter(type=\"set\", ...)); GridViewColumn(id=\"product\", filter=GridViewFilter(type=\"text\", ...))",
        "pagination": "GridViewTablePagination(page=page, page_size=page_size, total=total, mode=\"fragment\", fragment_endpoint=\"/simple/fragment/\")",
        "exports": "GridViewExportAction(id=\"xlsx\", format=\"xlsx\", target=\"products_table\", params={\"builder\": \"products_simple\"})",
        "column-settings": "GridViewTableSettings(columns=True, order=True, visibility=True, pinning=True)",
        "kpi-cards": "GridViewKpi(items=(KpiSpec(label=\"Revenue\", aggregate=\"sum\", column_key=\"amount\", format=\"currency\"),))",
        "charts": "GridViewCharts(charts=(GridViewChart(id=\"trend\", type=\"line\", x=\"date\", y=(\"amount\",), data=points),))",
        "layout": "GridViewLayout(root=GridViewArea(id=\"root\", areas=(GridViewArea(id=\"composition_tables_area\", blocks=(\"composition_orders\",)),)))",
        "inline-edit": "GridViewTableEdit(mode=\"row\", commit_endpoint=\"/workflows/edit/{id}/\", confirm=True)",
    }
    group_order = {"Tables": 0, "Toolbar": 1, "Filtering": 2, "Analytics": 3, "Layout": 4, "Workflows": 5}
    navigation = tuple(sorted(
        (
            {"slug": key, "group": item[0], "label": item[1]}
            for key, item in entries.items()
        ),
        key=lambda item: (group_order[item["group"]], item["label"]),
    ))
    return {"navigation": navigation, "active_slug": slug, "group": group, "title": title, "description": description, "how_it_works": how_it_works, "python_contract": python_contracts[slug], "spec": spec, "rows": rows, "spec_wire": _spec_wire(spec)}


def index(request: HttpRequest) -> HttpResponse:
    spec = build_home_spec()
    return render(request, "demo/index.html", {"spec": spec, "spec_wire": _spec_wire(spec)})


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
                ("Orders section", _spec_wire(page.orders_spec)),
                ("Analytics section", _spec_wire(page.analytics_spec)),
            ),
            "page_title": "Example dashboard",
            "page_subtitle": "Two focused operations surfaces: a local order overview and a separately filterable analytics worklist.",
            "boundary": "The host shapes each section’s rows from request values. GridViewSpec declares the two layouts, their targets, and the runtime interactions inside each scope.",
        },
    )


def _table_context(request: HttpRequest) -> dict[str, object]:
    page = load_simple_table_page(request)
    return {
        "spec": page.spec,
        "spec_wire": _spec_wire(page.spec),
        "rows": page.rows,
        "page_title": "Simple Table",
        "page_subtitle": (
            "Server pagination plus client sort, search, column filters, renderers, "
            "empty state, and browser-local column settings."
        ),
        "contract": (
            "page = load_simple_table_page(request)\n"
            "assert validate_spec(page.spec).ok\n"
            "return render(request, 'demo/simple_table.html', {'spec': page.spec, 'rows': page.rows})"
        ),
    }


def simple_table(request: HttpRequest) -> HttpResponse:
    return render(request, "demo/simple_table.html", _table_context(request))


def simple_table_fragment(request: HttpRequest) -> HttpResponse:
    return render(request, "demo/spec_fragment.html", _table_context(request))


def ag_grid(request: HttpRequest) -> HttpResponse:
    spec, rows = load_ag_grid_page(request)
    return render(
        request,
        "demo/info.html",
        {
            "spec": spec,
            "spec_wire": _spec_wire(spec),
            "rows": rows,
            "page_title": "AG Grid",
            "page_subtitle": (
                "AG Grid streams a 1,000-order Django datasource in server-side blocks; "
                "scroll, filters, and sorting stay live."
            ),
            "boundary": (
                "Host endpoint: query and serialize rows. Package: AG Grid config, "
                "settings gear, runtime boot, and browser-local state."
            ),
            "contract": (
                "spec, rows = load_ag_grid_page(request)\n"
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


def filters(request: HttpRequest) -> HttpResponse:
    page = load_filter_lab_page(request)
    return render(
        request,
        "demo/info.html",
        {
            "spec": page.spec,
            "spec_wire": _spec_wire(page.spec),
            "rows": page.rows,
            "page_title": "Filters",
            "page_subtitle": (
                "Filter Region and Status to recalculate matching orders, revenue, and facet counts."
            ),
            "boundary": (
                "The host reads Region/Status, filters source rows, recomputes facet counts, "
                "and rebuilds result cards."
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


def dashboard(request: HttpRequest) -> HttpResponse:
    page = load_dashboard_page(request)
    return render(
        request,
        "demo/dashboard.html",
        {
            "spec": page.spec,
            "spec_wire": _spec_wire(page.spec),
            "rows": page.rows,
            "page_title": "Analytics",
            "page_subtitle": (
                "Host-computed KPI and ECharts data, current-slice PDF/XLSX export, "
                "and browser-local settings."
            ),
            "contract": (
                "page = load_dashboard_page(request)\n"
                "assert validate_spec(page.spec).ok\n"
                "return render(request, 'demo/dashboard.html', {'spec': page.spec, 'rows': page.rows})"
            ),
        },
    )


def workflows(request: HttpRequest) -> HttpResponse:
    spec, rows = load_workflow_page()
    return render(
        request,
        "demo/info.html",
        {
            "spec": spec,
            "spec_wire": _spec_wire(spec),
            "rows": rows,
            "page_title": "Order status workflow",
            "page_subtitle": (
                "A concrete status-change workflow. It is resettable sample data, not a hidden form."
            ),
            "boundary": (
                "No sample record is persisted. The endpoint validates allowed fields "
                "and returns a clear JSON result; reload resets the data."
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
            "page_title": "Composition",
            "page_subtitle": (
                "Use the Overview and Contract tabs to switch live content areas. "
                "The page shell provides the explanatory copy; the spec provides the structure."
            ),
            "boundary": (
                "The host owns this explanatory copy. The spec owns the tab targets, "
                "active state, and structural layout."
            ),
            "contract": (
                "spec = build_composition_spec()\n"
                "assert validate_spec(spec).ok\n"
                "return render(request, 'demo/info.html', {'spec': spec, 'rows': ()})"
            ),
        },
    )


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


def integration(request: HttpRequest) -> HttpResponse:
    return redirect("demo_install")


def install(request: HttpRequest) -> HttpResponse:
    spec = build_install_spec()
    return render(request, "demo/install.html", {"spec": spec, "spec_wire": _spec_wire(spec)})
