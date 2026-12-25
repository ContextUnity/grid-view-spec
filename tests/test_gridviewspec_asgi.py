"""GridView on real Starlette and FastAPI applications: pages, assets, fragments, templates."""

from __future__ import annotations

import re
import threading
from collections.abc import Awaitable, Callable
from concurrent.futures import ThreadPoolExecutor
from contextvars import ContextVar
from dataclasses import replace
from html.parser import HTMLParser
from unittest.mock import AsyncMock, Mock

import pytest
from django.test import RequestFactory
from fastapi import FastAPI
from jinja2 import DictLoader, Environment, TemplateNotFound
from jinja2.nativetypes import NativeEnvironment
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import HTMLResponse, Response
from starlette.routing import Mount, NoMatchFound, Route
from starlette.testclient import TestClient
from starlette.types import ASGIApp, Receive, Scope, Send

from grid_view_spec.backends.django.host import DjangoGridViewHost
from grid_view_spec.backends.fastapi import GridView, mount_page
from grid_view_spec.backends.starlette.routes import page_route
from grid_view_spec.backends.starlette.static import grid_static_mount
from grid_view_spec.mcp.fixtures import (
    ag_grid_table_spec,
    department_summary_spec,
    minimal_valid_spec,
    template_file_block_spec,
)
from grid_view_spec.types.content import GridViewTemplate
from grid_view_spec.types.filters_v2 import GridViewFilters
from grid_view_spec.types.header import GridViewHeader
from grid_view_spec.types.host import GridViewHost, GridViewHostConfig
from grid_view_spec.types.json import RowDict
from grid_view_spec.types.layout import GridViewArea, GridViewLayout
from grid_view_spec.types.overlay import GridViewOverlay
from grid_view_spec.types.spec import GridViewBlock, GridViewSpec
from grid_view_spec.types.table_v2 import GridViewColumn, GridViewTable

Endpoint = Callable[[Request], Awaitable[Response]]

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
    def manifest(self) -> dict[str, str]:
        """String values that the inline script gives to the browser runtime."""
        pairs = re.findall(r"(\w+)\s*[:=]\s*'([^']*)'", self.html)
        return {
            name: re.sub(r"\\u([0-9A-F]{4})", lambda m: chr(int(m[1], 16)), value)
            for name, value in pairs
        }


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


def _serve_template(grid: GridView, **context: object) -> TestClient:
    """Serve the host template ``host.html`` at ``/page`` with ``context`` and the request."""

    async def page(request: Request) -> Response:
        assert grid.jinja_env is not None
        template = grid.jinja_env.get_template("host.html")
        return HTMLResponse(template.render({**context, "request": request}))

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
    assert page_html.manifest["preferencesUrl"] == f"{prefix}/ui/grid/preferences/"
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


def test_runtime_manifest_and_configured_library_urls() -> None:
    config = GridViewHostConfig(
        ag_grid_cdn_url="https://cdn.example/ag'grid.js?a=1&b=</script>",
        echarts_cdn_url="https://cdn.example/echarts.js",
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
    manifest = {name: url.partition("?v=")[0] for name, url in pages["default"].manifest.items()}

    assert {name: manifest[name] for name in manifest if name != "searches"} == {
        "preferencesUrl": "/grid/preferences/",
        "agGridCdn": f"{static}/{AG_GRID}",
        "agGridPlugin": f"{static}/{AG_GRID_PLUGINS}",
        "chartsCdn": ECHARTS,
        "chartsPlugin": f"{static}/{CHARTS}",
        "filterWorkspacePlugin": f"{static}/{WORKSPACE}",
        "filterWorkspaceCss": f"{static}/gridviewspec-filter-workspace.min.css",
    }
    assert pages["cdn"].manifest["agGridCdn"] == config.ag_grid_cdn_url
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
        host="{{ grid_view_assets('css', spec) }}|{{ grid_view(spec, rows) }}|"
        "{{ grid_view_assets('js', spec) }}"
    )
    grid = GridView(app, jinja_env=env)
    spec = department_summary_spec()
    rows: tuple[RowDict, ...] = ({"name": "<b>"},)
    parts = _serve_template(grid, spec=spec, rows=rows).get("/page").text.split("|", 1)
    css, rest = parts
    other = Starlette()
    page = TestClient(_serve(GridView(other), spec, rows)).get("/page").text

    assert css.strip() in page
    assert _Page(css + rest).script_names == _Page(page).script_names
    body = rest[: rest.index("window.GridView = ")].rpartition("|")[0]
    assert body.strip() in page


