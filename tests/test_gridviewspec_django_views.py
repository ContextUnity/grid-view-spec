"""Django backend views and search adapter tests."""

from __future__ import annotations

import json
import re
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from html import unescape
from pathlib import Path
from threading import Barrier
from typing import Literal
from unittest.mock import AsyncMock, Mock, patch

import pytest
from django.contrib.auth.models import AnonymousUser, User
from django.core.checks import run_checks
from django.core.exceptions import PermissionDenied
from django.core.management import call_command
from django.db import connections, router
from django.db.models import Model
from django.http import HttpRequest, HttpResponse, HttpResponseRedirect
from django.template import engines
from django.test import Client, RequestFactory
from django.urls import path
from jinja2 import Environment, PackageLoader
from pytest_django.fixtures import DjangoAssertNumQueries, SettingsWrapper
from pytest_django.plugin import DjangoDbBlocker

from grid_view_spec.backends.django.assets import (
    build_assets_context,
    mark_ag_grid_needed,
    mark_charts_needed,
    mark_filter_workspace_needed,
)
from grid_view_spec.backends.django.host import DjangoGridViewHost
from grid_view_spec.backends.django.lazy import clear_lazy_page_loaders, register_lazy_page_loader
from grid_view_spec.backends.django.models import GridPreference
from grid_view_spec.backends.django.prefs import DjangoOrmPrefs
from grid_view_spec.backends.django.search import ColumnSource, QuerySource
from grid_view_spec.backends.django.views import (
    column_filter_dictionary,
    django_host,
    export_pdf,
    export_xlsx,
    load_lazy_block,
    render_lazy_block_response,
    save_grid_prefs,
)
from grid_view_spec.export.registry import (
    GridViewExportJob,
    clear_xlsx_exports,
    register_xlsx_export,
)
from grid_view_spec.export.xlsx import XLSX_CONTENT_TYPE, XlsxReport, XlsxSheet
from grid_view_spec.hosts import lazy as shared_lazy
from grid_view_spec.hosts.memory import InMemoryHost
from grid_view_spec.render import render_grid_view_spec
from grid_view_spec.types.form import GridViewForm
from grid_view_spec.types.host import GridPrefs, GridViewHost, GridViewHostConfig
from grid_view_spec.types.json import RowDict
from grid_view_spec.types.layout import GridViewArea, GridViewLayout
from grid_view_spec.types.spec import GridViewSpec
from grid_view_spec.types.table_v2 import GridViewColumn, GridViewDataSource, GridViewTable
from grid_view_spec.types.toolbar import GridViewSearch, GridViewToolbar

pytestmark = pytest.mark.django_db


def _form_page(request: HttpRequest) -> HttpResponse:
    if request.method == "POST":
        return HttpResponse("saved")
    method = "get" if request.GET.get("method") == "get" else "post"
    form = GridViewForm(id="f", method=method, endpoint=request.GET.get("endpoint", ""))
    spec = GridViewSpec(
        id="p", blocks=(form,), layout=GridViewLayout(root=GridViewArea(id="r", blocks=("f",)))
    )
    return HttpResponse(render_grid_view_spec(spec, (), host=django_host(request)))


# A project can put the package views under its own paths; the guard goes with the view.
_VIEWS = {
    "pdf": export_pdf,
    "xlsx": export_xlsx,
    "lazy": load_lazy_block,
    "values": column_filter_dictionary,
    "save": save_grid_prefs,
}
urlpatterns = [path("form/", _form_page), *(path(f"my/{k}/", v) for k, v in _VIEWS.items())]
guard = Mock()
_GUARD = f"{__name__}.guard"


async def async_guard(request: HttpRequest) -> bool:
    return True


