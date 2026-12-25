"""Django views: each visible page calls a validated, host-owned loader."""

from __future__ import annotations

import json

from django.http import Http404, HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils.translation import gettext_lazy as _
from django.views.decorators.http import require_POST
from grid_view_spec import GridViewSpec, spec_to_wire
from grid_view_spec.types.result import GridViewDiagnostic

from demo.data import get_customers, get_orders, get_products
from demo.nav import DOCS_URL
from demo.showcases import schema_renderer as schema_playground
from demo.showcases.ag_grid import (
    ag_grid_page_copy,
    load_ag_grid_page,
    load_ag_grid_rows,
)
from demo.showcases.catalog import (
    build_composition_spec,
)
from demo.showcases.collections import (
    AssignmentError,
    assign_products,
    collections_page_copy,
    load_collection_rows,
    load_collections_page,
    reset_assignment,
    save_assignment,
)
from demo.showcases.composition import composition_source
from demo.showcases.editing import (
    EditError,
    editing_page_copy,
    editing_rows,
    load_editing_page,
    reset_editing_state,
    save_editing_state,
    save_row,
)
from demo.showcases.element_specs import ELEMENT_ALIASES, ELEMENTS, Element, get_element
from demo.showcases.example_dashboard import load_example_dashboard
from demo.showcases.filter_lab import load_filter_lab_page
from demo.showcases.formatters import build_formatter_showcase, formatters_page_copy
from demo.showcases.home import load_home_example
from demo.showcases.product_catalog import (
    SELECT_ACTION,
    build_product_catalog_spec,
    product_catalog_page_copy,
)
from demo.showcases.rows import grid_block
from demo.showcases.simple_table import load_simple_table_page, simple_table_page_copy
from demo.showcases.tree import (
    build_product_tree_spec,
    get_product_tree_detail,
    move_product_tree_item,
    product_tree_page_copy,
    reset_product_tree_state,
    save_product_tree_state,
)
from demo.showcases.workflows import (
    StatusChangeError,
    change_order_status,
    load_workflow_page,
    reset_workflow_state,
    save_workflow_state,
    workflows_page_copy,
)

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
            if (
                k == "presets"
                and isinstance(v, dict)
                and v
                == {
                    "select_all": True,
                    "empty": False,
                    "non_empty": False,
                    "auto_empty": True,
                }
            ):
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
        return [item for item in cleaned_list if item is not None and item != "" and item != {}]
    return obj


def _spec_wire(spec: GridViewSpec) -> str:
    cleaned = _clean_wire_dict(spec_to_wire(spec))
    return json.dumps(cleaned, indent=2, sort_keys=True)


DOCS_URL_MAP: dict[str, str] = {
    "tables": DOCS_URL + "tables/simple-table/",
    "ag-grid": DOCS_URL + "tables/ag-grid/",
    "columns": DOCS_URL + "tables/columns/",
    "currency-formatting": DOCS_URL + "tables/columns/",
    "column-filters": DOCS_URL + "filtering/semantics/",
    "pagination": DOCS_URL + "tables/simple-table/",
    "column-settings": DOCS_URL + "tables/settings/",
    "info-blocks": DOCS_URL + "blocks/content-callout/",
    "cards": DOCS_URL + "visualization/cards-gallery/",
    "gallery": DOCS_URL + "visualization/cards-gallery/",
    "tree": DOCS_URL + "blocks/header-nav/",
    "toolbar": DOCS_URL + "blocks/toolbar-filters-actions/",
    "actions": DOCS_URL + "blocks/toolbar-filters-actions/#gridviewactions",
    "filters": DOCS_URL + "blocks/toolbar-filters-actions/#gridviewfilters",
    "kpi-cards": DOCS_URL + "visualization/kpi-charts/",
    "charts": DOCS_URL + "visualization/kpi-charts/#gridviewcharts",
    "layout": DOCS_URL + "spec/layout/",
    "inline-edit": DOCS_URL + "tables/editing/",
}


