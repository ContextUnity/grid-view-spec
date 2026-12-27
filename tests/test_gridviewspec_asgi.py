"""GridView on real Starlette and FastAPI applications: pages, assets, templates, data routes."""

from __future__ import annotations

import json
import re
import sys
import threading
from collections.abc import Awaitable, Callable, Iterator, Sequence
from concurrent.futures import ThreadPoolExecutor
from contextvars import ContextVar
from dataclasses import replace
from html.parser import HTMLParser
from typing import TypeVar
from unittest.mock import AsyncMock, Mock

import anyio
import pytest
from anyio import to_thread
from django.test import RequestFactory
from fastapi import FastAPI
from jinja2 import DictLoader, Environment, TemplateNotFound
from jinja2.nativetypes import NativeEnvironment
from starlette.applications import Starlette
from starlette.authentication import (
    AuthCredentials,
    AuthenticationBackend,
    BaseUser,
    SimpleUser,
)
from starlette.concurrency import run_in_threadpool
from starlette.exceptions import HTTPException
from starlette.middleware import Middleware
from starlette.middleware.authentication import AuthenticationMiddleware
from starlette.requests import HTTPConnection, Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Mount, NoMatchFound, Route
from starlette.testclient import TestClient
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from grid_view_spec.backends.django.host import DjangoGridViewHost
from grid_view_spec.backends.fastapi import GridView
from grid_view_spec.backends.starlette.host import ROUTE_PATHS, PreferenceStore
from grid_view_spec.backends.starlette.services import Guard
from grid_view_spec.export.registry import (
    GridViewExportJob,
    clear_pdf_exports,
    clear_xlsx_exports,
    register_pdf_export,
    register_xlsx_export,
)
from grid_view_spec.hosts.guard import allow_all
from grid_view_spec.hosts.lazy import LazyPage, clear_lazy_page_loaders, register_lazy_page_loader
from grid_view_spec.hosts.memory import MemoryPrefs
from grid_view_spec.mcp.fixtures import (
    ag_grid_table_spec,
    department_summary_spec,
    minimal_valid_spec,
    template_file_block_spec,
)
from grid_view_spec.search.facet_registry import (
    FacetSource,
    clear_facet_sources,
    register_facet_source,
)
from grid_view_spec.types.content import GridViewTemplate
from grid_view_spec.types.filters_v2 import GridViewFilters
from grid_view_spec.types.header import GridViewHeader
from grid_view_spec.types.host import GridPrefs, GridViewHost, GridViewHostConfig
from grid_view_spec.types.json import JsonObject, JsonScalar, JsonValue, RowDict
from grid_view_spec.types.layout import GridViewArea, GridViewLayout
from grid_view_spec.types.nav import GridViewNav
from grid_view_spec.types.overlay import GridViewOverlay
from grid_view_spec.types.spec import GridViewBlock, GridViewSpec
from grid_view_spec.types.table_v2 import GridViewColumn, GridViewTable, GridViewTablePagination
from grid_view_spec.types.toolbar import GridViewSearch, GridViewToolbar

Endpoint = Callable[[Request], Awaitable[Response]]
CurrentUser = Callable[[Request], str | None | Awaitable[str | None]]
T = TypeVar("T")

CORE = "gridviewspec.min.js"
AG_GRID = "vendor/ag-grid-community.min.js"
AG_GRID_PLUGINS = "gridviewspec-ag-grid.min.js"
ECHARTS = "https://cdn.jsdelivr.net/npm/echarts@5.5.1/dist/echarts.min.js"
CHARTS = "gridviewspec-charts.min.js"
WORKSPACE = "gridviewspec-filter-workspace.min.js"

LANGUAGE: ContextVar[str] = ContextVar("LANGUAGE", default="none")


def _spec(*blocks: GridViewBlock, spec_id: str = "host_page") -> GridViewSpec:
    ids = tuple(block.id for block in blocks)
    return GridViewSpec(
        id=spec_id, blocks=blocks, layout=GridViewLayout(root=GridViewArea(id="root", blocks=ids))
    )


def _settings_spec() -> GridViewSpec:
    """A table whose markup carries the preferences URL."""
    columns = (GridViewColumn(id="name", label="Name", field="name"),)
    return _spec(GridViewTable(id="t", columns=columns, settings=("drawer", "modal")))


def _workspace_spec() -> GridViewSpec:
    return _spec(GridViewFilters(id="drawer", presentation="drawer", drawer_layout="workspace"))


class _Page(HTMLParser):
    """Scripts, stylesheets, and event-handler attributes of a document."""

    def __init__(self, html: str) -> None:
        super().__init__()
        self.html = html
        self.scripts: list[dict[str, str | None]] = []
        self.stylesheets: list[str] = []
        self.prefs_urls: list[str] = []
        self.feed(html)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = dict(attrs)
        if tag == "script":
            self.scripts.append(values)
        elif tag == "link":
            self.stylesheets.append(values["href"] or "")
        if url := values.get("data-cm-preferences-url"):
            self.prefs_urls.append(url)

    @property
    def script_urls(self) -> list[str]:
        return [src for script in self.scripts if (src := script.get("src"))]

    @property
    def own_urls(self) -> list[str]:
        return [url for url in (*self.stylesheets, *self.script_urls) if "://" not in url]

    @property
    def script_names(self) -> list[str]:
        return [url.partition("/static/")[2].partition("?")[0] or url for url in self.script_urls]

    @property
    def config(self) -> dict[str, JsonValue]:
        """The page configuration that the browser runtime reads."""
        (body,) = re.findall(r'<script [^>]*id="grid-view-config">(.*?)</script>', self.html, re.S)
        config: JsonValue = json.loads(body)
        assert isinstance(config, dict)
        return config


def _add_route(app: Starlette, path: str, endpoint: Endpoint) -> None:
    if isinstance(app, FastAPI):
        app.get(path)(endpoint)
    else:
        app.add_route(path, endpoint)


def _serve(grid: GridView, spec: GridViewSpec, rows: tuple[RowDict, ...] = ()) -> Starlette:
    """Add ``/page`` and ``/block/{id}`` for ``spec`` to the application of ``grid``."""

    async def page(request: Request) -> Response:
        return grid.page(request, spec=spec, rows=rows)

    async def block(request: Request) -> Response:
        return grid.fragment(request, spec=spec, rows=rows, block_id=request.path_params["id"])

    _add_route(grid.app, "/page", page)
    _add_route(grid.app, "/block/{id}", block)
    return grid.app


