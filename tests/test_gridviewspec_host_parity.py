"""One table of export, lazy, dictionary, and preference requests for every bundled host."""

from __future__ import annotations

import io
import json
import sys
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

import pytest
from django.contrib.auth.models import AnonymousUser, User
from django.core.cache import cache
from django.core.exceptions import BadRequest
from django.http import HttpRequest, HttpResponseBase
from django.template import RequestContext, Template
from django.test import Client, RequestFactory
from fastapi import FastAPI
from jinja2 import Environment, PackageLoader
from openpyxl import load_workbook
from pytest_django.fixtures import SettingsWrapper
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import Response
from starlette.testclient import TestClient
from weasyprint.urls import URLFetcherResponse

from grid_view_spec.backends.django.export import DjangoExportContext
from grid_view_spec.backends.starlette import GridView, StarletteExportContext
from grid_view_spec.export.context import ExportContextLike
from grid_view_spec.export.html import register_export_template_dir
from grid_view_spec.export.payload import GridViewExportPayload
from grid_view_spec.export.pdf.backends import UrlFetcher, WeasyPrintBackend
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
from grid_view_spec.search import QueryPlan, RowPage
from grid_view_spec.search.facet_registry import (
    FacetSource,
    clear_facet_sources,
    register_facet_source,
)
from grid_view_spec.types.content import GridViewTemplate
from grid_view_spec.types.filters_v2 import GridViewFilter
from grid_view_spec.types.host import GridViewHost, GridViewHostConfig
from grid_view_spec.types.json import RowDict
from grid_view_spec.types.spec import GridViewSpec
from grid_view_spec.types.table_v2 import GridViewColumn, GridViewDataSource, GridViewTable
from grid_view_spec.types.toolbar import GridViewSearch, GridViewToolbar

pytestmark = pytest.mark.django_db

COLUMNS = (GridViewColumn(id="name", label="Name", field="name"),)
ORDERS = GridViewSpec(
    id="orders",
    blocks=(
        GridViewToolbar(id="bar", search=GridViewSearch(bind="records")),
        GridViewTable(id="records", columns=COLUMNS, settings=("drawer",)),
        # A file that the Django and the Jinja2 environment both find.
        GridViewTemplate(
            id="file",
            template="grid_view/assets/css.html",
            context={"include": True, "assets": {"stylesheets": [{"url": "/a&b.css"}]}},
        ),
    ),
)
AG_GRID_ONLY = GridViewSpec(
    id="ag",
    blocks=(
        GridViewTable(
            id="records",
            backend="ag_grid",
            columns=COLUMNS,
            datasource=GridViewDataSource(endpoint="/rows/"),
        ),
    ),
)
STATUS = GridViewFilter(id="status", label="Status", param="st", type="select")
FACET_ROWS: tuple[RowDict, ...] = (
    {"status": "paid", "city": "b"},
    {"status": "new", "city": "A"},
    {"status": "New", "city": "b"},
)


def _params(request: object, name: str) -> list[str]:
    if isinstance(request, HttpRequest):
        return request.GET.getlist(name)
    assert isinstance(request, Request)
    return request.query_params.getlist(name)


def _build_orders(_host: GridViewHost, ctx: ExportContextLike) -> GridViewExportJob:
    assert isinstance(ctx, (DjangoExportContext, StarletteExportContext))
    if ctx.query.get("fail"):
        raise ValueError("a builder error is not a bad request")
    statuses = "+".join(_params(ctx.request, "status"))
    return GridViewExportJob(ORDERS, ({"name": statuses}, {"name": ctx.query.get("status", "")}))


def _build_ag_grid(_host: GridViewHost, _ctx: ExportContextLike) -> GridViewExportJob:
    return GridViewExportJob(AG_GRID_ONLY, ())


def _build_closed(_host: GridViewHost, _ctx: ExportContextLike) -> GridViewExportJob:
    columns = (
        GridViewColumn(id="name", label="Name", field="name", hidden=True),
        GridViewColumn(id="note", label="Note", field="note", exportable=False),
    )
    spec = GridViewSpec(id="closed", blocks=(GridViewTable(id="records", columns=columns),))
    return GridViewExportJob(spec, ({"name": "secret", "note": "secret"},))