@pytest.mark.urls(__name__)
@pytest.mark.parametrize(
    ("setting", "answer", "status"),
    [
        (_GUARD, Mock(return_value=True), 0),
        (_GUARD, Mock(return_value=False), 403),
        (_GUARD, Mock(return_value=None), 403),
        (_GUARD, Mock(return_value=1), 403),
        (_GUARD, Mock(return_value=User(username="ada")), 403),
        (_GUARD, Mock(return_value=HttpResponseRedirect("/sign-in/")), 302),
        (_GUARD, Mock(side_effect=PermissionDenied), 403),
        (_GUARD, Mock(side_effect=ValueError), 500),
        (_GUARD, Mock(side_effect=AsyncMock(return_value=True)), 500),
        (f"{__name__}.async_guard", None, 500),
        (f"{__name__}.gaurd", None, 500),
        (f"{__name__}._VIEWS", None, 500),
        ("", None, 500),
        (None, None, 403),
    ],
)
def test_guard_decides_on_every_package_view(
    settings: SettingsWrapper,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
    setting: str | None,
    answer: Mock | None,
    status: int,
) -> None:
    settings.GRID_VIEW_SPEC_GUARD = setting
    settings.SESSION_ENGINE = "django.contrib.sessions.backends.signed_cookies"
    settings.MIDDLEWARE = [
        "django.contrib.sessions.middleware.SessionMiddleware",
        "django.contrib.auth.middleware.AuthenticationMiddleware",
    ]
    monkeypatch.setattr(f"{__name__}.guard", answer)
    monkeypatch.setattr("grid_view_spec.backends.django.views._access._logged", False)
    client = Client(raise_request_exception=False)
    client.force_login(User.objects.create_user(username="ada"))
    save = json.dumps({"grid_id": "records", "searches": ["a"]})

    open_status = {"pdf": 404, "xlsx": 404, "lazy": 400, "values": 404, "save": 200}
    for name in _VIEWS:
        wrong, method = ("GET", "POST") if name == "save" else ("POST", "GET")
        assert client.generic(wrong, f"/my/{name}/").status_code == 405, name
        response = client.generic(method, f"/my/{name}/", save, content_type="application/json")
        is_open = status == 0 or (setting is None and name == "save")
        assert response.status_code == (open_status[name] if is_open else status), name
        if status == 302:
            assert response.headers["Cache-Control"] == "private, no-store"
    assert GridPreference.objects.exists() == (status == 0 or setting is None)
    bad_name = setting not in (None, _GUARD)
    assert [error.id for error in run_checks()] == ["grid_view_spec.E001"] * bad_name
    warnings = [text for text in caplog.messages if "GRID_VIEW_SPEC_GUARD" in text]
    assert len(warnings) == (setting is None)


def test_host_template_has_the_context_of_its_request(
    settings: SettingsWrapper, tmp_path: Path
) -> None:
    (tmp_path / "own.html").write_text("{% csrf_token %}{{ request.path }}")
    settings.TEMPLATES = [{**settings.TEMPLATES[0], "DIRS": [str(tmp_path)]}]
    html = django_host(RequestFactory().get("/orders/")).render_host_template("own.html", {})
    assert re.search(r'name="csrfmiddlewaretoken" value="\w+">/orders/$', html)


def _csrf_token(client: Client, **query: str) -> str:
    found = re.search(
        r'<input type="hidden" name="csrfmiddlewaretoken" value="(\w+)">',
        client.get("/form/", query).content.decode(),
    )
    return found[1] if found else ""


@pytest.mark.urls(__name__)
def test_post_form_on_the_same_site_carries_the_csrf_token_of_its_user(
    settings: SettingsWrapper,
) -> None:
    settings.MIDDLEWARE = ["django.middleware.csrf.CsrfViewMiddleware"]
    ada, bob = Client(enforce_csrf_checks=True), Client(enforce_csrf_checks=True)
    token = _csrf_token(ada, endpoint="/form/")
    _csrf_token(bob)

    assert ada.post("/form/", {"csrfmiddlewaretoken": token}).content == b"saved"
    assert ada.post("/form/").status_code == 403
    assert bob.post("/form/", {"csrfmiddlewaretoken": token}).status_code == 403
    assert "Cookie" in ada.get("/form/")["Vary"]
    assert _csrf_token(ada, method="get") == ""
    for endpoint in ("https://evil.example/", "//evil.example/", "/\\evil.example/"):
        assert _csrf_token(ada, endpoint=endpoint) == ""