def test_template_assets_are_emitted_once_and_completed_later() -> None:
    env = _env(
        host="{{ grid_view_assets('css', a, b) }}{{ grid_view_assets('css', a) }}"
        "{{ grid_view(a) }}{{ grid_view(b) }}{% include 'tail.html' %}",
        tail="{{ grid_view_assets('js', a, b) }}{{ grid_view_assets('js', c) }}"
        "{{ grid_view_assets('js', a, c) }}",
    )
    grid = GridView(Starlette(), jinja_env=env, csp_nonce=lambda request: "n1")
    a, b, c = minimal_valid_spec(), ag_grid_table_spec(), department_summary_spec()
    client = _serve_template(grid, a=a, b=b, c=c)

    for _ in range(2):  # the emitted state belongs to one request
        page = _Page(client.get("/page").text)
        assert page.script_names == [AG_GRID, CORE, AG_GRID_PLUGINS, ECHARTS, CHARTS]
        assert len(set(page.stylesheets)) == len(page.stylesheets) == 4
        assert page.html.count("window.GridViewI18n =") == 1
        assert {s.get("nonce") for s in page.scripts if s.get("type") is None} == {"n1"}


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
    called = _serve_template(GridView(Starlette(), jinja_env=env), spec=spec)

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


class _NoncePolicy:
    """Set a nonce on the request and answer with a policy that names it."""

    def __init__(self, app: ASGIApp) -> None:
        self._app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        scope.setdefault("state", {})["csp_nonce"] = 'n"1'
        await self._app(scope, receive, send)


def test_every_emitted_script_carries_the_request_nonce(app: Starlette) -> None:
    def nonce(request: Request) -> str:
        return request.state.csp_nonce

    app.add_middleware(_NoncePolicy)
    spec = _spec(*department_summary_spec().blocks, *ag_grid_table_spec().blocks)
    page = _Page(TestClient(_serve(GridView(app, csp_nonce=nonce), spec)).get("/page").text)
    plain = TestClient(_serve(GridView(Starlette()), spec)).get("/page").text

    # A JSON data block is not executed, so a script policy does not apply to it.
    executable = [script for script in page.scripts if script.get("type") != "application/json"]
    assert [script for script in executable if "src" not in script]
    assert {script.get("nonce") for script in executable} == {'n"1'}
    assert "nonce" not in plain


