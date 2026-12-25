"""``GridView(app)``: pages, fragments, bundles, and Jinja2 functions for Starlette and FastAPI."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from contextvars import copy_context
from dataclasses import dataclass, field
from functools import partial
from typing import TypeGuard
from urllib.parse import quote

from jinja2 import Environment, PackageLoader, pass_context
from jinja2.runtime import Context
from markupsafe import Markup

from grid_view_spec.backends.fragment.html import render_block_fragment
from grid_view_spec.backends.jinja2.renderer import render_html
from grid_view_spec.backends.starlette.static import grid_static_mount
from grid_view_spec.hosts.assets import (
    DEFAULT_ECHARTS_URL,
    AgGridUrls,
    AssetTagPlan,
    grid_view_asset_version,
    required_bundles,
)
from grid_view_spec.hosts.base import (
    ROUTE_EXPORT_PDF,
    ROUTE_EXPORT_XLSX,
    ROUTE_GRID_PREFS,
    ROUTE_LAZY,
    require_sync_result,
)
from grid_view_spec.hosts.export import RequestExportContext
from grid_view_spec.hosts.i18n import shipped_text
from grid_view_spec.hosts.memory import InMemoryHost
from grid_view_spec.i18n import get_js_i18n_catalog_json
from grid_view_spec.render.spec_renderer import build_render_context
from grid_view_spec.types.content import GridViewTemplate
from grid_view_spec.types.host import GridViewHostConfig, append_query
from grid_view_spec.types.json import RowDict
from grid_view_spec.types.spec import GridViewSpec
from grid_view_spec.types.wire import is_object_dict
from grid_view_spec.validate.refs import build_block_index, iter_all_blocks
from starlette.applications import Starlette
from starlette.concurrency import run_in_threadpool
from starlette.middleware import Middleware
from starlette.requests import Request
from starlette.responses import HTMLResponse
from starlette.types import ASGIApp, Receive, Scope, Send

_SCOPE_KEY = "grid_view_spec"
# The paths of backends/django/urls.py under its default prefix.
_ROUTE_PATHS = {
    ROUTE_EXPORT_PDF: "/export/pdf/",
    ROUTE_EXPORT_XLSX: "/export/xlsx/",
    ROUTE_GRID_PREFS: "/preferences/",
    ROUTE_LAZY: "/lazy/",
}
_ASSET_TEMPLATES = Environment(
    loader=PackageLoader("grid_view_spec", "templates/grid_view/assets"), autoescape=True
)
_DOCUMENT = Markup("""<!DOCTYPE html>
<html lang="{language}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
{css}
</head>
<body>
{body}
{js}
</body>
</html>
""")


@dataclass(slots=True)
class _Entry:
    """One request inside the app of one :class:`GridView`; ``outer`` is the parent app's entry."""

    grid: GridView
    root_path: str
    outer: _Entry | None
    emitted: set[str] = field(default_factory=set[str])


class _EntryMiddleware:
    """Record the app's own ``root_path``: mounts inside the app extend it later."""

    def __init__(self, app: ASGIApp, grid: GridView) -> None:
        self._app = app
        self._grid = grid

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http":
            scope[_SCOPE_KEY] = _Entry(
                self._grid, scope.get("root_path", ""), _innermost_entry(scope)
            )
        await self._app(scope, receive, send)


def _innermost_entry(scope: Scope) -> _Entry | None:
    entry: object = scope.get(_SCOPE_KEY)
    return entry if isinstance(entry, _Entry) else None


class _RenderedResponse(HTMLResponse):
    """HTML that is rendered in the thread pool when the response is sent.

    The context variables are those of the call that created the response.
    """

    def __init__(self, render: Callable[[], str]) -> None:
        super().__init__()
        self._render = partial(copy_context().run, render)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        self.body = self.render(await run_in_threadpool(self._render))
        self.headers["content-length"] = str(len(self.body))
        await super().__call__(scope, receive, send)


def _text_result(result: object, source: str) -> str:
    """Return the text of a host callback; any other result would be shown on the page."""
    text = require_sync_result(result, source)
    if not isinstance(text, str):
        raise TypeError(f"{source} must return a string, not {type(text).__name__}")
    return text