_STORED_PRESETS = {"name": {"visible": True}}
_STORED_SEARCHES = ("alpha",)


@pytest.mark.parametrize(
    ("follow_up", "presets", "searches"),
    [
        ({}, _STORED_PRESETS, _STORED_SEARCHES),
        ({"searches": ["beta"]}, _STORED_PRESETS, ("beta",)),
        ({"colPresets": {"wide": {}}}, {"wide": {}}, _STORED_SEARCHES),
        ({"searches": []}, _STORED_PRESETS, ()),
        ({"colPresets": {}}, {}, _STORED_SEARCHES),
    ],
    ids=["no-keys", "searches-only", "presets-only", "clear-searches", "clear-presets"],
)
def test_save_grid_prefs_uses_host_protocol(
    follow_up: dict[str, object],
    presets: dict[str, object],
    searches: tuple[str, ...],
) -> None:
    """The runtime posts each preference key on its own; an absent key keeps its value."""
    user = User.objects.create_user(username="prefs_user", password="pass")
    factory = RequestFactory()

    def save(payload: dict[str, object]) -> GridPrefs:
        body = json.dumps({"grid_id": "records", **payload})
        request = factory.post("/grid/prefs/", data=body, content_type="application/json")
        request.user = user
        response = save_grid_prefs(request)
        assert response.status_code == 200
        host = django_host(request)
        subject_id = host.current_subject_id()
        assert subject_id is not None
        return host.get_grid_prefs(subject_id, "records")

    prefs = save({"colPresets": _STORED_PRESETS, "searches": list(_STORED_SEARCHES)})
    name_preset = prefs.col_presets.get("name") or {}
    assert isinstance(name_preset, dict)
    assert name_preset.get("visible") is True
    assert prefs.searches == ("alpha",)

    prefs = save(follow_up)
    assert prefs.col_presets == presets
    assert prefs.searches == searches


class _FileRouter:
    def db_for_write(self, model: type[Model], **hints: object) -> str:
        return "file"


@pytest.fixture
def file_database(
    tmp_path: Path, django_db_blocker: DjangoDbBlocker, monkeypatch: pytest.MonkeyPatch
) -> Iterator[None]:
    """A database that each thread opens for itself, like the workers of a real server."""
    monkeypatch.setitem(
        connections.settings,
        "file",
        {**connections["default"].settings_dict, "NAME": tmp_path / "db"},
    )
    monkeypatch.setattr(router, "routers", [_FileRouter()])
    with django_db_blocker.unblock():
        call_command("migrate", database="file", verbosity=0)
        yield
        connections["file"].close()


def test_parallel_first_saves_keep_both_parts(file_database: None) -> None:
    user = User.objects.using("file").create(username="ada")
    request = RequestFactory().get("/")
    request.user = user
    store, barrier = DjangoOrmPrefs(request), Barrier(6)

    def save(part: int) -> None:
        # Without this, a busy disk makes a writer wait longer than SQLite's lock timeout.
        with connections["file"].cursor() as cursor:
            cursor.execute("PRAGMA synchronous = OFF")
        barrier.wait(timeout=30)
        for grid in range(10):
            if part % 2:
                store.save(str(user.pk), f"grid{grid}", searches=["alpha"])
            else:
                store.save(str(user.pk), f"grid{grid}", col_presets={"wide": []})
        connections["file"].close()

    with ThreadPoolExecutor(6) as pool:
        list(pool.map(save, range(6)))
    rows = GridPreference.objects.using("file").values_list("col_presets", "searches")
    assert list(rows) == [({"wide": []}, ["alpha"])] * 10


def test_a_save_is_one_statement_without_a_read(
    django_assert_num_queries: DjangoAssertNumQueries,
) -> None:
    user = User.objects.create_user(username="ada")
    request = RequestFactory().get("/")
    request.user = user
    host = django_host(request)
    with django_assert_num_queries(1):
        host.save_grid_prefs(str(user.pk), "records", searches=["alpha"])
    with django_assert_num_queries(0):
        host.save_grid_prefs(str(user.pk), "records")