def _build_lost(_host: GridViewHost, _ctx: ExportContextLike) -> GridViewExportJob:
    return GridViewExportJob(ORDERS, ({"name": "secret"},), table_id="recrods")


class _ManyOrders:
    """A source with too many rows; an export must not read one of them."""

    def count(self, _plan: QueryPlan, /) -> int:
        return 1_000_001

    def rows(self, _plan: QueryPlan, /) -> Iterator[RowDict]:
        raise AssertionError("the export reads a row")


def _build_many(_host: GridViewHost, _ctx: ExportContextLike) -> GridViewExportJob:
    return GridViewExportJob(ORDERS, _ManyOrders())


def _build_page(_host: GridViewHost, _ctx: ExportContextLike) -> GridViewExportJob:
    return GridViewExportJob(ORDERS, RowPage(({"name": "one"},), total=2))


def _file_name(_host: GridViewHost, ctx: ExportContextLike, payload: GridViewExportPayload) -> str:
    return f"{ctx.subtitle}-{payload.spec.id}.file"


def _load_orders(_host: GridViewHost, request: object) -> LazyPage:
    days = int((_params(request, "days") or ["1"])[0])
    return ORDERS, ({"name": f"<day-{days}>"},), "records"


def _load_table(_host: GridViewHost, _request: object) -> LazyPage:
    return GridViewSpec(id="table", blocks=ORDERS.blocks[1:2]), (), "records"


def _load_bare(_host: GridViewHost, _request: object) -> LazyPage:
    return ORDERS, (), ""


def _facet_rows(request: object, exclude: str | None) -> Sequence[RowDict]:
    wanted = [] if exclude == "st" else _params(request, "st")
    return [row for row in FACET_ROWS if not wanted or row["status"] in wanted]


def _register(asynchronous: bool) -> None:
    """Register the host functions, or asynchronous versions of the same functions."""

    async def orders_async(host: GridViewHost, ctx: ExportContextLike) -> GridViewExportJob:
        return _build_orders(host, ctx)

    async def ag_grid_async(host: GridViewHost, ctx: ExportContextLike) -> GridViewExportJob:
        return _build_ag_grid(host, ctx)

    async def load_async(host: GridViewHost, request: object) -> LazyPage:
        return _load_orders(host, request)

    orders = orders_async if asynchronous else _build_orders
    register_pdf_export("orders", orders)
    register_pdf_export("named", orders, filename_fn=_file_name)
    register_xlsx_export("orders", orders)
    register_pdf_export("closed", _build_closed)
    register_pdf_export("many", _build_many)
    register_pdf_export("page", _build_page)
    register_pdf_export("lost", _build_lost)
    register_xlsx_export("lost", _build_lost)
    register_xlsx_export("closed", _build_closed)
    register_xlsx_export("named", orders, filename_fn=_file_name)
    register_xlsx_export("ag", ag_grid_async if asynchronous else _build_ag_grid)
    register_lazy_page_loader("orders", load_async if asynchronous else _load_orders)
    register_lazy_page_loader("bare", _load_bare)
    register_lazy_page_loader("table", _load_table)
    register_facet_source(
        "orders",
        FacetSource[object](
            schema=lambda _request: (STATUS,),
            apply_filters=_facet_rows,
            field_for=lambda filter_def: filter_def.id,
            column_field={"town": "city"},
        ),
    )


@dataclass(frozen=True)
class Call:
    url: str
    status: int
    has: str = ""
    json: object = None
    cells: tuple[str, ...] = ()
    disposition: str = ""
    method: str = "GET"
    body: bytes = b""
    user: str = ""


def _save(status: int, answer: object, *, user: str = "", **payload: object) -> Call:
    body = json.dumps(payload).encode()
    return Call("/grid/preferences/", status, json=answer, method="POST", body=body, user=user)


BODY_LIMIT = 2_621_440  # the documented number, not the constant of the package


def _post(body: bytes, status: int, message: str) -> Call:
    answer = {"status": "error", "message": message}
    return Call("/grid/preferences/", status, json=answer, method="POST", body=body, user="ada")