class _GridViewRequestHost(InMemoryHost):
    """Host of one request: path-only URLs, the app's templates, and translated labels.

    No preference store is configured, so the request has no subject and no saved preferences.
    """

    def __init__(self, request: Request, entry: _Entry) -> None:
        super().__init__(
            config=entry.grid.config, filter_state=dict(request.query_params), subject_id=None
        )
        self.request = request
        self.entry = entry

    def translate(self, key: str, /) -> str:
        translate = self.entry.grid.translate
        text = ""
        if translate is not None:
            text = _text_result(translate(self.request, key), "GridView translate")
        return text if text and text != key else shipped_text(self.config.default_locale, key)

    def script_nonce(self) -> str:
        csp_nonce = self.entry.grid.csp_nonce
        if csp_nonce is None:
            return ""
        nonce = _text_result(csp_nonce(self.request), "GridView csp_nonce")
        if not nonce.strip():
            raise ValueError("GridView csp_nonce returned an empty nonce")
        return nonce

    def path(self, path: str) -> str:
        # One leading slash: "//name" would be the address of another host.
        return "/" + quote(self.entry.root_path + path).lstrip("/")

    def url_for(self, route: str, /, **params: str) -> str:
        grid = self.entry.grid
        if route in _ROUTE_PATHS:
            return append_query(self.path(grid.prefix + _ROUTE_PATHS[route]), params)
        return self.path(str(grid.app.url_path_for(route, **params)))

    def template_exists(self, name: str, /) -> bool:
        try:
            self._jinja_env(name).get_template(name)
        except LookupError:  # TemplateNotFound is one
            return False
        return True

    def render_host_template(self, name: str, context: Mapping[str, object], /) -> str:
        template = self._jinja_env(name).get_template(name)
        # Bound to this host: the request may have entered a nested app with its own GridView.
        own = {
            "request": self.request,
            "grid_view": self.grid_view,
            "grid_view_assets": self.grid_view_assets,
        }
        # A NativeEnvironment returns Python values instead of text.
        return _text_result(template.render({**context, **own}), f"template {name!r}")

    def grid_view(self, spec: GridViewSpec, rows: Sequence[RowDict] = ()) -> Markup:
        _require_template_names(spec)
        return Markup(render_html(spec, rows, host=self))

    def grid_view_assets(self, part: str, *specs: GridViewSpec) -> Markup:
        return _asset_tags(self, part, specs, emitted=self.entry.emitted)

    def _jinja_env(self, name: str) -> Environment:
        env = self.entry.grid.jinja_env
        if env is None:
            raise LookupError(f"template {name!r} needs GridView(app, jinja_env=...)")
        return env


class GridView:
    """Serve GridViewSpec pages from one Starlette or FastAPI application.

    ``prefix`` holds everything that the package serves; the ``*_route`` names of ``config`` do not
    apply. ``jinja_env`` is the application's own environment: it renders template blocks that
    name a file, and gets the functions ``grid_view(spec, rows)`` and
    ``grid_view_assets("css" | "js", *specs)``. ``translate`` receives the request and a label
    key; a key that it returns unchanged shows the shipped text. ``csp_nonce`` returns the
    Content-Security-Policy nonce of the request, which every emitted script tag then carries.
    Both are synchronous and return a string; anything else, or an empty nonce, is an error.
    """

    def __init__(
        self,
        app: Starlette,
        *,
        prefix: str = "/grid",
        config: GridViewHostConfig | None = None,
        jinja_env: Environment | None = None,
        translate: Callable[[Request, str], str] | None = None,
        csp_nonce: Callable[[Request], str] | None = None,
    ) -> None:
        if not prefix.startswith("/") or not prefix.strip("/") or "{" in prefix:
            raise ValueError(f"GridView prefix must be a fixed path such as '/grid': {prefix!r}")
        if any(middleware.cls is _EntryMiddleware for middleware in app.user_middleware):
            raise RuntimeError("this application already has a GridView")
        if app.middleware_stack is not None:
            raise RuntimeError("GridView must be created before the application starts")
        self.app = app
        self.prefix = prefix.rstrip("/")
        self.config = config or GridViewHostConfig()
        self.jinja_env = jinja_env
        self.translate = translate
        self.csp_nonce = csp_nonce
        # Innermost, so that it sees a root_path that the application's own middleware sets.
        app.user_middleware.append(Middleware(_EntryMiddleware, grid=self))
        # First, so that a catch-all route of the application does not hide the bundles.
        app.router.routes.insert(
            0, grid_static_mount(path=f"{self.prefix}/static", name="grid_view_spec:static")
        )
        if jinja_env is not None:
            # Jinja2 types its globals as the built-in ones only.
            template_globals: object = jinja_env.globals
            assert is_object_dict(template_globals)
            template_globals.update(grid_view=_grid_view, grid_view_assets=_grid_view_assets)

    def page(
        self,
        request: Request,
        *,
        spec: GridViewSpec,
        rows: Sequence[RowDict] = (),
        title: str | None = None,
        language: str | None = None,
        template: str | None = None,
        context: Mapping[str, object] | None = None,
    ) -> HTMLResponse:
        """Return a complete HTML document; ``rows`` are loaded rows, not a callable.

        ``template`` names a page template of ``jinja_env`` to render instead of the built-in
        document. It gets ``spec``, ``rows``, ``title``, ``language``, and ``context``,
        which cannot replace ``request``, ``grid_view``, or ``grid_view_assets``.
        """
        if context is not None and template is None:
            raise ValueError("GridView.page context needs a template")
        host = self._host(request)
        names = {
            "language": language or self.config.default_locale,
            "title": spec.title or spec.id if title is None else title,
        }

        def render() -> str:
            if template is not None:
                host.entry.emitted.clear()  # a new document, also after one that failed
                page = {"spec": spec, "rows": rows, **names, **(context or {})}
                return host.render_host_template(template, page)
            return _DOCUMENT.format(
                **names,
                css=_asset_tags(host, "css", (spec,), emitted=set()),
                body=host.grid_view(spec, rows),
                js=_asset_tags(host, "js", (spec,), emitted=set()),
            )

        return _RenderedResponse(render)

    def fragment(
        self, request: Request, *, spec: GridViewSpec, rows: Sequence[RowDict] = (), block_id: str
    ) -> HTMLResponse:
        """Return the markup of one block for an HTMX swap."""
        if block_id not in build_block_index(spec):
            raise LookupError(f"unknown block_id: {block_id!r}")
        host = self._host(request)
        query = request.query_params
        export_ctx = RequestExportContext[Request].from_params(
            request, {name: query.getlist(name) for name in query}, table_id=block_id
        )

        def render() -> str:
            _require_template_names(spec)
            ctx = build_render_context(spec, rows, host=host)
            return render_block_fragment(ctx, block_id, host=host, export_ctx=export_ctx)

        return _RenderedResponse(render)

    def _host(self, request: Request) -> _GridViewRequestHost:
        entry = _innermost_entry(request.scope)
        while entry is not None and entry.grid is not self:
            entry = entry.outer
        if entry is None:
            raise RuntimeError("the request did not come through the application of this GridView")
        return _GridViewRequestHost(request, entry)