def _deep(levels: int) -> dict[str, object]:
    """Nested lists, built without ``json.loads``: Python 3.11 refuses to read them."""
    value: list[object] = []
    for _ in range(levels):
        value = [value]
    return {"a": value}


@pytest.mark.parametrize(
    ("col_presets", "searches", "expected"),
    [
        ({"\ud800": []}, ["\ud800", "ok"], ('{"?":[]}', '["?","ok"]')),
        (["wrong"], None, ("{}", "[]")),
        (_deep(5000), ["ok"], ("{}", '["ok"]')),
    ],
    ids=["surrogate", "types", "nesting"],
)
@pytest.mark.parametrize("backend", ["simple", "ag_grid"])
def test_a_bad_stored_value_does_not_break_the_page(
    backend: Literal["simple", "ag_grid"],
    col_presets: object,
    searches: object,
    expected: tuple[str, str],
) -> None:
    host = InMemoryHost()
    stored = Mock(col_presets=col_presets, searches=searches)
    columns = (GridViewColumn(id="name", label="Name", field="name"),)
    table = GridViewTable(id="t", backend=backend, columns=columns, settings=("modal",))
    bar = GridViewToolbar(id="bar", search=GridViewSearch(bind="t"))
    layout = GridViewLayout(root=GridViewArea(id="root", blocks=("bar", "t")))
    spec = GridViewSpec(id="p", blocks=(bar, table), layout=layout)
    with patch.object(host, "get_grid_prefs", return_value=stored):
        page = render_grid_view_spec(spec, (), host=host)
    html = unescape(page.encode().decode())
    presets, saved = expected
    assert f"data-cm-saved-searches='{saved}'" in html
    start, end = ('data-cm-presets="', '"') if backend == "simple" else ('"presets":', "")
    assert f"{start}{presets}{end}" in html


def test_save_grid_prefs_anonymous_user() -> None:
    factory = RequestFactory()
    body = json.dumps(
        {
            "grid_id": "records",
            "colPresets": {"name": {"visible": True}},
        }
    )
    request = factory.post("/grid/prefs/", data=body, content_type="application/json")
    from django.contrib.auth.models import AnonymousUser

    request.user = AnonymousUser()
    response = save_grid_prefs(request)
    assert response.status_code == 200
    data = json.loads(response.content.decode())
    assert data.get("status") == "ok"
    assert data.get("local_only") is True


def test_grid_prefs_rejects_mismatched_subject_id() -> None:
    user = User.objects.create_user(username="other_user", password="pass")
    factory = RequestFactory()
    request = factory.get("/page/")
    request.user = user
    host = django_host(request)
    subject_id = host.current_subject_id()
    assert subject_id is not None
    wrong_subject = "999999"
    assert wrong_subject != subject_id
    prefs = host.get_grid_prefs(wrong_subject, "records")
    assert prefs.col_presets == {}
    assert prefs.searches == ()


def test_export_views_accept_host_parameter() -> None:
    from django.contrib.auth.models import AnonymousUser

    factory = RequestFactory()
    request = factory.get("/export/pdf/?builder=missing")
    request.user = AnonymousUser()
    host = DjangoGridViewHost(request)
    assert export_pdf(request, host=host).status_code == 404
    assert export_xlsx(request, host=host).status_code == 404

    grid_only = GridViewSpec(
        id="grid_only",
        blocks=(
            GridViewTable(
                id="records",
                backend="ag_grid",
                columns=(GridViewColumn(id="name", label="Name", field="name"),),
                datasource=GridViewDataSource(endpoint="/rows/"),
            ),
        ),
    )
    register_xlsx_export(
        "grid_only", lambda _host, _ctx: GridViewExportJob(spec=grid_only, rows=())
    )
    request = factory.get("/export/xlsx/?builder=grid_only")
    request.user = AnonymousUser()
    response = export_xlsx(request, host=host)
    assert response.status_code == 400
    assert isinstance(response, HttpResponse)
    assert b"simple table" in response.content
    clear_xlsx_exports()


