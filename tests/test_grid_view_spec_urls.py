"""Addresses of the package routes for every way to mount them."""

from __future__ import annotations

import re
from types import ModuleType

import pytest
from django.core.exceptions import ImproperlyConfigured
from django.http import HttpRequest, HttpResponse
from django.template import engines
from django.urls import URLPattern, URLResolver, include, path
from pytest_django.fixtures import SettingsWrapper

from grid_view_spec.backends.django.host import DjangoGridViewHost
from grid_view_spec.backends.django.views import export_pdf
from grid_view_spec.types.actions import GridViewActions, GridViewExportAction
from grid_view_spec.types.blocks import GridViewBlock
from grid_view_spec.types.layout import GridViewArea, GridViewLayout
from grid_view_spec.types.lazy import GridViewLazyBlock, GridViewLazyDefaults
from grid_view_spec.types.spec import GridViewConfig, GridViewSpec
from grid_view_spec.types.table_v2 import GridViewTable

_URLS = "grid_view_spec.backends.django.urls"
_ROUTES = {
    "grid_prefs": "grid/preferences/",
    "export_pdf": "grid/export/pdf/",
    "export_xlsx": "grid/export/xlsx/",
    "lazy": "grid/lazy/",
    "filter_dictionary": "grid/filter-dictionary/",
}


def _own(request: HttpRequest) -> HttpResponse:
    return HttpResponse()


def _nested(name: str, *routes: URLPattern | URLResolver) -> URLResolver:
    return path(f"{name}/", include((list(routes), name)))


def _mount(settings: SettingsWrapper, *routes: URLPattern | URLResolver) -> None:
    urls = ModuleType("project_urls")
    urls.__dict__["urlpatterns"] = routes
    settings.ROOT_URLCONF = urls


@pytest.mark.parametrize(
    ("routes", "namespace", "prefix"),
    [
        ([path("", include(_URLS))], None, "/"),
        ([path("api/", include(_URLS))], None, "/api/"),
        ([path("lazy/", _own, name="lazy"), path("", include(_URLS))], None, "/"),
        ([path("", include(_URLS, namespace="second"))], None, "/"),
        ([path("", include(_URLS, namespace="second"))], "second", "/"),
        ([_nested("shop", path("", include(_URLS)))], "shop:grid_view_spec", "/shop/"),
        (
            [_nested("shop", _nested("back", path("", include(_URLS))))],
            "shop:back:grid_view_spec",
            "/shop/back/",
        ),
    ],
)
def test_every_route_has_its_address(
    settings: SettingsWrapper,
    routes: list[URLPattern | URLResolver],
    namespace: str | None,
    prefix: str,
) -> None:
    _mount(settings, *routes)
    settings.GRID_VIEW_SPEC_URL_NAMESPACE = namespace
    host = DjangoGridViewHost(HttpRequest())
    assert {route: host.url_for(route) for route in _ROUTES} == {
        route: prefix + address for route, address in _ROUTES.items()
    }
    assert host.url_for("export_pdf", q="a b", builder="x") == (
        f"{prefix}grid/export/pdf/?builder=x&q=a+b"
    )
    with pytest.raises(ImproperlyConfigured, match="'reports'"):
        host.url_for("reports")


def test_a_project_can_choose_its_own_paths(settings: SettingsWrapper) -> None:
    _mount(settings, path("api/", include(([path("pdf/", export_pdf, name="export_pdf")], "gvs"))))
    settings.GRID_VIEW_SPEC_URL_NAMESPACE = "gvs"
    assert DjangoGridViewHost(HttpRequest()).url_for("export_pdf") == "/api/pdf/"


@pytest.mark.parametrize("mounted", ["nothing", "other namespace"])
@pytest.mark.parametrize(
    ("block", "route"),
    [
        (GridViewTable(id="b"), None),
        (GridViewTable(id="b", lazy=GridViewLazyBlock(endpoint="/own/")), None),
        (GridViewTable(id="b", lazy=GridViewLazyBlock(endpoint="")), "lazy"),
        (
            GridViewActions(id="b", items=(GridViewExportAction(id="x", label="X", format="pdf"),)),
            "export_pdf",
        ),
    ],
)
def test_a_page_never_links_to_a_route_that_is_not_mounted(
    settings: SettingsWrapper, mounted: str, block: GridViewBlock, route: str | None
) -> None:
    routes = [] if mounted == "nothing" else [_nested("shop", path("", include(_URLS)))]
    _mount(settings, *routes)
    layout = GridViewLayout(root=GridViewArea(id="root", blocks=("b",)))
    config = GridViewConfig(lazy=GridViewLazyDefaults(enabled=True))
    spec = GridViewSpec(id="p", blocks=(block,), layout=layout, config=config)
    page = engines["django"].from_string(
        "{% load grid_view_spec %}{% render_grid_view_spec spec %}{% grid_view_spec_assets %}"
    )
    if route:
        with pytest.raises(ImproperlyConfigured, match=f"{route}.*GRID_VIEW_SPEC_URL_NAMESPACE"):
            page.render({"spec": spec}, HttpRequest())
        return
    html = page.render({"spec": spec}, HttpRequest())
    assert 'src="/static/' in html and "/grid/" not in html
    assert re.search(r'"preferencesUrl": ?""', html)
