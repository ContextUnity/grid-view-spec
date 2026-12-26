"""Export, lazy-block, filter-dictionary, and preference routes of one ``GridView``."""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass, replace
from typing import TypeVar

from grid_view_spec.backends.starlette.host import ROUTE_PATHS, RequestHost, call_host
from grid_view_spec.export.context import ExportContextLike
from grid_view_spec.export.registry import (
    GridViewExportJob,
    PdfExportEntry,
    XlsxExportEntry,
    get_pdf_export,
    get_xlsx_export,
)
from grid_view_spec.hosts.base import (
    ROUTE_EXPORT_PDF,
    ROUTE_EXPORT_XLSX,
    ROUTE_FILTER_DICTIONARY,
    ROUTE_GRID_PREFS,
    ROUTE_LAZY,
)
from grid_view_spec.hosts.export import (
    ExportFile,
    RequestExportContext,
    content_disposition,
    pdf_file,
    render_pdf_document,
    require_library,
    xlsx_file,
)
from grid_view_spec.hosts.guard import NO_GUARD, RouteAccess
from grid_view_spec.hosts.lazy import (
    LazyRequestError,
    requested_lazy_page_loader,
    select_lazy_block,
)
from grid_view_spec.hosts.preferences import SAVED, PreferenceSave, read_preference_save
from grid_view_spec.hosts.responses import PACKAGE_ERRORS, PRIVATE_HEADERS, error_answer
from grid_view_spec.search.facet_registry import dictionary_values
from grid_view_spec.types.host import GridViewHost
from grid_view_spec.types.json import RowDict
from grid_view_spec.types.spec import GridViewSpec
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import Headers
from starlette.exceptions import HTTPException
from starlette.requests import Request
from starlette.responses import JSONResponse, PlainTextResponse, Response
from starlette.routing import Route

EntryT = TypeVar("EntryT", PdfExportEntry, XlsxExportEntry)
Guard = Callable[[Request], bool | Response | Awaitable[bool | Response]]
Handler = Callable[[Request], Awaitable[Response]]

_MAX_PREFERENCES_BYTES = 2_621_440  # Django's default DATA_UPLOAD_MAX_MEMORY_SIZE


@dataclass(frozen=True, slots=True)
class StarletteExportContext(RequestExportContext[Request]):
    """Export context with the originating request: ``ctx.request.query_params.getlist(...)``."""

    @classmethod
    def from_request(cls, request: Request, *, table_id: str = "") -> StarletteExportContext:
        query = request.query_params
        params = {name: query.getlist(name) for name in query}
        return cls.from_params(request, params, table_id=table_id)


def _is_same_origin(headers: Headers) -> bool:
    """Browsers name the origin of a POST; a client that sends neither header is not a browser."""
    site = headers.get("sec-fetch-site")
    if site is not None:  # stays right behind a proxy that rewrites Host
        return site in ("same-origin", "none")
    origin = headers.get("origin")
    if origin is None:
        return True
    scheme, _, authority = origin.lower().partition("://")
    default_port = {"http": ":80", "https": ":443"}.get(scheme, "")
    host = headers.get("host", "").lower().removesuffix(default_port)
    return bool(authority) and authority == host


def _preferences_error(status: int, message: str) -> Response:
    return JSONResponse({"status": "error", "message": message}, status_code=status)


async def _filter_dictionary(request: Request) -> Response:
    grid_id, field = (request.query_params.get(name, "") for name in ("grid", "field"))
    values = await run_in_threadpool(dictionary_values, grid_id, field, request)
    return JSONResponse({"values": values})