def _serve_template(
    grid: GridView, spec: GridViewSpec, *more: GridViewSpec, **context: object
) -> TestClient:
    """Serve the host template ``host.html`` at ``/page``."""

    async def page(request: Request) -> Response:
        return grid.page(request, spec=spec, template="host.html", context=context, more_specs=more)

    _add_route(grid.app, "/page", page)
    return TestClient(grid.app)


def _env(**templates: str) -> Environment:
    names = {name.replace("__", "/") + ".html": source for name, source in templates.items()}
    return Environment(loader=DictLoader(names), autoescape=True)


@pytest.fixture(params=[Starlette, FastAPI], ids=["starlette", "fastapi"])
def app(request: pytest.FixtureRequest) -> Starlette:
    return FastAPI() if request.param is FastAPI else Starlette()


@pytest.mark.parametrize(
    ("spec", "scripts"),
    [
        (minimal_valid_spec(), [CORE]),
        (department_summary_spec(), [CORE, ECHARTS, CHARTS]),
        (ag_grid_table_spec(), [AG_GRID, CORE, AG_GRID_PLUGINS]),
        (_workspace_spec(), [CORE, WORKSPACE]),
        (
            _spec(GridViewOverlay(id="outer", spec=ag_grid_table_spec())),
            [AG_GRID, CORE, AG_GRID_PLUGINS],
        ),
    ],
    ids=["table", "charts", "ag-grid", "filter-workspace", "nested-overlay"],
)
def test_page_is_a_document_with_exactly_its_bundles(
    app: Starlette, spec: GridViewSpec, scripts: list[str]
) -> None:
    client = TestClient(_serve(GridView(app), spec))
    response = client.get("/page")
    page = _Page(response.text)

    assert response.status_code == 200
    assert response.headers["content-type"] == "text/html; charset=utf-8"
    for answer in (response, client.get(f"/block/{spec.blocks[0].id}")):
        assert answer.status_code == 200
        assert answer.headers["cache-control"] == "private, no-store"
    assert response.text.startswith("<!DOCTYPE html>")
    assert page.script_names == scripts
    assert len(set(page.stylesheets)) == len(page.stylesheets) > 0
    for url in page.own_urls:
        assert client.get(url).status_code == 200, url


def test_page_binds_rows_and_escapes_the_title(app: Starlette) -> None:
    grid = GridView(app)

    async def endpoint(request: Request) -> Response:
        response = grid.page(
            request,
            spec=minimal_valid_spec(),
            rows=[{"name": "Ada & co"}],
            title="</title><script>",
            language='uk"x',
        )
        response.set_cookie("seen", "1")
        return response

    _add_route(app, "/page", endpoint)
    response = TestClient(app).get("/page")

    assert "Ada &amp; co" in response.text
    assert "<title>&lt;/title&gt;&lt;script&gt;</title>" in response.text
    assert '<html lang="uk&#34;x">' in response.text
    assert response.cookies["seen"] == "1"
    assert int(response.headers["content-length"]) == len(response.content)


def _same(child: Starlette) -> Starlette:
    return child


def _mounted(child: Starlette) -> Starlette:
    return Starlette(routes=[Mount("/tenant", child)])


def _named_mount(child: Starlette) -> Starlette:
    return Starlette(routes=[Mount("/tenant", child, name="tenant")])


def _path_mount(child: Starlette) -> Starlette:
    return Starlette(routes=[Mount("/{name:path}/at", child)])


class _ForwardedPrefix:
    """Application middleware that takes ``root_path`` from its proxy."""

    def __init__(self, app: ASGIApp) -> None:
        self._app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http" and scope["path"].startswith("/forwarded/"):
            scope["root_path"] = "/forwarded"
        await self._app(scope, receive, send)


@pytest.mark.parametrize(
    ("build", "root_path", "url", "prefix"),
    [
        (_same, "/proxy", "/proxy/page", "/proxy"),
        (_same, "", "/forwarded/page", "/forwarded"),
        (_mounted, "", "/tenant/page", "/tenant"),
        (_named_mount, "/proxy", "/proxy/tenant/page", "/proxy/tenant"),
        (_same, "", "/inner/page", ""),
        (_named_mount, "", "/tenant/inner/page", "/tenant"),
        (_path_mount, "", "//evil.example/at/page", "/evil.example/at"),
    ],
    ids=["root", "middleware", "mount", "named-mount", "inner", "mounted-inner", "hostile"],
)
def test_urls_keep_the_prefix_of_the_application(
    app: Starlette,
    build: Callable[[Starlette], Starlette],
    root_path: str,
    url: str,
    prefix: str,
) -> None:
    app.add_middleware(_ForwardedPrefix)
    grid = GridView(app, prefix="/ui/grid/")
    spec = _settings_spec()

    async def page(request: Request) -> Response:
        return grid.page(request, spec=spec)

    _serve(grid, spec)
    app.router.routes.append(Mount("/inner", routes=[Route("/page", page)]))
    client = TestClient(build(app), root_path=root_path)
    response = client.get(f"http://testserver{url}")
    page_html = _Page(response.text)

    assert response.status_code == 200
    assert page_html.prefs_urls == [f"{prefix}/ui/grid/preferences/"]
    assert page_html.config["preferencesUrl"] == f"{prefix}/ui/grid/preferences/"
    assert page_html.own_urls
    for asset in page_html.own_urls:
        assert asset.startswith(f"{prefix}/ui/grid/static/")
        if "evil" not in prefix:
            assert client.get(asset).status_code == 200


def test_bundles_are_served_next_to_catch_all_routes() -> None:
    async def anything(request: Request) -> Response:
        return Response("host", status_code=404)

    app = Starlette(routes=[Route("/page2", anything), Route("/{path:path}", anything)])
    GridView(app)

    assert TestClient(app).get(f"/grid/static/{CORE}").status_code == 200


