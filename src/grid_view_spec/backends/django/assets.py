"""Django asset plan → ``<link>`` / ``<script>`` emission for GridViewSpec pages."""

from __future__ import annotations

from django.http import HttpRequest
from django.templatetags.static import static
from grid_view_spec.backends.django import conf
from grid_view_spec.backends.django.host import DjangoGridViewHost
from grid_view_spec.hosts.assets import AssetTagPlan, grid_view_asset_version, required_bundles
from grid_view_spec.hosts.base import ROUTE_GRID_PREFS
from grid_view_spec.i18n import get_js_i18n_catalog
from grid_view_spec.render.block_registry import (
    AG_GRID_PLUGINS_BUNDLE_ID,
    CHARTS_BUNDLE_ID,
    FILTER_WORKSPACE_BUNDLE_ID,
)
from grid_view_spec.types.host import data_locale
from grid_view_spec.types.spec import GridViewSpec

# Request flags set by ``render_grid_view_spec``; read by ``grid_view_spec_assets``.
AG_GRID_REQUEST_FLAG = "_grid_view_spec_needs_ag_grid"
CHARTS_REQUEST_FLAG = "_grid_view_spec_needs_charts"
FILTER_WORKSPACE_REQUEST_FLAG = "_grid_view_spec_needs_filter_workspace"

_ASSETS_CSS_FLAG = "_grid_view_spec_assets_css_emitted"
_ASSETS_JS_FLAG = "_grid_view_spec_assets_js_emitted"
_AG_GRID_JS_FLAG = "_grid_view_spec_ag_grid_js_emitted"

_BUNDLE_FLAGS = {
    AG_GRID_PLUGINS_BUNDLE_ID: AG_GRID_REQUEST_FLAG,
    CHARTS_BUNDLE_ID: CHARTS_REQUEST_FLAG,
    FILTER_WORKSPACE_BUNDLE_ID: FILTER_WORKSPACE_REQUEST_FLAG,
}

__all__ = [
    "AG_GRID_REQUEST_FLAG",
    "CHARTS_REQUEST_FLAG",
    "FILTER_WORKSPACE_REQUEST_FLAG",
    "build_assets_context",
    "mark_ag_grid_needed",
    "mark_assets_from_spec",
    "mark_charts_needed",
    "mark_filter_workspace_needed",
]


def mark_ag_grid_needed(request: object) -> None:
    setattr(request, AG_GRID_REQUEST_FLAG, True)


def mark_charts_needed(request: object) -> None:
    setattr(request, CHARTS_REQUEST_FLAG, True)


def mark_filter_workspace_needed(request: object) -> None:
    setattr(request, FILTER_WORKSPACE_REQUEST_FLAG, True)


def mark_assets_from_spec(request: object, spec: GridViewSpec) -> None:
    """Mark optional bundle requirements on ``request`` before template ``<head>`` renders."""
    for bundle in required_bundles([spec]):
        setattr(request, _BUNDLE_FLAGS[bundle], True)


def _first_use(request: object | None, flag: str) -> bool:
    """Whether the tags of ``flag`` are new on this page; without a request they always are."""
    if getattr(request, flag, False):
        return False
    if request is not None:
        setattr(request, flag, True)
    return True


def build_assets_context(
    request: object | None,
    *,
    part: str,
    force_core: bool = False,
    force_ag_grid: bool = False,
    force_charts: bool = False,
) -> dict[str, object]:
    """Build the context of ``templates/grid_view/assets`` for one part of the page."""
    bundles = {name for name, flag in _BUNDLE_FLAGS.items() if getattr(request, flag, False)}
    if force_ag_grid:
        bundles.add(AG_GRID_PLUGINS_BUNDLE_ID)
    if force_charts:
        bundles.add(CHARTS_BUNDLE_ID)

    if part == "css":
        include = _first_use(request, _ASSETS_CSS_FLAG)
    elif part == "ag_grid":
        include = AG_GRID_PLUGINS_BUNDLE_ID in bundles and _first_use(request, _AG_GRID_JS_FLAG)
    elif part != "js":
        raise ValueError(f"grid_view_spec_assets part must be 'css', 'js' or 'ag_grid': {part!r}")
    else:
        include = _first_use(request, _ASSETS_JS_FLAG) and (
            force_core or request is not None or bool(bundles)
        )
        if include and AG_GRID_PLUGINS_BUNDLE_ID in bundles:
            if not _first_use(request, _AG_GRID_JS_FLAG):
                bundles.remove(AG_GRID_PLUGINS_BUNDLE_ID)
    if not include:
        return {}

    host = DjangoGridViewHost(HttpRequest())  # the URL and the labels do not depend on the request
    plan = AssetTagPlan(
        bundles=frozenset(bundles),
        static_url=static,
        echarts_url=conf.echarts_url(),
        preferences_url=host.url_for(ROUTE_GRID_PREFS),
        ag_grid=conf.ag_grid_urls(),
        version=grid_view_asset_version(),
    )
    context: dict[str, object] = {"assets": plan, "include": True, "include_scripts": True}
    if part == "js":
        context["page_config"] = plan.page_config(get_js_i18n_catalog(host), data_locale(host))
    return context