def _element_page(request: HttpRequest, slug: str) -> dict[str, object] | None:
    element = get_element(slug)
    if element is None:
        return None
    spec, rows = element.build(request)
    active_slug = element.nav_slug or element.slug
    groups: dict[str, list[Element]] = {}
    for item in ELEMENTS:
        groups.setdefault(str(item.group), []).append(item)
    return {
        "element": element,
        "nav_groups": tuple(groups.items()),
        "active_group": str(element.group),
        "active_slug": active_slug,
        "spec": spec,
        "rows": rows,
        "python_source": element.python_source(),
        "spec_wire": _spec_wire(spec),
        "docs_url": DOCS_URL_MAP.get(active_slug, DOCS_URL),
    }


def index(request: HttpRequest) -> HttpResponse:
    spec, rows, source = load_home_example()
    return render(
        request,
        "demo/index.html",
        {
            "example_spec": spec,
            "example_rows": rows,
            "example_source": source,
            "order_count": len(get_orders()),
            "product_count": len(get_products()),
            "customer_count": len(get_customers()),
        },
    )


def elements(request: HttpRequest, slug: str) -> HttpResponse:
    if slug in ELEMENT_ALIASES:
        return redirect("demo_elements", slug=ELEMENT_ALIASES[slug])
    context = _element_page(request, slug)
    if context is None:
        raise Http404("Unknown component")
    return render(request, "demo/components.html", context)


def example_dashboard(request: HttpRequest) -> HttpResponse:
    page = load_example_dashboard(request)
    specs = {"summary_spec": page.dashboard_spec, "worklist_spec": page.orders_spec, "page_rows": page.page_rows}
    if request.headers.get("HX-Request") and not request.headers.get("HX-History-Restore-Request"):
        if request.headers.get("HX-Target") == "dashboard-orders":
            # Pagination only replaces the order list.
            return render(request, "demo/spec_fragment.html", {"spec": page.orders_spec, "rows": page.page_rows})
        # A filter or search change refreshes the dashboard spec; the order list rides along out-of-band.
        return render(request, "demo/_dashboard_specs.html", {**specs, "oob": True})
    return render(
        request,
        "demo/dashboard.html",
        {
            **specs,
            "dashboard_contracts": (
                (_("Dashboard"), _spec_wire(page.dashboard_spec)),
                (_("Order list"), _spec_wire(page.orders_spec)),
            ),
            "contract": page.source,
            "badge": _("Showcase"),
            "page_title": _("Sales dashboard"),
            "page_subtitle": _(
                "One request, one filtered slice: KPIs, four charts, and a paginated order list over a year of 2,400 orders."
            ),
            "highlights": [
                {
                    "title": _("Filter everything at once"),
                    "desc": _(
                        "Pick a region, status, category, or channel. The KPIs, all four charts, and the order list are recomputed on the server from the same slice."
                    ),
                },
                {
                    "title": _("Read the facet counts"),
                    "desc": _(
                        "Open another filter afterwards: every option shows how many orders it matches within the current selection."
                    ),
                },
                {
                    "title": _("Search with operators"),
                    "desc": _(
                        "Type tent+europe (both terms), tent,rope (either), or -delivered (exclude) in the search box. Search narrows the same slice as the filters."
                    ),
                },
                {
                    "title": _("Export the slice"),
                    "desc": _(
                        "PDF and XLSX contain every order in the current slice, not only the visible page. The gear icon hides, reorders, and pins columns."
                    ),
                },
            ],
            "host_boundary": _(
                "Reads filters, search, and page from the request, filters the orders once, and computes totals, chart series, facet counts, and export rows from that slice."
            ),
            "spec_boundary": _(
                "Declares the filter bar, KPI cards, charts, table columns, pagination, and layout; renders them and re-renders the spec through HTMX when the URL state changes."
            ),
        },
    )


def _showcase(spec: GridViewSpec, rows: object, copy: dict[str, object]) -> dict[str, object]:
    """Context for demo/info.html: one spec, its rows, and the page texts."""
    return {"spec": spec, "spec_wire": _spec_wire(spec), "rows": rows, **copy}