def test_page_config_and_configured_library_urls() -> None:
    config = GridViewHostConfig(
        ag_grid_cdn_url="https://cdn.example/ag'grid.js?a=1&b=</script>",
        echarts_cdn_url="https://cdn.example/echarts.js",
        data_locale="de",
    )
    pages = {
        name: _Page(TestClient(_serve(GridView(Starlette(), config=c), spec)).get("/page").text)
        for name, c, spec in [
            ("default", None, minimal_valid_spec()),
            ("cdn", config, ag_grid_table_spec()),
            ("cdn-charts", config, department_summary_spec()),
        ]
    }
    static = "/grid/static"
    config_json = re.sub(r"\?v=\d+", "", json.dumps(pages["default"].config))
    defaults = json.loads(config_json)

    assert defaults.pop("i18n")["table.save_error"]
    assert defaults == {
        "preferencesUrl": "/grid/preferences/",
        "locale": "en",
        "agGridCdn": f"{static}/{AG_GRID}",
        "agGridPlugin": f"{static}/{AG_GRID_PLUGINS}",
        "agGridCss": [
            f"{static}/vendor/ag-grid.css",
            f"{static}/vendor/ag-theme-quartz.css",
            f"{static}/gridviewspec-ag-grid-theme.min.css",
        ],
        "chartsCdn": ECHARTS,
        "chartsPlugin": f"{static}/{CHARTS}",
        "filterWorkspacePlugin": f"{static}/{WORKSPACE}",
        "filterWorkspaceCss": f"{static}/gridviewspec-filter-workspace.min.css",
    }
    assert pages["cdn"].config["agGridCdn"] == config.ag_grid_cdn_url
    assert pages["cdn"].config["locale"] == "de"
    assert pages["cdn"].script_urls[0] == config.ag_grid_cdn_url
    assert f"{static}/vendor/ag-grid.css" in pages["cdn"].stylesheets
    assert config.echarts_cdn_url in pages["cdn-charts"].script_urls


def test_fragment_is_the_block_of_the_page(app: Starlette) -> None:
    client = TestClient(_serve(GridView(app), minimal_valid_spec(), ({"name": "Ada"},)))
    fragment = client.get("/block/records_table").text
    start = fragment.index('id="block-records_table"')

    assert "<!DOCTYPE" not in fragment
    assert "Ada" in fragment
    # The query of the request is the filter and export state.
    assert 'value="Ada"' in client.get("/page?q=Ada").text
    assert 'data-export-cols="name"' in client.get("/block/records_table?export_cols=name").text
    assert fragment[start:].rstrip().removesuffix("</div>").rstrip() in client.get("/page").text
    with pytest.raises(LookupError, match="unknown block_id: 'missing'"):
        client.get("/block/missing")


def test_template_functions_match_the_page(app: Starlette) -> None:
    env = _env(
        host="{{ grid_view_assets('css') }}@@{{ grid_view(spec, orders) }}@@"
        "{{ grid_view_assets('js') }}"
    )
    spec = department_summary_spec()
    rows: tuple[RowDict, ...] = ({"name": "<b>"},)
    client = _serve_template(GridView(app, jinja_env=env), spec, orders=rows)
    css, body, js = client.get("/page").text.split("@@")
    page = TestClient(_serve(GridView(Starlette()), spec, rows)).get("/page").text

    assert css.strip() in page
    assert body.strip() in page
    assert js.strip() in page


def test_a_template_renders_several_specs() -> None:
    env = _env(
        host="{{ grid_view_assets('css') }}{{ grid_view(spec) }}{{ grid_view(other) }}"
        "{% include 'tail.html' %}",
        tail="{{ grid_view(last) }}{{ grid_view_assets('js') }}",
    )
    first, other, last = minimal_valid_spec(), ag_grid_table_spec(), department_summary_spec()
    grid = GridView(Starlette(), jinja_env=env)
    page = _Page(
        _serve_template(grid, first, other, last, other=other, last=last).get("/page").text
    )

    assert page.script_names == [AG_GRID, CORE, AG_GRID_PLUGINS, ECHARTS, CHARTS]
    assert len(page.stylesheets) == 4
    for spec in (first, other, last):
        assert f'id="cm-spec-{spec.id}"' in page.html
    # The page loads bundles and preferences only for the specs that it knows.
    grid = GridView(Starlette(), jinja_env=env)
    client = _serve_template(grid, first, other, other=other, last=last)
    with pytest.raises(ValueError, match=f"pass spec '{last.id}' to GridView.page in more_specs"):
        client.get("/page")


FILE_BLOCK = GridViewTemplate(id="tpl", template="note.html", context={"who": "<Ada>"})


@pytest.mark.parametrize(
    ("spec", "block_id"),
    [
        (_spec(FILE_BLOCK), "tpl"),
        (_spec(GridViewHeader(id="h", presentation="entity", content="tpl"), FILE_BLOCK), "h"),
        (_spec(GridViewOverlay(id="o", content="tpl"), FILE_BLOCK), "o"),
    ],
    ids=["block", "header-aside", "overlay-body"],
)
def test_file_templates_render_with_the_host_environment(
    app: Starlette, spec: GridViewSpec, block_id: str
) -> None:
    env = _env(note="[{{ who }} {{ request.url.path }}]", host="{{ grid_view(spec) }}")
    client = TestClient(_serve(GridView(app, jinja_env=env), spec))
    called = _serve_template(GridView(Starlette(), jinja_env=env), spec)

    assert "[&lt;Ada&gt; /page]" in client.get("/page").text
    assert f"[&lt;Ada&gt; /block/{block_id}]" in client.get(f"/block/{block_id}").text
    assert "[&lt;Ada&gt; /page]" in called.get("/page").text


@pytest.mark.parametrize("url", ["/page", "/block/fragment"])
@pytest.mark.parametrize(
    ("env", "name", "error", "message"),
    [
        (None, "host/_fragment.html", LookupError, "host/_fragment.html"),
        (_env(note=""), "host/_fragment.html", TemplateNotFound, "host/_fragment.html"),
        (_env(note=""), "", ValueError, "'fragment' names no template file"),
    ],
    ids=["no-environment", "unknown-name", "empty-name"],
)
def test_missing_file_template_is_an_error(
    env: Environment | None, name: str, error: type[Exception], message: str, url: str
) -> None:
    spec = template_file_block_spec()
    block = spec.blocks[0]
    assert isinstance(block, GridViewTemplate)
    app = _serve(
        GridView(Starlette(), jinja_env=env),
        replace(spec, blocks=(replace(block, template=name),)),
    )

    with pytest.raises(error, match=message):
        TestClient(app).get(url)
    # Nothing was sent before the error, so the application's own 500 answers.
    assert TestClient(app, raise_server_exceptions=False).get(url).status_code == 500