def test_export_views_use_vnext_registry_entries() -> None:
    pytest.importorskip("weasyprint")
    from django.contrib.auth.models import AnonymousUser

    from grid_view_spec.backends.django.views import export_pdf
    from grid_view_spec.export.registry import (
        clear_pdf_exports,
        get_pdf_export,
        register_pdf_export,
    )
    from grid_view_spec.types.layout import GridViewArea, GridViewLayout
    from grid_view_spec.types.spec import GridViewSpec
    from grid_view_spec.types.table_v2 import GridViewColumn, GridViewTable

    spec = GridViewSpec(
        id="vnext-export",
        blocks=(
            GridViewTable(
                id="records",
                backend="simple",
                columns=(GridViewColumn(id="name", label="Name", field="name"),),
            ),
        ),
        layout=GridViewLayout(root=GridViewArea(id="root", blocks=("records",))),
    )

    def builder(host: object, ctx: object):
        from grid_view_spec.export.registry import GridViewExportJob

        _ = host
        _ = ctx
        return GridViewExportJob(
            spec=spec,
            rows=({"name": "VNext"},),
            table_id="records",
        )

    clear_pdf_exports()
    register_pdf_export("vnext-only", builder)
    assert get_pdf_export("vnext-only").builder is builder

    factory = RequestFactory()
    request = factory.get("/export/pdf/?builder=vnext-only")
    request.user = AnonymousUser()
    response = export_pdf(request, host=DjangoGridViewHost(request))
    assert response.status_code == 200
    assert response["Content-Type"].startswith("application/pdf")
    assert isinstance(response, HttpResponse)
    assert response.content.startswith(b"%PDF")
    clear_pdf_exports()


def test_load_lazy_block_renders_registered_page() -> None:
    from grid_view_spec.backends.django.lazy import (
        clear_lazy_page_loaders,
        register_lazy_page_loader,
    )
    from grid_view_spec.backends.django.views import load_lazy_block
    from grid_view_spec.types.layout import GridViewArea, GridViewLayout
    from grid_view_spec.types.spec import GridViewSpec
    from grid_view_spec.types.table_v2 import GridViewColumn, GridViewTable

    pytest.importorskip("jinja2")

    spec = GridViewSpec(
        id="lazy-page",
        blocks=(
            GridViewTable(
                id="records",
                backend="simple",
                columns=(GridViewColumn(id="name", label="Name", field="name"),),
            ),
        ),
        layout=GridViewLayout(root=GridViewArea(id="root", blocks=("records",))),
    )
    rows = ({"name": "LazyRow"},)

    def loader(
        host: object, request: object
    ) -> tuple[GridViewSpec, tuple[dict[str, str], ...], str]:
        _ = host
        _ = request
        return spec, rows, "records"

    clear_lazy_page_loaders()
    register_lazy_page_loader("demo", loader)
    request = RequestFactory().get("/lazy/?page=demo&block_id=records")
    response = load_lazy_block(request, host=DjangoGridViewHost(request))
    assert response.status_code == 200
    assert b"LazyRow" in response.content
    assert b'data-export-cols="name"' in response.content
    own = render_lazy_block_response(request, spec, rows, "records")
    assert own.content == response.content
    assert own.headers["Cache-Control"] == "private, no-store"
    clear_lazy_page_loaders()


def test_load_lazy_block_requires_page_parameter() -> None:
    from grid_view_spec.backends.django.views import load_lazy_block

    request = RequestFactory().get("/lazy/")
    response = load_lazy_block(request, host=DjangoGridViewHost(request))
    assert response.status_code == 400
    assert b"missing page query parameter" in response.content


