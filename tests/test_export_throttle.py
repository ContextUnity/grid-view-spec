"""The export limit over HTTP: who shares a counter, and what takes a slot."""

from __future__ import annotations

import time
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest.mock import Mock

import pytest
from django.contrib.auth.models import User
from django.core.cache import cache
from django.core.cache.backends.locmem import LocMemCache
from django.core.checks import run_checks
from django.http import HttpRequest
from django.test import Client
from pytest_django.fixtures import SettingsWrapper

from grid_view_spec.export.registry import (
    GridViewExportJob,
    clear_pdf_exports,
    clear_xlsx_exports,
    register_pdf_export,
    register_xlsx_export,
)
from grid_view_spec.types.spec import GridViewSpec
from grid_view_spec.types.table_v2 import GridViewColumn, GridViewTable

_LONG = "Звіт" * 100
_SPEC = GridViewSpec(
    id="orders",
    blocks=(GridViewTable(id="t", columns=(GridViewColumn(id="n", label="N", field="n"),)),),
)


def tenant(request: HttpRequest) -> str:
    return request.headers["X-Tenant"]


def number(request: HttpRequest) -> object:
    return 7


@pytest.fixture(autouse=True)
def exports(settings: SettingsWrapper) -> Iterator[None]:
    settings.SESSION_ENGINE = "django.contrib.sessions.backends.cache"
    settings.ALLOWED_HOSTS = ["*"]
    cache.clear()
    for builder in ("orders", _LONG):
        register_xlsx_export(builder, lambda _host, _ctx: GridViewExportJob(_SPEC, ()))
    register_pdf_export("orders", lambda _host, _ctx: GridViewExportJob(_SPEC, ()))
    yield
    clear_xlsx_exports()
    clear_pdf_exports()
    cache.clear()


def _export(client: Client, builder: str = "orders", kind: str = "xlsx") -> int:
    response = client.get(f"/grid/export/{kind}/", {"builder": builder})
    if response.status_code == 429:
        assert response.content == b"Too many export requests"
        assert response.headers["Content-Type"] == "text/plain; charset=utf-8"
    return response.status_code


class SlowCache(LocMemCache):
    """Answers after a delay, like a cache server, so that parallel requests overlap."""

    def get(self, key: str, default: object = None, version: int | None = None) -> object:
        value: object = super().get(key, default, version)
        time.sleep(0.01)
        return value


def _visitor(name: str) -> Client:
    """Two visitors of one kind: ``user-a`` and ``user-b``, ``session-a`` and ``session-b``, ..."""
    kind, _, which = name.partition("-")
    client = Client(raise_request_exception=False, REMOTE_ADDR="10.0.0.1")
    if kind == "user":
        client.force_login(User.objects.get_or_create(username=which)[0])
    elif kind in ("session", "signed"):
        session = client.session
        session["cart"] = which
        session.save()
        client.cookies["sessionid"] = session.session_key or ""
    elif kind == "cookie":
        client.cookies["sessionid"] = which * 32
    elif kind == "address":
        client.defaults["REMOTE_ADDR"] = f"10.0.1.{ord(which)}"
    elif kind == "socket":
        client.defaults["REMOTE_ADDR"] = ""
    elif kind == "forwarded":
        client.defaults["HTTP_X_FORWARDED_FOR"] = which
    elif kind == "tenant":
        client.defaults["HTTP_X_TENANT"] = which
    return client


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("first", "second", "key", "shared"),
    [
        ("user-a", "user-b", None, False),
        ("user-a", "user-a", None, True),
        ("session-a", "session-b", None, False),
        ("signed-a", "signed-b", None, True),  # the server cannot tell which ones it issued last
        ("session-a", "nobody", None, False),
        ("address-a", "address-b", None, False),
        ("cookie-a", "cookie-b", None, True),
        ("cookie-a", "nobody", None, True),
        ("forwarded-a", "forwarded-b", None, True),
        ("socket-a", "socket-b", None, True),
        ("tenant-a", "tenant-b", "tenant", False),
        ("tenant-a", "tenant-a", "tenant", True),
    ],
)
def test_each_visitor_has_an_own_limit(
    settings: SettingsWrapper, first: str, second: str, key: str | None, shared: bool
) -> None:
    settings.MIDDLEWARE = ["django.contrib.sessions.middleware.SessionMiddleware"]
    if first.startswith("user"):
        settings.MIDDLEWARE += ["django.contrib.auth.middleware.AuthenticationMiddleware"]
    if first.startswith("signed"):
        settings.SESSION_ENGINE = "django.contrib.sessions.backends.signed_cookies"
    settings.GRID_VIEW_SPEC_EXPORT_LIMIT_KEY = key and f"{__name__}.{key}"
    client = _visitor(first)
    assert [_export(client) for _ in range(6)] == [200] * 5 + [429]
    assert _export(_visitor(second)) == (429 if shared else 200)


@pytest.mark.parametrize("key", [f"{__name__}.tenant", f"{__name__}.number", f"{__name__}.tennant"])
def test_a_broken_key_function_never_opens_an_unlimited_export(
    settings: SettingsWrapper, key: str
) -> None:
    settings.GRID_VIEW_SPEC_EXPORT_LIMIT_KEY = key
    assert _export(Client(raise_request_exception=False)) == 500  # no X-Tenant header
    errors = ["grid_view_spec.E002"] if key.endswith("tennant") else []
    assert [error.id for error in run_checks()] == errors


@pytest.mark.filterwarnings("error::django.core.cache.CacheKeyWarning")
def test_a_slot_belongs_to_one_builder_and_format(
    settings: SettingsWrapper, monkeypatch: pytest.MonkeyPatch
) -> None:
    """There is no middleware here: neither a user nor a session on the request."""
    client = Client(raise_request_exception=False)
    monkeypatch.setattr("grid_view_spec.hosts.guard.allow_all", Mock(return_value=False))
    assert [_export(client) for _ in range(6)] == [403] * 6
    monkeypatch.undo()
    monkeypatch.setattr("grid_view_spec.hosts.export.find_spec", Mock(return_value=None))
    for kind in ("pdf", "xlsx"):
        assert [_export(client, kind=kind) for _ in range(6)] == [501] * 6
    monkeypatch.undo()
    assert [_export(client, "nothing") for _ in range(6)] == [404] * 6
    names = ("orders", " orders", "orders ", " orders ", "orders", " orders")
    assert [_export(client, name) for name in names] == [200] * 5 + [429]
    assert _export(client, _LONG) == 200
    assert _export(client, kind="pdf") == 200


def test_a_slot_is_free_again_after_sixty_seconds(monkeypatch: pytest.MonkeyPatch) -> None:
    client, start = Client(), time.time()

    def export_at(second: int) -> int:
        monkeypatch.setattr(time, "time", lambda: start + second)
        return _export(client)

    seconds = [0, 30, 31, 32, 33, 59, 61, 62, 91]
    assert [export_at(second) for second in seconds] == [200] * 5 + [429, 200, 429, 200]


def test_parallel_requests_cannot_take_the_same_slot(settings: SettingsWrapper) -> None:
    settings.CACHES = {"default": {"BACKEND": f"{__name__}.SlowCache"}}
    barrier = Barrier(6)

    def export(address: str) -> int:
        client = Client(REMOTE_ADDR=address)
        barrier.wait(timeout=30)
        return _export(client)

    with ThreadPoolExecutor(6) as pool:
        for visitor in range(20):
            statuses = sorted(pool.map(export, [f"10.0.2.{visitor}"] * 6))
            assert statuses == [200] * 5 + [429]