@pytest.mark.parametrize(
    ("locale", "text"),
    [
        ("en", "Clear search"),
        ("uk", "Очистити пошук"),
        ("uk-UA", "Очистити пошук"),
        ("xx-YY", "Clear search"),
    ],
)
def test_labels_default_to_the_shipped_text(locale: str, text: str) -> None:
    config = GridViewHostConfig(default_locale=locale)
    # A host function that does not know a key returns it unchanged.
    for grid in (
        GridView(Starlette(), config=config),
        GridView(Starlette(), config=config, translate=lambda request, key: key),
    ):
        html = TestClient(_serve(grid, minimal_valid_spec())).get("/page").text
        assert f'aria-label="{text}"' in html
        assert f'"search.clear":"{text}"' in html.replace('": "', '":"')


def test_host_translation_sees_the_request_context_off_the_event_loop(app: Starlette) -> None:
    both_render = threading.Barrier(2, timeout=10)
    loop_threads: set[int] = set()
    render_threads: set[int] = set()

    def translate(request: Request, key: str) -> str:
        if threading.get_ident() not in render_threads:
            render_threads.add(threading.get_ident())
            both_render.wait()
        return f"{LANGUAGE.get()}/{request.headers['x-lang']}/{key}"

    grid = GridView(app, translate=translate)

    async def page(request: Request) -> Response:
        loop_threads.add(threading.get_ident())
        token = LANGUAGE.set(request.headers["x-lang"])
        try:
            return grid.page(request, spec=minimal_valid_spec())
        finally:
            LANGUAGE.reset(token)

    _add_route(app, "/page", page)
    with TestClient(app) as client, ThreadPoolExecutor(2) as pool:

        def fetch(language: str) -> str:
            return client.get("/page", headers={"x-lang": language}).text

        texts = pool.map(fetch, ("aa", "bb"))
        for language, other, html in zip(("aa", "bb"), ("bb", "aa"), texts, strict=True):
            assert f'aria-label="{language}/{language}/search.clear"' in html
            assert f"{other}/" not in html

    assert len(render_threads) == 2
    assert not loop_threads & render_threads


@pytest.mark.parametrize(
    ("option", "callback", "error"),
    [
        ("translate", Mock(return_value=None), "translate must return a string, not NoneType"),
        ("translate", Mock(return_value=7), "translate must return a string, not int"),
        ("translate", AsyncMock(return_value="x"), "translate is asynchronous"),
        ("template", None, "'note.html' must return a string, not int"),
    ],
)
def test_unusable_callback_result_is_an_error(
    option: str, callback: Mock | None, error: str
) -> None:
    names = {
        "host.html": "{{ grid_view(spec) }}{{ grid_view_assets('js') }}",
        "note.html": "7",
    }
    kind = NativeEnvironment if option == "template" else Environment
    spec = _spec(FILE_BLOCK, *minimal_valid_spec().blocks)

    def grid() -> GridView:
        return GridView(
            Starlette(),
            jinja_env=kind(loader=DictLoader(names)),
            translate=callback if option == "translate" else None,
        )

    for client in (TestClient(_serve(grid(), spec)), _serve_template(grid(), spec)):
        with pytest.raises(TypeError, match=error):
            client.get("/page")


def test_grid_view_set_up_errors(app: Starlette) -> None:
    GridView(app)
    with pytest.raises(RuntimeError, match="already has a GridView"):
        GridView(app)
    started = Starlette()
    TestClient(started).get("/")
    with pytest.raises(RuntimeError, match="before the application starts"):
        GridView(started)
    for prefix in ("", "/", "grid", "/{tenant}/grid"):
        with pytest.raises(ValueError, match="fixed path"):
            GridView(Starlette(), prefix=prefix)


def test_applications_share_an_environment_but_not_their_grid_view() -> None:
    env = _env(host="{{ grid_view(spec) }}{{ grid_view_assets('js') }}")
    outer = GridView(Starlette(), jinja_env=env)
    child = GridView(Starlette(), jinja_env=env, prefix="/child-grid")
    spec = _settings_spec()
    _serve_template(outer, spec)
    _serve_template(child, spec)

    async def by_parent(request: Request) -> Response:
        return outer.page(request, spec=spec)

    async def parent_shell(request: Request) -> Response:
        # A context value does not replace the functions either.
        context = {"grid_view": str, "grid_view_assets": str}
        return outer.page(request, spec=spec, template="host.html", context=context)

    async def by_child(request: Request) -> Response:
        return child.page(request, spec=spec)

    child.app.add_route("/by-parent", by_parent)
    child.app.add_route("/parent-shell", parent_shell)
    outer.app.add_route("/by-child", by_child)
    outer.app.mount("/child", child.app)
    client = TestClient(outer.app)

    for url, prefs_url in {
        "/page": "/grid/preferences/",
        "/child/page": "/child/child-grid/preferences/",
        "/child/by-parent": "/grid/preferences/",
        "/child/parent-shell": "/grid/preferences/",
    }.items():
        page = _Page(client.get(url).text)
        assert page.prefs_urls == [prefs_url], url
        assert page.config["preferencesUrl"] == prefs_url, url
    with pytest.raises(RuntimeError, match="did not come through the application"):
        client.get("/by-child")


def test_route_urls_are_those_of_django(monkeypatch: pytest.MonkeyPatch) -> None:
    def urls(spec: GridViewSpec, rows: object, *, host: GridViewHost) -> str:
        return " ".join(host.url_for(route, page="p") for route in routes)

    routes = ("export_pdf", "export_xlsx", "grid_prefs", "lazy")
    django_host = DjangoGridViewHost(RequestFactory().get("/"))
    monkeypatch.setattr("grid_view_spec.backends.starlette.grid_view.render_html", urls)
    client = TestClient(_serve(GridView(Starlette()), minimal_valid_spec()))

    expected = " ".join(django_host.url_for(route, page="p") for route in routes)
    assert "/grid/preferences/?page=p" in expected
    assert expected in client.get("/page").text