def test_load_lazy_block_rejects_unknown_block_id() -> None:
    from grid_view_spec.backends.django.lazy import (
        clear_lazy_page_loaders,
        register_lazy_page_loader,
    )
    from grid_view_spec.backends.django.views import load_lazy_block
    from grid_view_spec.types.layout import GridViewArea, GridViewLayout
    from grid_view_spec.types.spec import GridViewSpec
    from grid_view_spec.types.table_v2 import GridViewColumn, GridViewTable

    spec = GridViewSpec(
        id="lazy-page",
        blocks=(
            GridViewTable(
                id="records",
                backend="simple",
                columns=(GridViewColumn(id="name", label="Name", field="name"),),
            ),
        ),
        layout=GridViewLayout(root=GridViewArea(id="root", blocks=("records",))),
    )

    def loader(host: object, request: object) -> tuple[GridViewSpec, tuple[()], str]:
        _ = host
        _ = request
        return spec, (), "records"

    clear_lazy_page_loaders()
    register_lazy_page_loader("demo", loader)
    request = RequestFactory().get("/lazy/", {"page": "demo", "block_id": "<script>x</script>"})
    response = load_lazy_block(request, host=DjangoGridViewHost(request))
    assert response.status_code == 400
    assert b"unknown block_id" in response.content
    assert response["Content-Type"] == "text/plain; charset=utf-8"
    clear_lazy_page_loaders()


_ORDERS = GridViewSpec(
    id="orders",
    blocks=(
        GridViewTable(
            id="records", columns=(GridViewColumn(id="name", label="Name", field="name"),)
        ),
    ),
)


@pytest.fixture
def order_pages() -> Iterator[None]:
    """``orders`` has a default block and reads ``days``; ``bare`` has no default block."""

    def orders(
        _host: GridViewHost, request: HttpRequest
    ) -> tuple[GridViewSpec, tuple[RowDict, ...], str]:
        days = int(request.GET.get("days", "1"))
        return _ORDERS, ({"name": f"day-{days}"},), "records"

    def bare(
        _host: GridViewHost, _request: HttpRequest
    ) -> tuple[GridViewSpec, tuple[RowDict, ...], str]:
        return _ORDERS, (), ""

    register_lazy_page_loader("orders", orders)
    register_lazy_page_loader("bare", bare)
    yield
    clear_lazy_page_loaders()
    clear_xlsx_exports()


@pytest.mark.parametrize(
    ("query", "status", "text"),
    [
        ("", 400, "missing page query parameter"),
        ("page=%20", 400, "missing page query parameter"),
        ("page=unknown", 404, ""),
        ("page=orders", 200, "day-1"),
        ("page=orders&block_id=records&days=7", 200, "day-7"),
        ("page=orders&block_id=other", 400, "unknown block_id: 'other'"),
        ("page=bare", 400, "lazy request requires block_id query parameter"),
        ("page=orders&days=x", 400, "invalid literal for int() with base 10: 'x'"),
    ],
)
def test_lazy_endpoint_answers(order_pages: None, query: str, status: int, text: str) -> None:
    response = Client().get(f"/grid/lazy/?{query}")
    assert response.status_code == status
    body = response.content.decode()
    assert body == text if status == 400 else text in body


_INVALID = {"status": "error", "message": "Invalid JSON"}
_NO_GRID = {"status": "error", "message": "Missing grid_id parameter"}


@pytest.mark.parametrize(
    ("body", "answer"),
    [
        (b"{", _INVALID),
        (b"", _INVALID),
        (b"[1]", _INVALID),
        (b'{"grid_id": "\xff"}', _INVALID),
        (b"[" * 200_000, _INVALID),
        (b'{"grid_id": "records", "searches": [' + b"1" * 5000 + b"]}", _INVALID),
        (b"{}", _NO_GRID),
        (b'{"grid_id": ""}', _NO_GRID),
        (b'{"grid_id": 7}', _NO_GRID),
    ],
    ids=["syntax", "empty", "array", "utf8", "nesting", "digits", "no-id", "empty-id", "int-id"],
)
def test_preferences_endpoint_rejects_malformed_bodies(body: bytes, answer: dict[str, str]) -> None:
    response = Client().post("/grid/preferences/", data=body, content_type="application/json")
    assert response.status_code == 400
    assert json.loads(response.content) == answer


