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


from demo.showcases.element_specs import get_element_entry


def _element_page(request: HttpRequest, slug: str) -> dict[str, object] | None:
    entry = get_element_entry(request, slug)
    if not entry:
        return None
    slugs = (
        ("tables", "Tables", "Simple table"),
        ("ag-grid", "Tables", "AG Grid"),
        ("columns", "Tables", "Columns"),
        ("column-filters", "Tables", "Column search"),
        ("pagination", "Tables", "Pagination"),
        ("column-settings", "Tables", "Column settings"),
        ("toolbar-inline", "Toolbar", "Inline toolbar"),
        ("toolbar-panel", "Toolbar", "Panel toolbar"),
        ("smart-search", "Toolbar", "Smart search"),
        ("saved-searches", "Toolbar", "Saved searches"),
        ("exports", "Toolbar", "Export actions"),
        ("toolbar-icons", "Toolbar", "Toolbar icons"),
        ("filters", "Filtering", "Filters"),
        ("kpi-cards", "Analytics", "KPI and cards"),
        ("charts", "Analytics", "Charts"),
        ("layout", "Layout", "Tabs and layout areas"),
        ("inline-edit", "Workflows", "Inline editing"),
    )
    group_order = {"Tables": 0, "Toolbar": 1, "Filtering": 2, "Analytics": 3, "Layout": 4, "Workflows": 5}
    navigation = tuple(sorted(
        [{"slug": s[0], "group": s[1], "label": s[2]} for s in slugs],
        key=lambda item: (group_order[item["group"]], item["label"]),
    ))
    return {
        "navigation": navigation,
        "active_slug": slug,
        "group": entry["group"],
        "title": entry["title"],
        "description": entry["description"],
        "how_it_works": entry["how_it_works"],
        "python_contract": entry["python_contract"],
        "spec": entry["spec"],
        "rows": entry["rows"],
        "spec_wire": _spec_wire(entry["spec"]),
    }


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


def mcp_server(request: HttpRequest) -> HttpResponse:
    return render(request, "demo/mcp.html")


def integration(request: HttpRequest) -> HttpResponse:
    return redirect("demo_install")


def install(request: HttpRequest) -> HttpResponse:
    spec = build_install_spec()
    return render(request, "demo/install.html", {"spec": spec, "spec_wire": _spec_wire(spec)})