SAVED = {"status": "ok"}
LOCAL_ONLY = {
    "status": "ok",
    "local_only": True,
    "message": "Anonymous user: preferences saved in browser localStorage",
}
BAR = "/grid/lazy/?page=orders&block_id=bar"
RECORDS = "/grid/lazy/?page=orders&block_id=records"
TABLE = "/grid/lazy/?page=table&block_id=records"  # without a toolbar that asks for its searches
VALUES = "/grid/filter-dictionary/?grid=orders"
MARKUP = "%3Cb%3E"

PDF = "/grid/export/pdf/?builder=orders"
ORDER_ROWS = "/grid/export/xlsx/?builder=orders&status=new&status=paid"
NAME_UP = "%5B%7B%22colId%22%3A%22name%22%2C%22sort%22%3A%22asc%22%7D%5D"

SCENARIOS: dict[str, list[Call]] = {
    "xlsx": [
        Call(
            "/grid/export/xlsx/?builder=orders&status=new&status=paid",
            200,
            cells=("Name", "new+paid", "new"),
            disposition='attachment; filename="orders_orders.xlsx"',
        ),
        Call(
            "/grid/export/xlsx/?builder=named&subtitle=May",
            200,
            disposition='attachment; filename="May-orders.file"',
        ),
        Call(
            "/grid/export/xlsx/?builder=named&subtitle=%D0%97%0D%0A%22",
            200,
            disposition='attachment; filename="____-orders.file"; '
            "filename*=UTF-8''%D0%97%0D%0A%22-orders.file",
        ),
        Call(f"{ORDER_ROWS}&q=-paid", 200, json=[['Search: "-paid"'], [None], ["Name"], ["new"]]),
        Call(f"{ORDER_ROWS}&sort={NAME_UP}", 200, json=[["Name"], ["new"], ["new+paid"]]),
        Call(f"{ORDER_ROWS}&sort=[5]", 400, has="sort: not a list"),
        Call("/grid/export/xlsx/?builder=ag", 400, has="simple table"),
        Call("/grid/export/xlsx/?builder=lost", 400, has="no simple table 'recrods'"),
        Call("/grid/export/xlsx/?builder=closed", 400, has="'records' has no exportable column"),
        Call("/grid/export/xlsx/?builder=orders&fail=1", 500),
        Call(f"/grid/export/xlsx/?builder={MARKUP}", 404, has="<b>"),
        Call("/grid/export/xlsx/", 404),
        Call("/grid/export/xlsx/?builder=orders", 405, method="POST"),
        Call("/grid/export/xlsx/?builder=orders", 405, method="HEAD"),
    ],
    "pdf": [
        Call(
            "/grid/export/pdf/?builder=orders",
            200,
            disposition='inline; filename="orders_orders.pdf"',
        ),
        Call(
            "/grid/export/pdf/?builder=named&subtitle=May",
            200,
            disposition='inline; filename="May-orders.file"',
        ),
        Call(
            "/grid/export/pdf/?builder=named&subtitle=%D0%97%22",
            200,
            disposition='inline; filename="__-orders.file"; '
            "filename*=UTF-8''%D0%97%22-orders.file",
        ),
        Call("/grid/export/pdf/?builder=orders&fail=1", 500),
        Call("/grid/export/pdf/?builder=ag", 404),
        Call("/grid/export/pdf/?builder=many", 400, has="1000001 rows match"),
        Call("/grid/export/pdf/?builder=page", 500),  # a part of the rows is no export
        Call(f"{PDF}&col_q=%7B%22name%22:%22%5Cud800%22%7D", 400, has="col_q: invalid JSON"),
        Call("/grid/export/pdf/?builder=lost", 400, has="no simple table 'recrods'"),
        Call("/grid/export/pdf/?builder=closed", 400, has="'records' has no exportable column"),
    ],
    "lazy": [
        Call("/grid/lazy/?page=orders", 200, has="&lt;day-1&gt;"),
        Call("/grid/lazy/?page=orders", 200, has='data-cm-preferences-url="/grid/preferences/"'),
        Call("/grid/lazy/?page=orders&block_id=records&days=7", 200, has="&lt;day-7&gt;"),
        Call("/grid/lazy/?page=orders&export_cols=name", 200, has='data-export-cols="name"'),
        Call("/grid/lazy/?page=orders&block_id=file", 200, has='href="/a&amp;b.css"'),
        # Every host keeps the last value of a repeated parameter for the search box.
        Call(f"{BAR}&q=first&q=last", 200, has='value="last"'),
        Call(f"{TABLE}&col_q=%7B%22name%22:5%7D", 400, has="name: not a filter"),
        Call("/grid/lazy/", 400, has="missing page query parameter"),
        Call("/grid/lazy/?page=%20", 400, has="missing page query parameter"),
        Call(f"/grid/lazy/?page={MARKUP}", 404, has="<b>"),
        Call(f"/grid/lazy/?page=orders&block_id={MARKUP}", 400, has="unknown block_id: '<b>'"),
        Call("/grid/lazy/?page=bare", 400, has="lazy request requires block_id query parameter"),
        Call("/grid/lazy/?page=orders&days=x", 400, has="invalid literal for int()"),
        Call("/grid/lazy/?page=orders", 405, method="POST"),
    ],
    "filter-dictionary": [
        Call(
            f"{VALUES}&field=town",
            200,
            json={"values": [{"value": "A", "count": 1}, {"value": "b", "count": 2}]},
        ),
        Call(f"{VALUES}&field=town&st=new", 200, json={"values": [{"value": "A", "count": 1}]}),
        Call(
            "/grid/filter-dictionary/?grid=orders&field=status&st=paid",
            200,
            json={
                "values": [
                    {"value": "new", "count": 1},
                    {"value": "New", "count": 1},
                    {"value": "paid", "count": 1},
                ]
            },
        ),
        Call(f"/grid/filter-dictionary/?grid={MARKUP}&field=town", 404, has="<b>"),
        Call("/grid/filter-dictionary/?grid_id=orders&field=town", 404),
        Call(f"{VALUES}&field={MARKUP}", 400, has="declares no field '<b>'"),
        Call(f"{VALUES}&field=city", 400, has="declares no field 'city'"),  # the path of "town"
        Call(VALUES, 400, has="missing field"),
        Call(VALUES, 405, method="POST"),
    ],
    "preferences": [
        _save(200, LOCAL_ONLY, grid_id="records", searches=["nobody"]),
        _save(200, SAVED, user="ada", grid_id="records", searches=["alpha"]),
        _save(200, SAVED, user="ada", grid_id="records", colPresets={"wide": {}}),
        Call(BAR, 200, has="data-cm-saved-searches='[&#34;alpha&#34;]'", user="ada"),
        Call(BAR, 200, has="data-cm-saved-searches='[]'", user="bob"),
        Call(BAR, 200, has="data-cm-saved-searches='[]'"),
        _save(400, {"status": "error", "message": "Missing grid_id parameter"}, user="ada"),
        Call(
            "/grid/preferences/",
            400,
            json={"status": "error", "message": "Invalid JSON"},
            method="POST",
            body=b"[" * 200_000,
            user="ada",
        ),
        *(
            _post(body, 400, "Invalid JSON")
            for body in (
                b'{"grid_id":"records","searches":["\\ud800"]}',
                b'{"grid_id":"records","colPresets":{"\\ud800":[]}}',
                b'{"grid_id":"records","searches":["\\u0000"]}',
                b'{"grid_id":"records","colPresets":{"a":NaN}}',
                b'{"grid_id":"records","colPresets":{"a":1e999}}',
                b'{"grid_id":"records","colPresets":{"a":' + b"9" * 5000 + b"}}",
                b'{"grid_id":"records","colPresets":' + b'{"a":' * 200 + b"1" + b"}" * 201,
                b'{"grid_id":"records","searches":["\xff"]}',
            )
        ),
        _post(b'{"grid_id":"records"}'.ljust(BODY_LIMIT + 1), 413, "Request body is too large"),
        # A refused save and a save without a part change nothing.
        _save(200, SAVED, user="ada", grid_id="records"),
        Call(BAR, 200, has="data-cm-saved-searches='[&#34;alpha&#34;]'", user="ada"),
        Call(RECORDS, 200, has='data-cm-presets="{&#34;wide&#34;:{}}"', user="ada"),
        Call(TABLE, 200, has='data-cm-presets="{&#34;wide&#34;:{}}"', user="ada"),
        Call(RECORDS, 200, has='data-cm-presets="{}"', user="bob"),
        Call(RECORDS, 200, has='data-cm-presets="{}"'),
        _save(200, SAVED, user="ada", grid_id="records", colPresets={}, searches=["\\u0000"]),
        Call(RECORDS, 200, has='data-cm-presets="{}"', user="ada"),
        Call(BAR, 200, has="data-cm-saved-searches='[&#34;\\\\u0000&#34;]'", user="ada"),
        _save(200, SAVED, user="ada", grid_id="ї" * 100, searches=["a"]),
        _save(
            400,
            {"status": "error", "message": "grid_id is longer than 100 characters"},
            user="ada",
            grid_id="ї" * 101,
        ),
        _save(400, {"status": "error", "message": "Missing grid_id parameter"}, grid_id=""),
        Call(
            "/grid/preferences/",
            200,
            json=SAVED,
            method="POST",
            body=b'{"grid_id":"records"}'.ljust(BODY_LIMIT),
            user="ada",
        ),
        Call("/grid/preferences/", 405),
    ],
}