def test_preferences_endpoint_drops_non_scalar_searches() -> None:
    user = User.objects.create_user(username="mixed", password="pass")
    payload = {"grid_id": "records", "searches": ["a", None, True, 2, 1.5, {"b": 1}, ["c"]]}
    request = RequestFactory().post("/", json.dumps(payload), "application/json")
    request.user = user
    assert json.loads(save_grid_prefs(request).content) == {"status": "ok"}
    prefs = django_host(request).get_grid_prefs(str(user.pk), "records")
    assert prefs.searches == ("a", None, True, 2, 1.5)


def test_asynchronous_callbacks_are_an_error(order_pages: None) -> None:
    shared_lazy.register_lazy_page_loader("async", AsyncMock(return_value=(_ORDERS, (), "")))
    register_xlsx_export("async", AsyncMock(return_value=GridViewExportJob(_ORDERS, ())))
    request = RequestFactory().get("/?page=async&builder=async")
    request.user = AnonymousUser()
    for view in (load_lazy_block, export_xlsx):
        with pytest.raises(TypeError, match="'async' is asynchronous"):
            view(request)


@pytest.mark.parametrize("prebuilt", [False, True])
def test_xlsx_endpoint_sends_a_named_workbook(order_pages: None, prebuilt: bool) -> None:
    """A prebuilt workbook needs no table in the spec."""
    job = (
        GridViewExportJob(
            GridViewSpec(id="orders"),
            (),
            prebuilt_xlsx=XlsxReport(sheets=[XlsxSheet(name="Data")]),
        )
        if prebuilt
        else GridViewExportJob(_ORDERS, ({"name": "day-1"},))
    )
    register_xlsx_export("daily", lambda _host, _ctx: job)
    request = RequestFactory().get("/", {"builder": "daily"})
    request.user = AnonymousUser()
    response = export_xlsx(request)
    assert isinstance(response, HttpResponse)
    assert response.status_code == 200
    assert response["Content-Type"] == XLSX_CONTENT_TYPE
    assert response["Content-Disposition"] == 'attachment; filename="daily_orders.xlsx"'
    assert response.content.startswith(b"PK")


@pytest.mark.parametrize(
    ("limit", "query", "status", "queries"),
    [(2, "", 400, 1), (2, "user-1", 200, 2), (3, "", 200, 2), (None, "", 200, 1)],
)
def test_an_export_of_a_queryset_obeys_the_row_limit(
    settings: SettingsWrapper,
    order_pages: None,
    django_assert_num_queries: DjangoAssertNumQueries,
    limit: int | None,
    query: str,
    status: int,
    queries: int,
) -> None:
    User.objects.bulk_create(User(username=f"user-{number}") for number in range(3))
    settings.GRID_VIEW_SPEC_MAX_ROWS = limit

    def row(user: User) -> RowDict:
        return {"name": user.username}

    source = QuerySource(User.objects.all(), {"name": ColumnSource("username")}, row)
    register_xlsx_export("users", lambda _host, _ctx: GridViewExportJob(_ORDERS, source))
    request = RequestFactory().get("/", {"builder": "users", "q": query})
    request.user = AnonymousUser()
    with django_assert_num_queries(queries):
        response = export_xlsx(request)
    assert isinstance(response, HttpResponse)
    assert response.status_code == status
    if status == 400:
        assert response.content == b"3 rows match; an export holds at most 2"


def test_a_host_has_the_limit_of_the_setting_or_its_own(settings: SettingsWrapper) -> None:
    settings.GRID_VIEW_SPEC_MAX_ROWS = 500
    request = RequestFactory().get("/")
    assert django_host(request).config.max_rows == 500
    for own in (7, 1_000_000, None):
        assert django_host(request, config=GridViewHostConfig(max_rows=own)).config.max_rows == own
    with pytest.raises(ValueError, match="above 0"):
        GridViewHostConfig(max_rows=0)


_CDN = "https://cdn.example/"