def _table_context(request: HttpRequest) -> dict[str, object]:
    page = load_simple_table_page(request)
    return _showcase(page.spec, page.rows, simple_table_page_copy())


def simple_table(request: HttpRequest) -> HttpResponse:
    return render(request, "demo/tables_showcase.html", _table_context(request))


def simple_table_fragment(request: HttpRequest) -> HttpResponse:
    return render(request, "demo/spec_fragment.html", _table_context(request))


def formatters(request: HttpRequest) -> HttpResponse:
    spec, rows = build_formatter_showcase()
    return render(request, "demo/tables_showcase.html", _showcase(spec, rows, formatters_page_copy()))


def ag_grid(request: HttpRequest) -> HttpResponse:
    spec, rows = load_ag_grid_page(request)
    return render(request, "demo/tables_showcase.html", _showcase(spec, rows, ag_grid_page_copy()))


def ag_grid_rows(request: HttpRequest) -> JsonResponse:
    payload = load_ag_grid_rows(request)
    if payload is None:
        return JsonResponse({"error": "Unknown dictionary field"}, status=400)
    return JsonResponse(payload)


def collections_showcase(request: HttpRequest) -> HttpResponse:
    if "reset" in request.GET:
        response = redirect("demo_collections")
        reset_assignment(response)
        return response
    spec = load_collections_page(request)
    return render(request, "demo/collections.html", _showcase(spec, (), collections_page_copy()))


def collections_products_rows(request: HttpRequest) -> JsonResponse:
    return JsonResponse(load_collection_rows(request))


@require_POST
def collections_products_assign(request: HttpRequest) -> JsonResponse:
    try:
        body = json.loads(request.body)
    except ValueError:
        return JsonResponse({"ok": False, "error": "JSON body required"}, status=400)
    if not isinstance(body, dict):
        return JsonResponse({"ok": False, "error": "JSON object required"}, status=400)
    try:
        assignment = assign_products(request, body.get("product_ids"), body.get("collection_id"))
    except AssignmentError as exc:
        return JsonResponse({"ok": False, "error": str(exc)}, status=400)
    response = JsonResponse(
        {
            "ok": True,
            "updated": len(body["product_ids"]),
            "counts": {target: list(assignment.values()).count(target) for target in set(assignment.values())},
        }
    )
    save_assignment(response, request, assignment)
    return response


def filters(request: HttpRequest) -> HttpResponse:
    page = load_filter_lab_page(request)
    if request.headers.get("HX-Request") and not request.headers.get("HX-History-Restore-Request"):
        # A filter change re-requests this URL and swaps only the spec.
        return render(request, "demo/spec_fragment.html", {"spec": page.spec, "rows": page.rows})
    return render(
        request,
        "demo/analytics.html",
        {
            "spec": page.spec,
            "spec_wire": _spec_wire(page.spec),
            "rows": page.rows,
            "contract": page.source,
            "badge": _("Showcase · HTMX"),
            "page_title": _("Faceted filters"),
            "page_subtitle": _(
                "Four multiselect filters over the 400 most recent orders; every option shows how many orders it would match."
            ),
            "highlights": [
                {
                    "title": _("Watch the counts move"),
                    "desc": _(
                        "Tick a region, then open Status, Category, or Channel: their counts now describe that region only, and options with no orders are disabled."
                    ),
                },
                {
                    "title": _("Widen the same filter"),
                    "desc": _(
                        "Reopen Region: its own counts are unchanged, because a filter is counted with every other filter applied but not itself."
                    ),
                },
                {
                    "title": _("No page reload"),
                    "desc": _(
                        "Changes are sent after a short pause and only the spec is swapped: filter bar, summary cards, and table. The URL keeps the selection, so it can be shared."
                    ),
                },
            ],
            "host_boundary": _(
                "Reads the selected values from the URL, filters the orders, counts each option against the other filters, and computes the summary cards."
            ),
            "spec_boundary": _(
                "Renders the multiselect menus with counts and disabled options, debounces changes, requests the page through HTMX, and swaps the re-rendered spec."
            ),
        },
    )