@dataclass(frozen=True)
class Answer:
    status: int
    disposition: str
    content: object
    content_type: str = ""
    cache: str = ""


def _answer(status: int, headers: Mapping[str, str], body: bytes) -> Answer:
    """The parts that must match; the pages for 405 and 500 belong to the framework."""
    if status in (405, 500):
        return Answer(status, "", None)
    content_type = headers["content-type"]
    content: object
    if "json" in content_type:
        content = json.loads(body)
    elif "spreadsheet" in content_type:
        sheet = load_workbook(io.BytesIO(body)).worksheets[0]
        content = [[cell.value for cell in row] for row in sheet.iter_rows()]
    elif "pdf" in content_type:
        content = body[:5]
    else:
        content = body.decode()
    disposition = headers.get("content-disposition", "")
    return Answer(status, disposition, content, content_type, headers.get("cache-control", ""))


def user_from_header(
    get_response: Callable[[HttpRequest], HttpResponseBase],
) -> Callable[[HttpRequest], HttpResponseBase]:
    """Django middleware: the user that the ``X-User`` header names."""

    def middleware(request: HttpRequest) -> HttpResponseBase:
        name = request.headers.get("X-User")
        request.user = User.objects.get(username=name) if name else AnonymousUser()
        return get_response(request)

    return middleware


