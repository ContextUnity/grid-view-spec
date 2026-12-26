"""Django HTTP views wired through :class:`DjangoGridViewHost`."""

from __future__ import annotations

from collections.abc import Sequence

from django.http import HttpRequest, HttpResponse, JsonResponse
from django.views.decorators.http import require_GET, require_POST
from grid_view_spec.backends.django.export import DjangoExportContext
from grid_view_spec.backends.django.host import DjangoGridViewHost
from grid_view_spec.backends.django.lazy import LazyPageLoaderNotFoundError, resolve_lazy_block
from grid_view_spec.backends.django.throttle import export_throttle
from grid_view_spec.backends.fragment.html import render_block_fragment
from grid_view_spec.hosts.export import render_pdf_document, xlsx_file
from grid_view_spec.hosts.preferences import save_preferences
from grid_view_spec.render.spec_renderer import build_render_context
from grid_view_spec.types.host import GridViewHostConfig
from grid_view_spec.types.json import RowDict
from grid_view_spec.types.spec import GridViewSpec

__all__ = [
    "column_filter_dictionary",
    "django_host",
    "export_pdf",
    "export_xlsx",
    "load_lazy_block",
    "render_lazy_block_response",
    "save_grid_prefs",
]


def django_host(
    request: HttpRequest,
    *,
    config: GridViewHostConfig | None = None,
) -> DjangoGridViewHost:
    return DjangoGridViewHost(request, config=config)


@require_POST
def save_grid_prefs(request: HttpRequest) -> JsonResponse:
    status, answer = save_preferences(django_host(request), request.body)
    return JsonResponse(answer, status=status)


def render_lazy_block_response(
    request: HttpRequest,
    spec: GridViewSpec,
    rows: Sequence[RowDict],
    block_id: str,
    *,
    host: DjangoGridViewHost | None = None,
) -> HttpResponse:
    """Render one block as HTMX partial HTML."""
    host = host or django_host(request)
    ctx = build_render_context(spec, rows, host=host)
    export_ctx = DjangoExportContext.from_request(request, table_id=block_id)
    html = render_block_fragment(ctx, block_id, host=host, export_ctx=export_ctx)
    return HttpResponse(html)


@require_GET
def load_lazy_block(
    request: HttpRequest,
    *,
    host: DjangoGridViewHost | None = None,
) -> HttpResponse:
    """HTMX lazy endpoint backed by :func:`register_lazy_page_loader`."""
    from django.http import Http404

    host = host or django_host(request)
    try:
        spec, rows, block_id = resolve_lazy_block(host, request)
    except LazyPageLoaderNotFoundError as exc:
        raise Http404(str(exc)) from exc
    except ValueError as exc:
        return HttpResponse(str(exc), status=400, content_type="text/plain; charset=utf-8")
    return render_lazy_block_response(request, spec, rows, block_id, host=host)


@require_GET
@export_throttle(
    key_fn=lambda request: (
        f"export:{getattr(request.user, 'pk', 'anon')}:{request.GET.get('builder', '')}"
    ),
)
def export_pdf(
    request: HttpRequest,
    *,
    host: DjangoGridViewHost | None = None,
) -> HttpResponse:
    from django.http import Http404
    from grid_view_spec.backends.django.pdf_response import pdf_engine, pdf_response_from_html
    from grid_view_spec.export.pdf.backends import get_pdf_backend
    from grid_view_spec.export.registry import (
        ExportBuilderNotFoundError,
        ExportTableNotFoundError,
        get_pdf_export,
    )

    host = host or django_host(request)
    ctx = DjangoExportContext.from_request(request)
    try:
        entry = get_pdf_export(ctx.builder_key())
    except ExportBuilderNotFoundError as exc:
        raise Http404(str(exc)) from exc
    get_pdf_backend(pdf_engine())  # an unknown engine fails before the builder runs
    try:
        html, filename = render_pdf_document(host, ctx, entry)
    except ExportTableNotFoundError as exc:
        return HttpResponse(str(exc), status=400, content_type="text/plain; charset=utf-8")
    return pdf_response_from_html(html, filename, url_fetcher=entry.url_fetcher)


@require_GET
@export_throttle(
    key_fn=lambda request: (
        f"export_xlsx:{getattr(request.user, 'pk', 'anon')}:{request.GET.get('builder', '')}"
    ),
)
def export_xlsx(
    request: HttpRequest,
    *,
    host: DjangoGridViewHost | None = None,
) -> HttpResponse:
    from django.conf import settings
    from django.http import Http404
    from grid_view_spec.backends.django.pdf_response import export_file_response
    from grid_view_spec.export.registry import (
        ExportBuilderNotFoundError,
        ExportTableNotFoundError,
        get_xlsx_export,
    )

    host = host or django_host(request)
    ctx = DjangoExportContext.from_request(request)
    try:
        entry = get_xlsx_export(ctx.builder_key())
    except ExportBuilderNotFoundError as exc:
        raise Http404(str(exc)) from exc
    engine = str(getattr(settings, "GRID_VIEW_XLSX_ENGINE", "xlsxwriter"))
    try:
        file = xlsx_file(host, ctx, entry, engine=engine)
    except ExportTableNotFoundError as exc:
        return HttpResponse(str(exc), status=400, content_type="text/plain; charset=utf-8")
    return export_file_response(file, disposition="attachment")


@require_GET
def column_filter_dictionary(req: HttpRequest) -> JsonResponse:
    """Faceted distinct values + counts for one column/facet (AG-Grid set filter).

    ``GET /grid/filter-dictionary/?grid=<grid_id>&field=<field>`` plus the current
    filter/search query params. Values reflect every active filter + search except
    the column's own (exclude-own). Returns ``{values:[{value,count}]}``.
    """
    from grid_view_spec.backends.django.facets import queryset_value_counts
    from grid_view_spec.search.facet_registry import dictionary_values

    grid = req.GET.get("grid") or req.GET.get("grid_id") or ""
    field = req.GET.get("field") or ""
    values = dictionary_values(grid, field, req, count_queryset=queryset_value_counts)
    return JsonResponse({"values": values})


save_grid_settings = save_grid_prefs