def _require_template_names(spec: GridViewSpec) -> None:
    """The package templates leave a file block without a name blank; here that is an error."""
    for block in iter_all_blocks(spec):
        if isinstance(block, GridViewTemplate) and block.mode == "file" and not block.template:
            raise ValueError(f"template block {block.id!r} names no template file")


def _asset_tags(
    host: _GridViewRequestHost, part: str, specs: Sequence[GridViewSpec], *, emitted: set[str]
) -> Markup:
    """Render the tags of ``part`` whose URLs are not in ``emitted``, and add them to it."""
    grid = host.entry.grid
    config = grid.config
    plan = AssetTagPlan(
        bundles=required_bundles(specs),
        static_url=lambda path: host.path(
            f"{grid.prefix}/static/{path.removeprefix('grid_view_spec/')}"
        ),
        echarts_url=config.echarts_cdn_url or DEFAULT_ECHARTS_URL,
        preferences_url=host.url_for(ROUTE_GRID_PREFS),
        ag_grid=AgGridUrls(script=config.ag_grid_cdn_url),
        version=grid_view_asset_version(),
    )
    context: dict[str, object] = {}
    if part == "css":
        sheets = [sheet for sheet in plan.stylesheets if sheet.url not in emitted]
        emitted.update(sheet.url for sheet in sheets)
        name = "css.html"
        context.update(include=bool(sheets), assets={"stylesheets": sheets})
    elif part == "js":
        scripts = [url for url in plan.scripts if url not in emitted]
        context.update(include_scripts=bool(scripts), nonce=host.script_nonce())
        if len(scripts) == len(plan.scripts):
            name = "js.html"
            context.update(assets=plan, grid_view_i18n_catalog=get_js_i18n_catalog_json(host))
        else:
            # The runtime is on the page already: add script tags only.
            name = "ag_grid_js.html"
            context.update(assets={"ag_grid_scripts": scripts})
        emitted.update(scripts)
    else:
        raise ValueError(f"grid_view_assets part must be 'css' or 'js': {part!r}")
    return Markup(_ASSET_TEMPLATES.get_template(name).render(context))


def _is_request(value: object) -> TypeGuard[Request]:
    return isinstance(value, Request)


def _template_host(context: Context) -> _GridViewRequestHost:
    request: object = context.get("request")
    entry = _innermost_entry(request.scope) if _is_request(request) else None
    if not _is_request(request) or entry is None:
        raise RuntimeError(
            "grid_view and grid_view_assets need the 'request' of a GridView application "
            "in the template context"
        )
    return _GridViewRequestHost(request, entry)


@pass_context
def _grid_view(context: Context, spec: GridViewSpec, rows: Sequence[RowDict] = ()) -> Markup:
    return _template_host(context).grid_view(spec, rows)


@pass_context
def _grid_view_assets(context: Context, part: str, *specs: GridViewSpec) -> Markup:
    return _template_host(context).grid_view_assets(part, *specs)