@pytest.mark.parametrize("own_parts", ["", "JS CSS THEME_CSS", "CSS THEME_CSS", "THEME_CSS"])
def test_asset_tags_load_in_order_once_in_both_engines(
    settings: SettingsWrapper, own_parts: str
) -> None:
    settings.GRID_VIEW_SPEC_ECHARTS_CDN_URL = f"{_CDN}echarts.js"
    own = "/static/grid_view_spec/"
    ag_grid = {
        "JS": f"{own}vendor/ag-grid-community.min.js",
        "CSS": f"{own}vendor/ag-grid.css",
        "THEME_CSS": f"{own}vendor/ag-theme-quartz.css",
    }
    for name in own_parts.split():
        ag_grid[name] = f"{_CDN}{name}"
        setting = "CDN" if name == "JS" else name
        setattr(settings, f"GRID_VIEW_SPEC_AG_GRID_{setting}_URL", ag_grid[name])
    urls = {
        "css": [
            f"{own}gridviewspec.min.css",
            f"{own}gridviewspec-filter-workspace.min.css",
            ag_grid["CSS"],
            ag_grid["THEME_CSS"],
            f"{own}gridviewspec-ag-grid-theme.min.css",
        ],
        "js": [
            ag_grid["JS"],
            f"{own}gridviewspec.min.js",
            f"{own}gridviewspec-filter-workspace.min.js",
            f"{own}gridviewspec-ag-grid.min.js",
            f"{_CDN}echarts.js",
            f"{own}gridviewspec-charts.min.js",
        ],
    }
    request = RequestFactory().get("/")
    mark_ag_grid_needed(request)
    mark_charts_needed(request)
    mark_filter_workspace_needed(request)
    jinja = Environment(loader=PackageLoader("grid_view_spec"), autoescape=True)
    for part, expected in urls.items():
        name = f"grid_view/assets/{part}.html"
        context = build_assets_context(request, part=part)
        html = engines["django"].get_template(name).render(context)
        tags = re.findall(r'<(?:link|script)[^>]* (?:href|src)="([^"?]+)', html)
        assert tags == expected
        assert jinja.get_template(name).render(context).split() == html.split()
        repeated = build_assets_context(request, part=part)
        assert engines["django"].get_template(name).render(repeated).strip() == ""


@pytest.mark.parametrize(
    "parts", ["js", "js ag_grid", "ag_grid js", "ag_grid", "ag_grid js ag_grid js"]
)
def test_ag_grid_loads_once_on_a_page(parts: str) -> None:
    request = RequestFactory().get("/")
    mark_ag_grid_needed(request)
    tags = "".join(f"{{% grid_view_spec_assets part='{part}' %}}" for part in parts.split())
    html = engines["django"].from_string(f"{{% load grid_view_spec %}}{tags}").render({}, request)
    scripts = re.findall(r'<script src="[^"]*/([^"?/]+)', html)
    core = ["gridviewspec.min.js"] if "js" in parts.split() else []
    assert sorted(scripts) == sorted(
        ["ag-grid-community.min.js", "gridviewspec-ag-grid.min.js", *core]
    )


def test_an_unknown_asset_part_is_an_error() -> None:
    with pytest.raises(ValueError, match="'styles'"):
        build_assets_context(None, part="styles")


@pytest.mark.parametrize("stored", [5, "alpha", {"alpha": 1}, [["alpha"], "ok"]])
def test_a_hand_edited_preference_row_does_not_break_the_page(stored: object) -> None:
    user = User.objects.create_user(username="ada")
    GridPreference.objects.create(user=user, grid_id="records", col_presets=stored, searches=stored)
    request = RequestFactory().get("/")
    request.user = user
    bar = GridViewToolbar(id="bar", search=GridViewSearch(bind="records"))
    layout = GridViewLayout(root=GridViewArea(id="root", blocks=("bar",)))
    spec = GridViewSpec(id="p", blocks=(bar, *_ORDERS.blocks), layout=layout)
    html = unescape(render_grid_view_spec(spec, (), host=django_host(request)))
    saved = '["ok"]' if isinstance(stored, list) else "[]"
    assert f"data-cm-saved-searches='{saved}'" in html
