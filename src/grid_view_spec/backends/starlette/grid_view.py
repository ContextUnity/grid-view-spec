"""``GridView(app)``: pages, bundles, and data routes for Starlette and FastAPI applications."""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Mapping, Sequence
from contextvars import copy_context
from functools import partial

from jinja2 import Environment, PackageLoader
from markupsafe import Markup

from grid_view_spec.backends.fragment.html import render_block_fragment
from grid_view_spec.backends.jinja2.renderer import render_html
from grid_view_spec.backends.starlette.host import HostSettings, PreferenceStore, RequestHost
from grid_view_spec.backends.starlette.services import (
    Guard,
    StarletteExportContext,
    service_routes,
)
from grid_view_spec.hosts.assets import (
    DEFAULT_ECHARTS_URL,
    DEFAULT_HTMX_URL,
    AgGridUrls,
    AssetTagPlan,
    grid_view_asset_version,
    required_bundles,
)
from grid_view_spec.hosts.base import ROUTE_GRID_PREFS
from grid_view_spec.hosts.responses import PRIVATE_HEADERS, error_answer
from grid_view_spec.i18n import get_js_i18n_catalog
from grid_view_spec.render.block_registry import blocks_require_htmx
from grid_view_spec.render.spec_renderer import build_render_context
from grid_view_spec.search.plan import InvalidQueryError
from grid_view_spec.types.content import GridViewTemplate
from grid_view_spec.types.host import GridViewHostConfig, data_locale
from grid_view_spec.types.json import RowDict
from grid_view_spec.types.spec import GridViewSpec
from grid_view_spec.validate.refs import build_block_index, iter_all_blocks
from starlette.applications import Starlette
from starlette.concurrency import run_in_threadpool
from starlette.middleware import Middleware
from starlette.requests import Request
from starlette.responses import HTMLResponse, PlainTextResponse
from starlette.routing import Mount
from starlette.staticfiles import StaticFiles
from starlette.types import ASGIApp, Receive, Scope, Send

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


class _RootPathMiddleware:
    """Record the app's own ``root_path``: mounts inside the app extend it later."""

    def __init__(self, app: ASGIApp, key: str) -> None:
        self._app = app
        self._key = key

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http":
            scope[self._key] = scope.get("root_path", "")
        await self._app(scope, receive, send)


class _RenderedResponse(HTMLResponse):
    """HTML that is rendered in the thread pool when the response is sent.

    The context variables are those of the call that created the response.
    """

    def __init__(
        self, host: RequestHost, specs: Sequence[GridViewSpec], render: Callable[[], str]
    ) -> None:
        super().__init__(headers=PRIVATE_HEADERS)  # it can hold the user's saved searches
        self._load = partial(host.load, *specs)
        self._render = partial(copy_context().run, render)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        await self._load()
        try:
            self.body = self.render(await run_in_threadpool(self._render))
        except InvalidQueryError as exc:
            status, text = error_answer(exc)
            await PlainTextResponse(text, status, PRIVATE_HEADERS)(scope, receive, send)
            return
        self.headers["content-length"] = str(len(self.body))
        await super().__call__(scope, receive, send)