def service_routes(
    prefix: str,
    *,
    guard: Guard | None,
    open_host: Callable[[Request], RequestHost],
    fragment: Callable[[RequestHost, GridViewSpec, Sequence[RowDict], str], Response],
) -> list[Route]:
    """Build the data routes under ``prefix``; ``guard`` decides before any other host function."""

    async def export(
        request: Request,
        find_entry: Callable[[str], EntryT],
        write: Callable[[GridViewHost, StarletteExportContext, EntryT], ExportFile],
        *,
        engine: str,
        disposition: str,
    ) -> Response:
        ctx = StarletteExportContext.from_request(request)
        entry = find_entry(ctx.builder_key())
        require_library(engine)
        host = open_host(request)
        await host.load()
        job = await call_host(entry.builder, host, ctx)

        def built(_host: GridViewHost, _ctx: ExportContextLike) -> GridViewExportJob:
            return job

        file = await run_in_threadpool(write, host, ctx, replace(entry, builder=built))
        headers = {"content-disposition": content_disposition(disposition, file.filename)}
        return Response(file.content, media_type=file.content_type, headers=headers)

    async def export_pdf(request: Request) -> Response:
        return await export(
            request,
            get_pdf_export,
            lambda host, ctx, entry: pdf_file(
                *render_pdf_document(host, ctx, entry),
                backend="weasyprint",
                url_fetcher=entry.url_fetcher,
            ),
            engine="weasyprint",
            disposition="inline",
        )

    async def export_xlsx(request: Request) -> Response:
        return await export(
            request,
            get_xlsx_export,
            lambda host, ctx, entry: xlsx_file(host, ctx, entry, engine="xlsxwriter"),
            engine="xlsxwriter",
            disposition="attachment",
        )

    async def lazy(request: Request) -> Response:
        query = request.query_params
        loader = requested_lazy_page_loader(query.get("page", ""))
        host = open_host(request)
        await host.load()
        try:
            page = await call_host(loader, host, request)
        except ValueError as exc:
            raise LazyRequestError(str(exc)) from exc
        return fragment(host, *select_lazy_block(page, query.get("block_id", "")))

    async def preferences(request: Request) -> Response:
        if not _is_same_origin(request.headers):
            return _preferences_error(403, "Cross-origin request refused")
        body = bytearray()
        async for chunk in request.stream():
            body += chunk
            if len(body) > _MAX_PREFERENCES_BYTES:
                return _preferences_error(413, "Request body is too large")
        host = open_host(request)
        await host.load()
        store = host.settings.preferences
        save = read_preference_save(host.current_subject_id(), bytes(body))
        if store is not None and isinstance(save, PreferenceSave):
            stored = await call_host(store.get, save.subject_id, save.grid_id)
            await call_host(store.save, save.subject_id, save.grid_id, save.merged(stored))
            save = SAVED
        assert not isinstance(save, PreferenceSave)  # without a store there is no user
        return JSONResponse(save[1], status_code=save[0])

    access = RouteAccess(
        f"Pass guard=... to the GridView at {prefix}, or guard=allow_all from "
        "grid_view_spec.hosts.guard to open them to everyone."
    )

    def route(name: str, handler: Handler, method: str = "GET") -> Route:
        async def answer(request: Request) -> Response:
            verdict: object = NO_GUARD if guard is None else await call_host(guard, request)
            if isinstance(verdict, Response):
                return verdict
            access.check(name, verdict)
            return await handler(request)

        async def endpoint(request: Request) -> Response:
            if request.method != method:  # Starlette adds HEAD to GET routes; Django refuses it
                raise HTTPException(405, headers={"allow": method})
            try:
                response = await answer(request)
            except PACKAGE_ERRORS as exc:
                status, text = error_answer(exc)
                response = PlainTextResponse(text, status)
            response.headers.update(PRIVATE_HEADERS)
            return response

        path = prefix + ROUTE_PATHS[name]
        return Route(path, endpoint, methods=[method], name=f"grid_view_spec:{name}")

    return [
        route(ROUTE_EXPORT_PDF, export_pdf),
        route(ROUTE_EXPORT_XLSX, export_xlsx),
        route(ROUTE_LAZY, lazy),
        route(ROUTE_FILTER_DICTIONARY, _filter_dictionary),
        route(ROUTE_GRID_PREFS, preferences, "POST"),
    ]