@pytest.mark.parametrize(
    ("option", "callback", "error"),
    [
        ("csp_nonce", Mock(return_value=""), "csp_nonce returned an empty nonce"),
        ("csp_nonce", Mock(return_value=" "), "csp_nonce returned an empty nonce"),
        ("csp_nonce", Mock(return_value=None), "csp_nonce must return a string, not NoneType"),
        ("csp_nonce", AsyncMock(return_value="n1"), "csp_nonce is asynchronous"),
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
        "host.html": "{{ grid_view_assets('css', spec) }}{{ grid_view(spec) }}"
        "{{ grid_view_assets('js', spec) }}",
        "note.html": "7",
    }
    kind = NativeEnvironment if option == "template" else Environment
    spec = _spec(FILE_BLOCK, *minimal_valid_spec().blocks)

    def grid() -> GridView:
        return GridView(
            Starlette(),
            jinja_env=kind(loader=DictLoader(names)),
            translate=callback if option == "translate" else None,
            csp_nonce=callback if option == "csp_nonce" else None,
        )

    for client in (TestClient(_serve(grid(), spec)), _serve_template(grid(), spec=spec)):
        with pytest.raises((TypeError, ValueError), match=error):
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
    env = _env(
        host="{{ grid_view(spec) }}",
        shell="{{ grid_view(spec) }}{{ grid_view_assets('js', spec) }}",
        block="{% set spec = request.state.spec %}{% include 'shell.html' %}",
    )
    outer = GridView(Starlette(), jinja_env=env, csp_nonce=lambda request: "outer")
    child = GridView(Starlette(), jinja_env=env, prefix="/child-grid")
    spec = _settings_spec()
    _serve_template(outer, spec=spec)
    _serve_template(child, spec=spec)

    async def by_parent(request: Request) -> Response:
        return outer.page(request, spec=spec)

    async def parent_shell(request: Request) -> Response:
        # A context value does not replace the functions either.
        context = {"grid_view": str, "grid_view_assets": str}
        return outer.page(request, spec=spec, template="shell.html", context=context)

    async def parent_block(request: Request) -> Response:
        request.state.spec = spec
        block = GridViewTemplate(id="tpl", template="block.html")
        return outer.fragment(request, spec=_spec(block), block_id="tpl")

    async def by_child(request: Request) -> Response:
        return child.page(request, spec=spec)

    child.app.add_route("/by-parent", by_parent)
    child.app.add_route("/parent-shell", parent_shell)
    child.app.add_route("/parent-block", parent_block)
    outer.app.add_route("/by-child", by_child)
    outer.app.mount("/child", child.app)
    client = TestClient(outer.app)

    def prefs(url: str) -> list[str]:
        return _Page(client.get(url).text).prefs_urls

    assert prefs("/page") == ["/grid/preferences/"]
    assert prefs("/child/page") == ["/child/child-grid/preferences/"]
    assert prefs("/child/by-parent") == ["/grid/preferences/"]
    for url in ("/child/parent-shell", "/child/parent-block"):
        page = _Page(client.get(url).text)
        assert page.prefs_urls == ["/grid/preferences/"]
        assert page.manifest["preferencesUrl"] == "/grid/preferences/"
        assert [script.get("nonce") for script in page.scripts] == ["outer"] * 3
    with pytest.raises(RuntimeError, match="did not come through the application"):
        client.get("/by-child")
    with pytest.raises(RuntimeError, match="need the 'request'"):
        env.get_template("host.html").render(spec=spec)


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
        "{{ grid_view_assets('css', spec) }}{{ grid_view(spec, rows) }}"
        "{{ grid_view_assets('js', spec) }}"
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
        return grid.page(request, spec=minimal_valid_spec(), context={"nav": "orders"})

    _add_route(app, "/no-template", no_template)
    _add_route(app, "/page", page)
    app.add_exception_handler(ZeroDivisionError, failed)
    with TestClient(app) as client:
        html = client.get("/page").text
        after_error = client.get("/page?fail=1").text
        with pytest.raises(ValueError, match="context needs a template"):
            client.get("/no-template")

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
    # Loaders and builders get the host; until they run on ASGI, the renderer stands in for them.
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
        _serve_template(grid).get("/page")


@pytest.mark.parametrize("rows", [({"name": "Ada"},), lambda: ({"name": "Ada"},)])
def test_existing_helpers_keep_working(
    rows: tuple[RowDict, ...] | Callable[[], tuple[RowDict, ...]],
) -> None:
    fastapi = FastAPI(routes=[grid_static_mount()])
    mount_page(fastapi, "/page", spec=minimal_valid_spec(), rows=rows)

    route = Route("/page", page_route(minimal_valid_spec(), rows))
    starlette = Starlette(routes=[route, grid_static_mount()])
    for client in (TestClient(fastapi), TestClient(starlette)):
        html = client.get("/page").text
        assert "Ada" in html
        assert "<!DOCTYPE" not in html
        assert client.get(f"/static/grid_view_spec/{CORE}").status_code == 200