def _ask_django(call: Call) -> Answer:
    client = Client(raise_request_exception=False)
    headers = {"X-User": call.user} if call.user else {}
    response = client.generic(
        call.method, call.url, call.body, content_type="application/json", headers=headers
    )
    return _answer(response.status_code, response.headers, response.content)


def _asgi_client(app: Starlette) -> Callable[[Call], Answer]:
    GridView(
        app,
        guard=allow_all,
        jinja_env=Environment(  # Django keeps the last line break of a file
            loader=PackageLoader("grid_view_spec"), autoescape=True, keep_trailing_newline=True
        ),
        preferences=MemoryPrefs(),
        current_user=lambda request: request.headers.get("x-user"),
    )
    client = TestClient(app, raise_server_exceptions=False)

    def ask(call: Call) -> Answer:
        headers = {"x-user": call.user} if call.user else {}
        response = client.request(call.method, call.url, content=call.body, headers=headers)
        return _answer(response.status_code, response.headers, response.content)

    return ask


@pytest.fixture
def hosts(settings: SettingsWrapper) -> Iterator[None]:
    settings.MIDDLEWARE = [f"{__name__}.user_from_header"]
    settings.ALLOWED_HOSTS = ["*"]
    settings.DATA_UPLOAD_MAX_MEMORY_SIZE = 10  # the package has its own limit
    for name in ("ada", "bob"):
        User.objects.create_user(username=name, password="pass")
    cache.clear()  # the Django export throttle
    yield
    clear_pdf_exports()
    clear_xlsx_exports()
    clear_lazy_page_loaders()
    clear_facet_sources()
    cache.clear()