def filters_fragment(request: HttpRequest) -> HttpResponse:
    page = load_filter_lab_page(request)
    return render(request, "demo/spec_fragment.html", {"spec": page.spec, "rows": page.rows})


def workflows(request: HttpRequest) -> HttpResponse:
    if "reset" in request.GET:
        response = redirect("demo_workflows")
        reset_workflow_state(response)
        return response
    spec, rows = load_workflow_page(request)
    context = _showcase(spec, rows, workflows_page_copy())
    return render(request, "demo/workflows.html", context)


@require_POST
def sample_edit(request: HttpRequest, order_id: int) -> HttpResponse:
    try:
        payload = json.loads(request.body)
    except ValueError:
        return JsonResponse({"status": "error", "detail": "JSON body required"}, status=400)
    if not isinstance(payload, dict):
        return JsonResponse({"status": "error", "detail": "JSON object required"}, status=400)
    try:
        statuses = change_order_status(request, order_id, payload.get("status"))
    except StatusChangeError as exc:
        return JsonResponse({"status": "error", "detail": str(exc)}, status=400)
    response = JsonResponse({"status": "ok", "id": order_id, "status_value": statuses[order_id]})
    save_workflow_state(response, request, statuses)
    return response


def editing(request: HttpRequest) -> HttpResponse:
    if "reset" in request.GET:
        response = redirect("demo_editing")
        reset_editing_state(response)
        return response
    spec = load_editing_page(request)
    return render(request, "demo/editing.html", _showcase(spec, (), editing_page_copy()))


def editing_grid_rows(request: HttpRequest) -> JsonResponse:
    return JsonResponse(grid_block(editing_rows(request, "editing_grid"), request.GET))


@require_POST
def editing_save(request: HttpRequest, row_id: str) -> HttpResponse:
    try:
        payload = json.loads(request.body)
    except ValueError:
        payload = None
    if not isinstance(payload, dict):
        return JsonResponse({"status": "error", "message": "JSON object required"}, status=400)
    try:
        row, changes = save_row(request, row_id, payload.get("values"))
    except EditError as exc:
        return JsonResponse({"status": "error", "message": str(exc)}, status=400)
    response = JsonResponse({"status": "ok", "row": row})
    save_editing_state(response, request, changes)
    return response


def composition(request: HttpRequest) -> HttpResponse:
    spec = build_composition_spec()
    return render(
        request,
        "demo/analytics.html",
        {
            "spec": spec,
            "spec_wire": _spec_wire(spec),
            "rows": (),
            "contract": composition_source(),
            "badge": _("Showcase"),
            "page_title": _("Tabs & split layouts"),
            "page_subtitle": _(
                "One spec with three tab panes; the layout tree decides which blocks sit in which pane and which share a row."
            ),
            "highlights": [
                {
                    "title": _("Switch tabs"),
                    "desc": _(
                        "Overview stacks KPI cards above two charts, Tables puts two worklists side by side, Split pairs a table with a chart. All three panes are rendered once; switching makes no request."
                    ),
                },
                {
                    "title": _("Filter the Split table"),
                    "desc": _(
                        "On the Split tab, click the filter icon in the Orders header and type >400. The chart beside the table, and both charts on Overview, redraw from the rows that remain."
                    ),
                },
                {
                    "title": _("Narrow the window"),
                    "desc": _("Below tablet width every split row stacks into a single column."),
                },
            ],
            "host_boundary": _(
                "Aggregates orders by category, picks the newest orders and the products at or below their reorder level, and formats the KPI totals."
            ),
            "spec_boundary": _(
                "Declares tabs, the nested area tree, and each block's placement; renders the panes and switches them in the browser."
            ),
        },
    )


def product_catalog(request: HttpRequest) -> HttpResponse:
    spec, rows = build_product_catalog_spec(request)
    context = _showcase(spec, rows, product_catalog_page_copy())
    return render(
        request,
        "demo/product_catalog.html",
        {
            **context,
            "select_action": SELECT_ACTION,
            "selected_id": rows[0]["id"],
            "details_url": reverse("demo_product_tree_details", kwargs={"item_id": "__id__"}),
        },
    )