def test_page_renders_a_host_template_off_the_event_loop(app: Starlette) -> None:
    render_threads: list[int] = []
    loop_threads: list[int] = []

    def probe() -> str:
        render_threads.append(threading.get_ident())
        return ""

    env = _env(
        shell="{{ probe() }}<html lang={{ language }}><title>{{ title }}|{{ nav }}</title>"
        "{{ grid_view_assets('css') }}{{ grid_view(spec, rows) }}{{ grid_view_assets('js') }}"
        "{{ request.url.path }}{% if fail %}{{ 1 / 0 }}{% endif %}"
    )
    grid = GridView(app, jinja_env=env)

    def shell(request: Request, *, fail: bool) -> Response:
        return grid.page(
            request,
            spec=minimal_valid_spec(),
            rows=[{"name": "Ada"}],
            title="<Orders>",
            template="shell.html",
            context={"nav": "orders", "probe": probe, "fail": fail},
        )

    async def page(request: Request) -> Response:
        loop_threads.append(threading.get_ident())
        return shell(request, fail="fail" in request.query_params)

    async def failed(request: Request, error: Exception) -> Response:
        return shell(request, fail=False)

    async def no_template(request: Request) -> Response:
        more = [minimal_valid_spec()] if "more" in request.query_params else []
        context = None if more else {"nav": "orders"}
        return grid.page(request, spec=minimal_valid_spec(), context=context, more_specs=more)

    _add_route(app, "/no-template", no_template)
    _add_route(app, "/page", page)
    app.add_exception_handler(ZeroDivisionError, failed)
    with TestClient(app) as client:
        html = client.get("/page").text
        after_error = client.get("/page?fail=1").text
        for url in ("/no-template", "/no-template?more=1"):
            with pytest.raises(ValueError, match="context and more_specs need a template"):
                client.get(url)

    assert "<html lang=en><title>&lt;Orders&gt;|orders</title>" in html
    assert "Ada" in html
    assert html.endswith("/page")
    # The error page of a request whose template failed is a complete document too.
    for page_html in (_Page(html), _Page(after_error)):
        assert page_html.script_names == [CORE]
        assert len(page_html.stylesheets) == 1
    assert len(render_threads) == 3
    assert not set(render_threads) & set(loop_threads)


def test_host_urls_name_application_routes(app: Starlette, monkeypatch: pytest.MonkeyPatch) -> None:
    # The renderer stands in for a loader or a builder: they get the same host.
    def urls(spec: GridViewSpec, rows: object, *, host: GridViewHost) -> str:
        return f"[{host.url_for('lazy', page='a b')} {host.url_for('item', id='7')}]"

    async def item(request: Request) -> Response:
        return Response()

    monkeypatch.setattr("grid_view_spec.backends.starlette.grid_view.render_html", urls)
    client = TestClient(_mounted(_serve(GridView(app), minimal_valid_spec())))
    with pytest.raises(NoMatchFound, match="item"):
        client.get("/tenant/page")
    app.router.routes.append(Route("/items/{id}", item, name="item"))
    assert "[/tenant/grid/lazy/?page=a+b /tenant/items/7]" in client.get("/tenant/page").text


def test_template_assets_reject_an_unknown_part() -> None:
    grid = GridView(Starlette(), jinja_env=_env(host="{{ grid_view_assets('javascript') }}"))
    with pytest.raises(ValueError, match="must be 'css' or 'js'"):
        _serve_template(grid, minimal_valid_spec()).get("/page")


class _Calls:
    """Registered builders, loader, facet source, user, and store that record name and thread."""

    def __init__(self, asynchronous: bool = False) -> None:
        self.seen: list[str] = []
        self.threads: dict[str, int] = {}
        self.store = MemoryPrefs()
        self.asynchronous = asynchronous
        register_pdf_export("report", self._host_function("pdf", self._job))
        register_xlsx_export("report", self._host_function("xlsx", self._job))
        register_lazy_page_loader("report", self._host_function("lazy", self._page))
        register_facet_source(
            "report",
            FacetSource[object](
                schema=self._schema,
                apply_filters=self._facet_rows,
                column_field={"name": "name"},
            ),
        )

    def record(self, name: str) -> None:
        self.seen.append(name)
        self.threads[name] = threading.get_ident()

    def _host_function(
        self, name: str, answer: Callable[[], T]
    ) -> Callable[[GridViewHost, object], T | Awaitable[T]]:
        def call(host: GridViewHost, request: object) -> T:
            self.record(name)
            return answer()

        async def call_async(host: GridViewHost, request: object) -> T:
            return call(host, request)

        return call_async if self.asynchronous else call

    def _job(self) -> GridViewExportJob:
        return GridViewExportJob(minimal_valid_spec(), ({"name": "Ada"},))

    def _page(self) -> LazyPage:
        return minimal_valid_spec(), ({"name": "Ada"},), "records_table"

    def _schema(self, request: object) -> tuple[()]:
        return ()

    def _facet_rows(self, request: object, exclude: str | None) -> tuple[RowDict, ...]:
        self.record("facet")
        return ({"name": "Ada"},)

    def user(self, request: Request) -> str | None:
        self.record("user")
        return request.headers.get("x-user")

    async def user_async(self, request: Request) -> str | None:
        return self.user(request)

    def get(self, subject_id: str, grid_id: str) -> GridPrefs:
        self.record("get")
        return self.store.get(subject_id, grid_id)

    def save(
        self,
        subject_id: str,
        grid_id: str,
        *,
        col_presets: JsonObject | None,
        searches: Sequence[JsonScalar] | None,
    ) -> None:
        self.record("save")
        self.store.save(subject_id, grid_id, col_presets=col_presets, searches=searches)

    def __len__(self) -> int:  # an empty store is still a store
        return 0


class _AsyncStore:
    """The store of ``calls`` behind asynchronous methods."""

    def __init__(self, calls: _Calls) -> None:
        self.calls = calls

    async def get(self, subject_id: str, grid_id: str) -> GridPrefs:
        return self.calls.get(subject_id, grid_id)

    async def save(
        self,
        subject_id: str,
        grid_id: str,
        *,
        col_presets: JsonObject | None,
        searches: Sequence[JsonScalar] | None,
    ) -> None:
        self.calls.save(subject_id, grid_id, col_presets=col_presets, searches=searches)


@pytest.fixture(autouse=True)
def empty_registries() -> Iterator[None]:
    yield
    clear_pdf_exports()
    clear_xlsx_exports()
    clear_lazy_page_loaders()
    clear_facet_sources()


SEARCHES = b'{"grid_id": "records_table", "searches": ["alpha"]}'
DATA_ROUTES: dict[str, tuple[str, str, list[str]]] = {
    "pdf": ("GET", "/grid/export/pdf/?builder=report", ["user", "pdf"]),
    "xlsx": ("GET", "/grid/export/xlsx/?builder=report", ["user", "xlsx"]),
    "lazy": ("GET", "/grid/lazy/?page=report", ["user", "lazy", "get"]),
    "facet": ("GET", "/grid/filter-dictionary/?grid=report&field=name", ["facet"]),
    "save": ("POST", "/grid/preferences/", ["user", "save"]),
}


