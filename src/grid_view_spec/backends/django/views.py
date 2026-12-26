"""Django HTTP views wired through :class:`DjangoGridViewHost`."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from functools import wraps
from typing import Concatenate, ParamSpec, TypeVar

from django.http import HttpRequest, HttpResponse, HttpResponseBase, JsonResponse
from django.views.decorators.http import require_http_methods
from grid_view_spec.backends.django.conf import GUARD, function_setting, pdf_engine, xlsx_engine
from grid_view_spec.backends.django.export import DjangoExportContext
from grid_view_spec.backends.django.host import DjangoGridViewHost
from grid_view_spec.backends.django.lazy import resolve_lazy_block
from grid_view_spec.backends.django.throttle import count_export
from grid_view_spec.backends.fragment.html import render_block_fragment
from grid_view_spec.hosts.base import (
    ROUTE_EXPORT_PDF,
    ROUTE_EXPORT_XLSX,
    ROUTE_FILTER_DICTIONARY,
    ROUTE_GRID_PREFS,
    ROUTE_LAZY,
    require_sync_result,
)
from grid_view_spec.hosts.export import render_pdf_document, require_library, xlsx_file
from grid_view_spec.hosts.guard import NO_GUARD, RouteAccess
from grid_view_spec.hosts.preferences import MAX_BODY_BYTES, save_preferences
from grid_view_spec.hosts.responses import PACKAGE_ERRORS, PRIVATE_HEADERS, error_answer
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


P = ParamSpec("P")
ResponseT = TypeVar("ResponseT", bound=HttpResponseBase)

_access = RouteAccess(
    f"Set {GUARD} to the import path of a function that gets the request and returns "
    "True, or to 'grid_view_spec.hosts.guard.allow_all' to open them to everyone."
)


def _private(response: ResponseT) -> ResponseT:
    for name, value in PRIVATE_HEADERS.items():
        response.headers[name] = value
    return response


def _package_route(
    route: str, method: str = "GET"
) -> Callable[
    [Callable[Concatenate[HttpRequest, P], ResponseT]],
    Callable[Concatenate[HttpRequest, P], ResponseT | HttpResponse],
]:
    """Method, guard, errors, and headers of a package view, also in a project's own URL list."""

    def decorate(
        view: Callable[Concatenate[HttpRequest, P], ResponseT],
    ) -> Callable[Concatenate[HttpRequest, P], ResponseT | HttpResponse]:
        @require_http_methods([method])
        @wraps(view)
        def answer(
            request: HttpRequest, /, *args: P.args, **kwargs: P.kwargs
        ) -> ResponseT | HttpResponse:
            try:
                guard = function_setting(GUARD)
                verdict = NO_GUARD if guard is None else guard(request)
                if isinstance(verdict, HttpResponse):
                    return _private(verdict)
                _access.check(route, require_sync_result(verdict, GUARD))
                return _private(view(request, *args, **kwargs))
            except PACKAGE_ERRORS as exc:
                status, text = error_answer(exc)
                return _private(
                    HttpResponse(text, status=status, content_type="text/plain; charset=utf-8")
                )

        return answer

    return decorate


def django_host(
    request: HttpRequest,
    *,
    config: GridViewHostConfig | None = None,
) -> DjangoGridViewHost:
    return DjangoGridViewHost(request, config=config)


@_package_route(ROUTE_GRID_PREFS, "POST")
def save_grid_prefs(request: HttpRequest) -> JsonResponse:
    # request.body would apply the upload limit of the project instead of the package's.
    status, answer = save_preferences(django_host(request), request.read(MAX_BODY_BYTES + 1))
    return JsonResponse(answer, status=status)


def render_lazy_block_response(
    request: HttpRequest,
    spec: GridViewSpec,
    rows: Sequence[RowDict],
    block_id: str,
    *,
    host: DjangoGridViewHost | None = None,
) -> HttpResponse:
    """Render one block as HTMX partial HTML, for a view that has its own access rules."""
    host = host or django_host(request)
    ctx = build_render_context(spec, rows, host=host)
    export_ctx = DjangoExportContext.from_request(request, table_id=block_id)
    html = render_block_fragment(ctx, block_id, host=host, export_ctx=export_ctx)
    return HttpResponse(html, headers=PRIVATE_HEADERS)


@_package_route(ROUTE_LAZY)
def load_lazy_block(
    request: HttpRequest,
    *,
    host: DjangoGridViewHost | None = None,
) -> HttpResponse:
    """HTMX lazy endpoint backed by :func:`register_lazy_page_loader`."""
    host = host or django_host(request)
    spec, rows, block_id = resolve_lazy_block(host, request)
    return render_lazy_block_response(request, spec, rows, block_id, host=host)


@_package_route(ROUTE_EXPORT_PDF)
def export_pdf(
    request: HttpRequest,
    *,
    host: DjangoGridViewHost | None = None,
) -> HttpResponse:
    from grid_view_spec.backends.django.pdf_response import pdf_response_from_html
    from grid_view_spec.export.pdf.backends import get_pdf_backend
    from grid_view_spec.export.registry import get_pdf_export

    host = host or django_host(request)
    ctx = DjangoExportContext.from_request(request)
    entry = get_pdf_export(ctx.builder_key())
    get_pdf_backend(pdf_engine())  # an unknown engine fails before the builder runs
    require_library(pdf_engine())
    count_export(request, host.current_subject_id(), "pdf", ctx.builder_key())
    html, filename = render_pdf_document(host, ctx, entry)
    return pdf_response_from_html(html, filename, url_fetcher=entry.url_fetcher)


@_package_route(ROUTE_EXPORT_XLSX)
def export_xlsx(
    request: HttpRequest,
    *,
    host: DjangoGridViewHost | None = None,
) -> HttpResponse:
    from grid_view_spec.backends.django.pdf_response import export_file_response
    from grid_view_spec.export.registry import get_xlsx_export
    from grid_view_spec.export.xlsx import get_xlsx_backend

    host = host or django_host(request)
    ctx = DjangoExportContext.from_request(request)
    entry = get_xlsx_export(ctx.builder_key())
    engine = xlsx_engine()
    get_xlsx_backend(engine)
    require_library(engine)
    count_export(request, host.current_subject_id(), "xlsx", ctx.builder_key())
    file = xlsx_file(host, ctx, entry, engine=engine)
    return export_file_response(file, disposition="attachment")


@_package_route(ROUTE_FILTER_DICTIONARY)
def column_filter_dictionary(req: HttpRequest) -> JsonResponse:
    """Faceted distinct values + counts for one column/facet (AG-Grid set filter).

    ``GET /grid/filter-dictionary/?grid=<grid_id>&field=<field>`` plus the current
    filter/search query params. Values reflect every active filter + search except
    the column's own (exclude-own). Returns ``{values:[{value,count}]}``. The facet source of
    the grid must declare the field.
    """
    from grid_view_spec.backends.django.facets import queryset_value_counts
    from grid_view_spec.search.facet_registry import dictionary_values

    grid, field = req.GET.get("grid", ""), req.GET.get("field", "")
    values = dictionary_values(grid, field, req, count_queryset=queryset_value_counts)
    return JsonResponse({"values": values})