@pytest.mark.parametrize("name", SCENARIOS)
def test_every_host_gives_the_same_answers(hosts: None, name: str) -> None:
    calls = SCENARIOS[name]
    _register(asynchronous=False)
    expected = [_ask_django(call) for call in calls]
    for call, answer in zip(calls, expected, strict=True):
        assert answer.status == call.status, call.url
        assert call.has in str(answer.content), call.url
        assert call.json is None or answer.content == call.json, call.url
        assert call.disposition in answer.disposition, call.url
        assert all(cell in str(answer.content) for cell in call.cells), call.url
        if answer.status not in (405, 500):
            assert answer.cache == "private, no-store", call.url
        if answer.status >= 400:
            assert "html" not in answer.content_type, call.url

    for app in (Starlette(), FastAPI()):
        ask = _asgi_client(app)
        assert [ask(call) for call in calls] == expected
    _register(asynchronous=True)
    ask = _asgi_client(Starlette())
    assert [ask(call) for call in calls] == expected


def test_a_page_with_a_wrong_filter_is_a_bad_request() -> None:
    url = "/page?col_q=[]"
    spec = GridViewSpec(id="table", blocks=ORDERS.blocks[1:2])
    app = Starlette()
    grid = GridView(app)

    async def page(request: Request) -> Response:
        return grid.page(request, spec=spec)

    app.router.add_route("/page", page)
    response = TestClient(app).get(url)
    assert (response.status_code, response.text) == (400, "col_q: not an object")
    assert response.headers["cache-control"] == "private, no-store"

    template = Template("{% load grid_view_spec %}{% render_grid_view_spec spec rows %}")
    with pytest.raises(BadRequest, match="col_q: not an object"):
        template.render(RequestContext(RequestFactory().get(url), {"spec": spec, "rows": ()}))


@pytest.mark.parametrize("library", ["weasyprint", "xlsxwriter"])
def test_a_missing_export_library_is_named_before_the_builder_runs(
    hosts: None, monkeypatch: pytest.MonkeyPatch, library: str
) -> None:
    _register(asynchronous=False)
    kind = "pdf" if library == "weasyprint" else "xlsx"
    call = Call(f"/grid/export/{kind}/?builder=orders&fail=1", 501)
    monkeypatch.setitem(sys.modules, library, None)
    answer = _ask_django(call)
    assert answer.status == 501
    assert f"grid-view-spec[{kind}]" in str(answer.content)
    assert _asgi_client(Starlette())(call) == answer


def test_pdf_has_the_title_language_and_own_source_of_its_request(
    hosts: None, settings: SettingsWrapper, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings.LANGUAGE_CODE = "uk"
    (tmp_path / "logo.html").write_text(
        "{{ language_code }}|{{ title }}<link rel=attachment href=app:logo>"
    )
    monkeypatch.setattr("grid_view_spec.export.html._EXTRA_TEMPLATE_DIRS", [])
    register_export_template_dir(str(tmp_path))
    pages: list[str] = []
    render = WeasyPrintBackend.render_html

    def spy(self: WeasyPrintBackend, html: str, *, url_fetcher: UrlFetcher | None = None) -> bytes:
        pages.append(html.partition("<")[0])
        return render(self, html, url_fetcher=url_fetcher)

    monkeypatch.setattr(WeasyPrintBackend, "render_html", spy)
    asked: list[str] = []

    def source(url: str) -> URLFetcherResponse:
        asked.append(url)
        return URLFetcherResponse(url, "logo", {"Content-Type": "text/plain"})

    register_pdf_export("own", _build_orders, template="logo.html", url_fetcher=source)
    register_pdf_export("other", _build_orders, template="logo.html")
    app = Starlette()
    grid_host = GridViewHostConfig(default_locale="uk")
    GridView(app, guard=allow_all, config=grid_host)
    for client in (Client(), TestClient(app)):
        for builder, count in (("own", 1), ("other", 0)):
            asked.clear()
            pages.clear()
            url = f"/grid/export/pdf/?builder={builder}"
            assert b"/EmbeddedFile" in client.get(f"{url}&title=May").content or not count
            assert asked == ["app:logo"] * count
            client.get(url)
            assert pages == ["uk|May", "uk|orders"]