def _raise(error: Exception) -> Callable[[Request], bool]:
    def guard(request: Request) -> bool:
        raise error

    return guard


@pytest.mark.parametrize(
    ("guard", "status"),
    [
        (None, 403),
        (allow_all, 200),
        (Mock(return_value=True), 200),
        (AsyncMock(return_value=True), 200),
        (Mock(return_value=False), 403),
        (Mock(return_value=None), 403),
        (Mock(return_value=1), 403),
        (Mock(return_value="yes"), 403),
        (AsyncMock(return_value=False), 403),
        (AsyncMock(return_value=None), 403),
        (Mock(return_value=Response("sign in", 401)), 401),
        (AsyncMock(return_value=Response("welcome", 200)), "refused with 200"),
        (_raise(HTTPException(402)), 402),
        (_raise(ValueError("broken")), 500),
    ],
)
def test_guard_decides_on_every_data_route(
    app: Starlette, guard: Guard | None, status: int | str
) -> None:
    calls = _Calls()
    GridView(app, guard=guard, preferences=calls, current_user=calls.user)
    client = TestClient(app, raise_server_exceptions=False)

    for name, (method, url, seen) in DATA_ROUTES.items():
        calls.seen.clear()
        response = client.request(method, url, content=SEARCHES, headers={"x-user": "ada"})
        # Without a guard, only the user's own preferences are open.
        expected = 200 if guard is None and name == "save" else status
        assert response.status_code == (expected if isinstance(expected, int) else 200), url
        assert calls.seen == (seen if expected == 200 else []), url
    # A sign-in page needs the bundles.
    assert client.get(f"/grid/static/{CORE}").status_code == 200


def test_closed_routes_tell_the_developer_once_and_the_client_nothing(
    caplog: pytest.LogCaptureFixture,
) -> None:
    app = Starlette()
    GridView(app, prefix="/ui", preferences=MemoryPrefs())
    client = TestClient(app)
    client.post("/ui/preferences/", content=SEARCHES)
    assert caplog.records == []

    answers = [client.get(f"/ui{ROUTE_PATHS[name]}") for name in ("lazy", "export_pdf", "lazy")]
    assert {(answer.status_code, answer.text) for answer in answers} == {(403, "Forbidden")}
    [record] = caplog.records
    assert record.levelname == "WARNING"
    assert "guard=allow_all" in record.getMessage()
    assert "/ui" in record.getMessage()


@pytest.mark.parametrize("asynchronous", [False, True], ids=["sync", "async"])
def test_host_functions_run_on_the_right_thread(app: Starlette, asynchronous: bool) -> None:
    calls = _Calls(asynchronous)
    loop_threads: set[int] = set()
    guard_threads: set[int] = set()

    def guard(request: Request) -> bool:
        guard_threads.add(threading.get_ident())
        return True

    async def loop_thread(request: Request) -> Response:
        loop_threads.add(threading.get_ident())
        return Response()

    user = calls.user_async if asynchronous else calls.user
    store = _AsyncStore(calls) if asynchronous else calls
    GridView(app, guard=guard, preferences=store, current_user=user)
    _add_route(app, "/loop", loop_thread)
    with TestClient(app) as client:
        client.get("/loop")
        for method, url, seen in DATA_ROUTES.values():
            calls.seen.clear()
            calls.threads.clear()
            response = client.request(method, url, content=SEARCHES, headers={"x-user": "ada"})
            assert response.status_code == 200
            assert calls.seen == seen
            on_loop = {name for name in calls.threads if calls.threads[name] in loop_threads}
            assert on_loop == (set(seen) - {"facet"} if asynchronous else set())
    assert not guard_threads & loop_threads


@pytest.mark.parametrize(
    ("headers", "status"),
    [
        ({}, 200),  # not a browser
        ({"sec-fetch-site": "same-origin", "origin": "https://app.example"}, 200),
        ({"sec-fetch-site": "none"}, 200),
        ({"sec-fetch-site": "same-site"}, 403),
        ({"sec-fetch-site": "cross-site"}, 403),
        ({"sec-fetch-site": ""}, 403),
        ({"sec-fetch-site": "cross-site", "origin": "http://testserver"}, 403),
        ({"origin": "http://testserver"}, 200),
        # A proxy ends TLS and forwards the public host, with or without the port.
        ({"origin": "https://app.example", "host": "app.example"}, 200),
        ({"origin": "https://app.example", "host": "App.example:443"}, 200),
        ({"origin": "https://app.example:8443", "host": "app.example:8443"}, 200),
        ({"origin": "https://app.example", "host": "internal:8000"}, 403),
        ({"origin": "https://app.example:8443", "host": "app.example"}, 403),
        ({"origin": "http://app.example", "host": "app.example:443"}, 403),
        ({"origin": "https://evil.example"}, 403),
        ({"origin": "http://testserver.evil.example"}, 403),
        ({"origin": "null"}, 403),
        ({"origin": "null", "host": ""}, 403),
        ({"origin": ""}, 403),
    ],
)
def test_preference_saves_from_another_origin_are_refused(
    headers: dict[str, str], status: int
) -> None:
    calls = _Calls()
    app = Starlette()
    GridView(app, preferences=calls, current_user=lambda request: "ada")
    response = TestClient(app).post("/grid/preferences/", content=SEARCHES, headers=headers)

    assert response.status_code == status
    assert calls.store.get("ada", "records_table").searches == (("alpha",) if status == 200 else ())


def test_too_large_preference_body_is_not_read_to_the_end() -> None:
    calls = _Calls()
    app = Starlette()
    GridView(app, preferences=calls, current_user=calls.user)
    received: list[int] = []
    sent: list[Message] = []

    async def receive() -> Message:
        received.append(1)
        return {"type": "http.request", "body": b" " * 1_000_000, "more_body": True}

    async def send(message: Message) -> None:
        sent.append(message)

    scope: Scope = {
        "type": "http",
        "method": "POST",
        "path": "/grid/preferences/",
        "query_string": b"",
        "headers": [],
    }
    anyio.run(app, scope, receive, send)

    assert sent[0]["status"] == 413
    assert len(received) == 3
    assert calls.seen == []


def _saved(html: str) -> list[str]:
    return re.findall(r"data-cm-saved-searches='([^']*)'", html)