def product_tree(request: HttpRequest) -> HttpResponse:
    if "reset" in request.GET:
        response = redirect("demo_product_tree")
        reset_product_tree_state(response)
        return response
    spec = build_product_tree_spec(request)
    return render(request, "demo/product_tree.html", _showcase(spec, (), product_tree_page_copy()))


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


def _wire_result_html(request: HttpRequest, text: str) -> str:
    """Decode, validate, and render one wire document as the result fragment."""
    result = schema_playground.process_wire_json(text)
    context = {"result": result, "diagnostics": result.diagnostics}
    try:
        return render_to_string("demo/_schema_result.html", context, request=request)
    except Exception as exc:  # noqa: BLE001 - a visitor's document must never produce a 500
        failed = schema_playground.WireResult(
            diagnostics=(
                GridViewDiagnostic(severity="error", code="RENDER_ERROR", message=f"{type(exc).__name__}: {exc}"),
            ),
            stage="render",
        )
        return render_to_string(
            "demo/_schema_result.html", {"result": failed, "diagnostics": failed.diagnostics}, request=request
        )


def schema_renderer(request: HttpRequest) -> HttpResponse:
    sample = schema_playground.sample_json()
    return render(
        request,
        "demo/schema_renderer.html",
        {
            "wire_json": sample,
            "result_html": _wire_result_html(request, sample),
            "samples": {
                "valid": sample,
                "broken": schema_playground.broken_reference_json(),
                "malformed": schema_playground.malformed_json(),
            },
        },
    )


@require_POST
def schema_render(request: HttpRequest) -> HttpResponse:
    """Playground endpoint: returns diagnostics and the rendered fragment, never an error page."""
    return HttpResponse(_wire_result_html(request, request.POST.get("wire", "")))


_MCP_TOOLS = (
    (
        "gridview_catalog",
        "",
        _(
            "Block types, area types, registries and rules, plus the host contract: backends, the GridViewHost protocol, and the HTTP routes."
        ),
    ),
    (
        "gridview_schema",
        'target="GridViewSpec"',
        _("The JSON Schema of the whole spec or of one named definition, such as GridViewTable."),
    ),
    (
        "gridview_examples",
        "case",
        _("A ready-made valid spec for a named case, to start from instead of a blank page."),
    ),
    (
        "gridview_validate",
        "spec",
        _("Checks a wire document and returns diagnostics with a code, a path, and a message."),
    ),
    ("gridview_normalize", "spec, policy=None", _("Fills in defaults and puts fields in a stable order.")),
    ("gridview_a2ui_catalog", "", _("The catalog of the A2UI projection: what a patch may address.")),
    (
        "gridview_apply_patch",
        "spec, patch",
        _("Applies a list of patch operations to a spec; if any operation is invalid, nothing is applied."),
    ),
)


def mcp_server(request: HttpRequest) -> HttpResponse:
    from grid_view_spec.mcp.envelope import GridViewMcpPolicy
    from grid_view_spec.mcp.examples import FIXTURE_CASE_IDS
    from grid_view_spec.mcp.validate import run_validate

    # A real call of the gridview_validate implementation on the broken sample from the playground.
    document = json.loads(schema_playground.broken_reference_json())
    envelope = dict(run_validate(document, policy=GridViewMcpPolicy()))
    envelope["data"] = {"spec": "(the submitted document, echoed back)"}  # shortened for display
    return render(
        request,
        "demo/mcp.html",
        {
            "tools": _MCP_TOOLS,
            "example_cases": FIXTURE_CASE_IDS,
            "validate_envelope": json.dumps(envelope, indent=2),
        },
    )


def integration(request: HttpRequest) -> HttpResponse:
    return redirect("demo_install")


def install(request: HttpRequest) -> HttpResponse:
    return render(request, "demo/install.html")