class GridView:
    """Serve GridViewSpec pages from one Starlette or FastAPI application.

    ``prefix`` holds everything that the package serves. ``jinja_env`` renders page templates and
    template blocks that name a file.
    ``translate`` receives the request and a label key, is synchronous, and returns a string; a key
    that it returns unchanged shows the shipped text.

    ``guard`` decides on every request to a data route: only the result ``True`` lets it through,
    and a response is sent as the refusal. Without a guard, only the preference route is open;
    ``grid_view_spec.hosts.guard.allow_all`` makes every registered builder, loader, and facet
    source public.
    ``preferences`` stores saved searches and column presets. ``current_user`` returns the user id
    of the request, or ``None``; without it, the user comes from ``AuthenticationMiddleware``.
    All three may be asynchronous.
    """

    def __init__(
        self,
        app: Starlette,
        *,
        prefix: str = "/grid",
        config: GridViewHostConfig | None = None,
        jinja_env: Environment | None = None,
        translate: Callable[[Request, str], str] | None = None,
        guard: Guard | None = None,
        preferences: PreferenceStore | None = None,
        current_user: Callable[[Request], str | None | Awaitable[str | None]] | None = None,
    ) -> None:
        if not prefix.startswith("/") or not prefix.strip("/") or "{" in prefix:
            raise ValueError(f"GridView prefix must be a fixed path such as '/grid': {prefix!r}")
        if any(middleware.cls is _RootPathMiddleware for middleware in app.user_middleware):
            raise RuntimeError("this application already has a GridView")
        if app.middleware_stack is not None:
            raise RuntimeError("GridView must be created before the application starts")
        prefix = prefix.rstrip("/")
        self.app = app
        self._settings = HostSettings(
            app=app,
            prefix=prefix,
            config=config or GridViewHostConfig(),
            jinja_env=jinja_env,
            translate=translate,
            preferences=preferences,
            current_user=current_user,
        )
        # A key of its own: a mounted child application can have another GridView.
        self._scope_key = f"grid_view_spec.root_path.{id(self)}"
        # Innermost, so that it sees a root_path that the application's own middleware sets.
        app.user_middleware.append(Middleware(_RootPathMiddleware, key=self._scope_key))
        static = StaticFiles(packages=[("grid_view_spec", "static/grid_view_spec")])
        # First, so that a catch-all route of the application does not hide them.
        app.router.routes[:0] = [
            Mount(f"{prefix}/static", static, name="grid_view_spec:static"),
            *service_routes(prefix, guard=guard, open_host=self._host, fragment=_fragment),
        ]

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
        more_specs: Sequence[GridViewSpec] = (),
    ) -> HTMLResponse:
        """Return a complete HTML document; ``rows`` are loaded rows, not a callable.

        ``template`` names a page template of ``jinja_env`` to render instead of the built-in
        document. It gets ``spec``, ``rows``, ``title``, ``language``, ``context``, and two
        functions: ``grid_view(spec, rows)`` renders ``spec`` or one of ``more_specs``, and
        ``grid_view_assets("css" | "js")`` returns the tags that all of these specs need.
        """
        if template is None and (context is not None or more_specs):
            raise ValueError("GridView.page context and more_specs need a template")
        host = self._host(request)
        specs = (spec, *more_specs)
        names = {
            "language": language or host.config.default_locale,
            "title": spec.title or spec.id if title is None else title,
        }

        def grid_view(wanted: GridViewSpec, rows: Sequence[RowDict] = ()) -> Markup:
            if wanted not in specs:
                raise ValueError(f"pass spec {wanted.id!r} to GridView.page in more_specs")
            _require_template_names(wanted)
            return Markup(render_html(wanted, rows, host=host))

        def render() -> str:
            if template is None:
                return _DOCUMENT.format(
                    **names,
                    css=_asset_tags(host, specs, "css"),
                    body=grid_view(spec, rows),
                    js=_asset_tags(host, specs, "js", with_htmx=True),
                )
            functions = {
                "grid_view": grid_view,
                "grid_view_assets": partial(_asset_tags, host, specs),
            }
            page = {"spec": spec, "rows": rows, **names, **(context or {}), **functions}
            return host.render_host_template(template, page)

        return _RenderedResponse(host, specs, render)

    def fragment(
        self, request: Request, *, spec: GridViewSpec, rows: Sequence[RowDict] = (), block_id: str
    ) -> HTMLResponse:
        """Return the markup of one block for an HTMX swap."""
        return _fragment(self._host(request), spec, rows, block_id)

    def url_for(self, request: Request, route: str, /, **params: str) -> str:
        """Return the path of a package route or of a named route of the application.

        The package routes are ``export_pdf``, ``export_xlsx``, ``lazy``, ``grid_prefs``, and
        ``filter_dictionary``; ``params`` become their query.
        """
        return self._host(request).url_for(route, **params)

    def _host(self, request: Request) -> RequestHost:
        root_path: object = request.scope.get(self._scope_key)
        if not isinstance(root_path, str):
            raise RuntimeError("the request did not come through the application of this GridView")
        return RequestHost(request, self._settings, root_path)


def _fragment(
    host: RequestHost, spec: GridViewSpec, rows: Sequence[RowDict], block_id: str
) -> HTMLResponse:
    if block_id not in build_block_index(spec):
        raise LookupError(f"unknown block_id: {block_id!r}")
    export_ctx = StarletteExportContext.from_request(host.request, table_id=block_id)

    def render() -> str:
        _require_template_names(spec)
        ctx = build_render_context(spec, rows, host=host)
        return render_block_fragment(ctx, block_id, host=host, export_ctx=export_ctx)

    return _RenderedResponse(host, (spec,), render)


def _require_template_names(spec: GridViewSpec) -> None:
    """The package templates leave a file block without a name blank; here that is an error."""
    for block in iter_all_blocks(spec):
        if isinstance(block, GridViewTemplate) and block.mode == "file" and not block.template:
            raise ValueError(f"template block {block.id!r} names no template file")


def _asset_tags(
    host: RequestHost, specs: Sequence[GridViewSpec], part: str, *, with_htmx: bool = False
) -> Markup:
    """Render the tags of ``part``; a host template loads its own HTMX."""
    prefix = host.settings.prefix
    needs_htmx = with_htmx and any(blocks_require_htmx(iter_all_blocks(spec)) for spec in specs)
    plan = AssetTagPlan(
        bundles=required_bundles(specs),
        static_url=lambda path: host.path(
            f"{prefix}/static/{path.removeprefix('grid_view_spec/')}"
        ),
        echarts_url=host.config.echarts_cdn_url or DEFAULT_ECHARTS_URL,
        preferences_url=host.url_for(ROUTE_GRID_PREFS),
        ag_grid=AgGridUrls(script=host.config.ag_grid_cdn_url),
        version=grid_view_asset_version(),
        htmx_url=(host.config.htmx_cdn_url or DEFAULT_HTMX_URL) if needs_htmx else "",
    )
    context: dict[str, object] = {"assets": plan}
    if part == "css":
        context["include"] = True
    elif part == "js":
        context.update(
            include_scripts=True,
            page_config=plan.page_config(get_js_i18n_catalog(host), data_locale(host)),
        )
    else:
        raise ValueError(f"grid_view_assets part must be 'css' or 'js': {part!r}")
    return Markup(_ASSET_TEMPLATES.get_template(f"{part}.html").render(context))