def _saved_page(app: Starlette, calls: PreferenceStore, user: CurrentUser | None) -> TestClient:
    """Two searches on one page, in host templates from both kinds of routes, and on a fragment."""
    env = _env(host="{{ grid_view(spec) }}{{ grid_view(other) }}")
    grid = GridView(app, jinja_env=env, preferences=calls, current_user=user)
    columns = (GridViewColumn(id="name", label="Name", field="name"),)

    def spec(table_id: str, *bar_ids: str) -> GridViewSpec:
        bars = [GridViewToolbar(id=i, search=GridViewSearch(bind=table_id)) for i in bar_ids]
        return _spec(*bars, GridViewTable(id=table_id, columns=columns), spec_id=table_id)

    first, second = spec("records_table", "bar1"), spec("totals_table", "bar2")

    def shell(request: Request) -> Response:
        context = {"other": second}
        return grid.page(
            request, spec=first, template="host.html", context=context, more_specs=[second]
        )

    async def shell_on_loop(request: Request) -> Response:
        return shell(request)

    _serve(grid, spec("records_table", "bar1", "bar2"))
    app.router.routes.extend([Route("/thread", shell), Route("/shell", shell_on_loop)])
    return TestClient(app)


@pytest.mark.parametrize("asynchronous", [False, True], ids=["sync", "async"])
def test_pages_render_the_preferences_of_the_named_user(app: Starlette, asynchronous: bool) -> None:
    calls = _Calls()
    store = _AsyncStore(calls) if asynchronous else calls
    user = calls.user_async if asynchronous else calls.user
    client = _saved_page(app, store, user)
    ada = {"x-user": "ada"}
    assert client.post("/grid/preferences/", content=SEARCHES, headers=ada).json() == {
        "status": "ok"
    }

    calls.store.save("ada", "totals_table", searches=("beta",))
    alpha, beta = "[&#34;alpha&#34;]", "[&#34;beta&#34;]"

    for url, saved, gets in (
        ("/page", [alpha, alpha], 1),
        ("/block/bar1", [alpha], 1),
        ("/shell", [alpha, beta], 2),
        ("/thread", [alpha, beta], 2),
    ):
        bars = len(saved)
        calls.seen.clear()
        assert _saved(client.get(url, headers=ada).text) == saved, url
        assert calls.seen == ["user", *["get"] * gets], url
        assert _saved(client.get(url, headers={"x-user": "bob"}).text) == ["[]"] * bars
        calls.seen.clear()
        for anonymous in ({}, {"x-user": ""}):
            assert _saved(client.get(url, headers=anonymous).text) == ["[]"] * bars
        assert set(calls.seen) == {"user"}  # no store call


def test_asynchronous_user_and_store_do_not_wait_for_a_render_thread() -> None:
    memory = MemoryPrefs()

    class PoolStore:
        async def get(self, subject_id: str, grid_id: str) -> GridPrefs:
            with anyio.fail_after(5):
                return await run_in_threadpool(memory.get, subject_id, grid_id)

        async def save(
            self,
            subject_id: str,
            grid_id: str,
            *,
            col_presets: JsonObject | None,
            searches: Sequence[JsonScalar] | None,
        ) -> None:
            await run_in_threadpool(
                memory.save, subject_id, grid_id, col_presets=col_presets, searches=searches
            )

    async def user(request: Request) -> str:
        with anyio.fail_after(5):
            return await run_in_threadpool(str, "ada")

    app = Starlette()
    grid = GridView(app, preferences=PoolStore(), current_user=user)

    async def page(request: Request) -> Response:
        to_thread.current_default_thread_limiter().total_tokens = 1
        return grid.page(request, spec=minimal_valid_spec())

    app.add_route("/page", page)
    client = TestClient(app)
    client.post("/grid/preferences/", content=SEARCHES)
    assert _saved(client.get("/page").text) == ["[&#34;alpha&#34;]"]


class _HeaderUser(AuthenticationBackend):
    async def authenticate(self, conn: HTTPConnection) -> tuple[AuthCredentials, BaseUser] | None:
        name = conn.headers.get("x-login")
        return (AuthCredentials(), SimpleUser(name)) if name else None


def test_user_comes_from_the_middleware_without_a_function(app: Starlette) -> None:
    calls = _Calls()
    client = _saved_page(app, calls, None)
    login = {"x-login": "ada"}
    local = client.post("/grid/preferences/", content=SEARCHES, headers=login).json()
    assert local["local_only"] is True  # there is no middleware yet

    app = type(app)()
    app.add_middleware(AuthenticationMiddleware, backend=_HeaderUser())
    client = _saved_page(app, calls, None)
    assert client.post("/grid/preferences/", content=SEARCHES).json()["local_only"] is True
    assert calls.seen == []
    client.post("/grid/preferences/", content=SEARCHES, headers=login)
    assert _saved(client.get("/page", headers=login).text) == ["[&#34;alpha&#34;]"] * 2
    assert _saved(client.get("/page").text) == ["[]"] * 2

    # A function that names nobody wins over the middleware.
    app = type(app)()
    app.add_middleware(AuthenticationMiddleware, backend=_HeaderUser())
    client = _saved_page(app, calls, calls.user)
    assert _saved(client.get("/page", headers=login).text) == ["[]"] * 2


def test_without_a_store_nothing_is_read_or_saved(app: Starlette) -> None:
    calls = _Calls()
    GridView(app, guard=allow_all, current_user=calls.user)
    client = TestClient(app)
    for method, url, seen in DATA_ROUTES.values():
        calls.seen.clear()
        response = client.request(method, url, content=SEARCHES, headers={"x-user": "ada"})
        assert response.status_code == 200
        assert calls.seen == [name for name in seen if name not in ("get", "save")]


@pytest.mark.parametrize("url", ["/page", "/grid/preferences/"])
@pytest.mark.parametrize(
    ("user", "status"),
    [
        (Mock(return_value=7), 500),
        (Mock(side_effect=ValueError("no")), 500),
        (AsyncMock(side_effect=HTTPException(401)), 401),
    ],
)
def test_a_broken_user_function_is_not_an_anonymous_user(url: str, user: Mock, status: int) -> None:
    calls = _Calls()
    app = Starlette()
    _saved_page(app, calls, user)
    client = TestClient(app, raise_server_exceptions=False)
    method = "GET" if url == "/page" else "POST"
    response = client.request(method, url, content=SEARCHES)
    assert response.status_code == status
    assert calls.seen == []


HTMX = "https://cdn.jsdelivr.net/npm/htmx.org@2.0.4/dist/htmx.min.js"
FRAGMENT_PAGING = GridViewTablePagination(mode="fragment", fragment_endpoint="/f", total=99)


@pytest.mark.parametrize(
    ("block", "needed"),
    [
        (GridViewTable(id="t", pagination=FRAGMENT_PAGING), True),
        (GridViewTable(id="t", pagination=GridViewTablePagination(total=99)), False),
        (GridViewFilters(id="f", fragment_endpoint="/f", fragment_target="#t"), True),
        (GridViewFilters(id="f", facets=True), True),
        (GridViewFilters(id="f"), False),
        (GridViewNav(id="n", presentation="tree"), True),
        (GridViewNav(id="n"), False),
        (GridViewOverlay(id="o", spec=_spec(GridViewNav(id="n", presentation="tree"))), True),
    ],
)
def test_only_the_built_in_document_loads_htmx(block: GridViewBlock, needed: bool) -> None:
    spec = _spec(block)
    env = _env(host="{{ grid_view(spec) }}{{ grid_view_assets('js') }}")
    own = GridViewHostConfig(htmx_cdn_url="https://own.example/htmx.js")
    urls: list[list[str]] = []
    for config in (None, own):
        client = TestClient(_serve(GridView(Starlette(), config=config), spec))
        urls.append(_Page(client.get("/page").text).script_names)
    loaded = [[HTMX, CORE], ["https://own.example/htmx.js", CORE]]
    assert urls == (loaded if needed else [[CORE], [CORE]])

    grid = GridView(Starlette(), jinja_env=env)
    assert _Page(_serve_template(grid, spec).get("/page").text).script_names == [CORE]


@pytest.mark.parametrize(
    ("library", "url", "extra"),
    [
        ("weasyprint", DATA_ROUTES["pdf"][1], "grid-view-spec[pdf]"),
        ("xlsxwriter", DATA_ROUTES["xlsx"][1], "grid-view-spec[xlsx]"),
    ],
)
def test_missing_export_library_is_named(
    monkeypatch: pytest.MonkeyPatch, library: str, url: str, extra: str
) -> None:
    calls = _Calls()
    app = Starlette()
    GridView(app, guard=allow_all)
    monkeypatch.setitem(sys.modules, library, None)
    client = TestClient(app, raise_server_exceptions=False)
    response = client.get(url)
    assert response.status_code == 501
    assert extra in response.text
    assert calls.seen == []
    assert client.get(DATA_ROUTES["lazy"][1]).status_code == 200
    # An import error of the host's own builder is a server error.
    monkeypatch.undo()
    for register in (register_pdf_export, register_xlsx_export):
        register("report", Mock(side_effect=ImportError("pandas")))
    assert client.get(url).status_code == 500


@pytest.mark.parametrize(
    ("name", "header"),
    [
        ("May 2026.xlsx", 'attachment; filename="May 2026.xlsx"'),
        (
            "Звіт.xlsx",
            "attachment; filename=\"____.xlsx\"; filename*=UTF-8''%D0%97%D0%B2%D1%96%D1%82.xlsx",
        ),
        (
            'a"b\\c\r\nSet-Cookie: x=1.xlsx',
            'attachment; filename="a_b_c__Set-Cookie: x=1.xlsx"; '
            "filename*=UTF-8''a%22b%5Cc%0D%0ASet-Cookie%3A%20x%3D1.xlsx",
        ),
        ("\ud800.xlsx", "attachment; filename=\"_.xlsx\"; filename*=UTF-8''%3F.xlsx"),
    ],
)
def test_export_file_name_is_a_valid_header(name: str, header: str) -> None:
    job = GridViewExportJob(minimal_valid_spec(), ())
    register_xlsx_export("named", lambda host, ctx: job, filename_fn=lambda host, ctx, _: name)
    app = Starlette()
    GridView(app, guard=allow_all)
    response = TestClient(app).get("/grid/export/xlsx/?builder=named")
    assert response.headers["content-disposition"] == header
    assert "set-cookie" not in response.headers


def test_facet_source_of_the_orm_is_an_error() -> None:
    register_facet_source(
        "orm",
        FacetSource[object](
            schema=Mock(return_value=()), apply_filters=Mock(), column_field={"name": "name"}
        ),
    )
    app = Starlette()
    GridView(app, guard=allow_all)
    with pytest.raises(TypeError, match="'orm' must return a sequence of rows"):
        TestClient(app).get("/grid/filter-dictionary/?grid=orm&field=name")


def test_data_routes_answer_under_a_prefix_and_before_a_catch_all(app: Starlette) -> None:
    calls = _Calls()

    async def anything(request: Request) -> Response:
        routes = ("export_xlsx", "lazy", "filter_dictionary")
        params = {"builder": "report", "page": "report", "grid": "report", "field": "name"}
        urls = [grid.url_for(request, route, **params) for route in routes]
        return JSONResponse([*urls, grid.url_for(request, "grid_prefs")])

    _add_route(app, "/{path:path}", anything)
    grid = GridView(app, prefix="/ui", guard=allow_all)
    client = TestClient(_mounted(app))
    *data_urls, prefs_url = client.get("/tenant/urls").json()

    assert prefs_url == "/tenant/ui/preferences/"
    assert client.post(prefs_url, content=SEARCHES).json()["local_only"] is True
    for url in data_urls:
        assert url.startswith("/tenant/ui/")
        assert client.get(url).status_code == 200
    assert calls.seen == ["xlsx", "lazy", "facet"]
    if isinstance(app, FastAPI):
        assert list(app.openapi()["paths"]) == ["/{path}"]


@pytest.mark.parametrize("from_middleware", [False, True], ids=["current_user", "middleware"])
def test_a_builder_knows_the_user_without_a_preference_store(from_middleware: bool) -> None:
    found: list[str | None] = []

    def loader(host: GridViewHost, request: object) -> LazyPage:
        found.append(host.current_subject_id())
        return minimal_valid_spec(), (), minimal_valid_spec().blocks[0].id

    class Ada(AuthenticationBackend):
        async def authenticate(self, conn: HTTPConnection) -> tuple[AuthCredentials, BaseUser]:
            return AuthCredentials(), SimpleUser("ada")

    register_lazy_page_loader("who", loader)
    middleware = [Middleware(AuthenticationMiddleware, backend=Ada())] if from_middleware else []
    app = Starlette(middleware=middleware)
    user: CurrentUser | None = None if from_middleware else lambda request: "ada"
    GridView(app, guard=allow_all, current_user=user)
    response = TestClient(app).get("/grid/lazy/?page=who")

    assert response.status_code == 200, response.text
    assert found == ["ada"]
