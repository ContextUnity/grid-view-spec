"""Django asset plan → ``<link>`` / ``<script>`` emission for GridViewSpec pages."""

from __future__ import annotations

from django.templatetags.static import static
from django.utils.safestring import SafeString, mark_safe
from grid_view_spec.hosts.assets import AgGridUrls, AssetTagPlan, grid_view_asset_version
from grid_view_spec.render.block_registry import (
    AG_GRID_BUNDLE_IDS,
    AG_GRID_PLUGINS_BUNDLE_ID,
    CHARTS_BUNDLE_ID,
    CORE_BUNDLE_ID,
    FILTER_WORKSPACE_BUNDLE_ID,
    blocks_require_ag_grid,
    blocks_require_charts,
    blocks_require_filter_workspace,
)
from grid_view_spec.types.spec import GridViewSpec
from grid_view_spec.validate.refs import build_block_index

# Request flags set by ``render_grid_view_spec``; read by ``grid_view_spec_assets``.
AG_GRID_REQUEST_FLAG = "_grid_view_spec_needs_ag_grid"
CHARTS_REQUEST_FLAG = "_grid_view_spec_needs_charts"
FILTER_WORKSPACE_REQUEST_FLAG = "_grid_view_spec_needs_filter_workspace"

_ASSETS_CSS_FLAG = "_grid_view_spec_assets_css_emitted"
_ASSETS_JS_FLAG = "_grid_view_spec_assets_js_emitted"
_AG_GRID_JS_SUPPLEMENT_FLAG = "_grid_view_spec_ag_grid_js_emitted"

__all__ = [
    "AG_GRID_REQUEST_FLAG",
    "CHARTS_REQUEST_FLAG",
    "FILTER_WORKSPACE_REQUEST_FLAG",
    "build_assets_context",
    "grid_view_asset_version",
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
    blocks = tuple(build_block_index(spec).values())
    if blocks_require_ag_grid(blocks):
        mark_ag_grid_needed(request)
    if blocks_require_charts(blocks):
        mark_charts_needed(request)
    if blocks_require_filter_workspace(blocks):
        mark_filter_workspace_needed(request)


def _request_flag(request: object | None, name: str) -> bool:
    if request is None:
        return False
    return bool(getattr(request, name, False))


def _asset_tag_plan(
    *, ag_grid: bool = False, charts: bool = False, filter_workspace: bool = False, version: str
) -> AssetTagPlan:
    from grid_view_spec.backends.django import conf
    from grid_view_spec.backends.django.grid_preferences import grid_preferences_url

    needed = {
        AG_GRID_PLUGINS_BUNDLE_ID: ag_grid,
        CHARTS_BUNDLE_ID: charts,
        FILTER_WORKSPACE_BUNDLE_ID: filter_workspace,
    }
    configured = AgGridUrls(conf.ag_grid_cdn_url(), *conf.ag_grid_stylesheet_urls())
    return AssetTagPlan(
        bundles=frozenset(bundle for bundle, wanted in needed.items() if wanted),
        static_url=static,
        echarts_url=conf.echarts_cdn_url(),
        preferences_url=grid_preferences_url(),
        ag_grid=None if conf.ag_grid_stylesheets_bundled() else configured,
        version=version,
    )


def build_assets_context(
    request: object | None,
    *,
    part: str,
    force_core: bool = False,
    force_ag_grid: bool = False,
    force_charts: bool = False,
) -> dict[str, SafeString | str | bool | tuple[str, ...] | AssetTagPlan]:
    """Build inclusion-tag context for CSS or JS asset partials.

    The package templates render ``assets``; the other keys serve project overrides.
    """
    from grid_view_spec.backends.django.conf import (
        ag_grid_cdn_url,
        ag_grid_stylesheet_urls,
        ag_grid_stylesheets_bundled,
        echarts_cdn_url,
    )
    from grid_view_spec.backends.django.grid_preferences import grid_preferences_url
    from grid_view_spec.backends.django.i18n import get_js_i18n_catalog_json

    if part == "css":
        if request is not None and getattr(request, _ASSETS_CSS_FLAG, False):
            return {
                "include": False,
                "load_ag_grid": False,
                "load_filter_workspace": False,
                "ag_grid_css_url": "",
                "ag_grid_theme_css_url": "",
                "grid_view_asset_version": grid_view_asset_version(),
            }
        if request is not None:
            setattr(request, _ASSETS_CSS_FLAG, True)
        load_ag_grid_css = force_ag_grid or _request_flag(request, AG_GRID_REQUEST_FLAG)
        load_workspace_css = _request_flag(request, FILTER_WORKSPACE_REQUEST_FLAG)
        version = grid_view_asset_version()
        ag_grid_css, ag_grid_theme_css = ("", "")
        if load_ag_grid_css:
            from grid_view_spec.backends.django.conf import ag_grid_stylesheet_urls

            ag_grid_css, ag_grid_theme_css = ag_grid_stylesheet_urls()
        return {
            "include": True,
            "assets": _asset_tag_plan(
                ag_grid=load_ag_grid_css, filter_workspace=load_workspace_css, version=version
            ),
            "load_ag_grid": load_ag_grid_css,
            "load_filter_workspace": load_workspace_css,
            "ag_grid_bundled": ag_grid_stylesheets_bundled(),
            "ag_grid_css_url": ag_grid_css,
            "ag_grid_theme_css_url": ag_grid_theme_css,
            "grid_view_asset_version": version,
        }

    if part == "ag_grid":
        load_ag_grid = force_ag_grid or _request_flag(request, AG_GRID_REQUEST_FLAG)
        empty_ag_grid: dict[str, SafeString | str | bool | tuple[str, ...] | AssetTagPlan] = {
            "include_scripts": False,
            "load_ag_grid": False,
            "ag_grid_bundled": False,
            "ag_grid_cdn_url": "",
            "grid_view_asset_version": grid_view_asset_version(),
        }
        if not load_ag_grid:
            return empty_ag_grid
        if request is not None and getattr(request, _AG_GRID_JS_SUPPLEMENT_FLAG, False):
            return empty_ag_grid
        if request is not None:
            setattr(request, _AG_GRID_JS_SUPPLEMENT_FLAG, True)
        return {
            "include_scripts": True,
            "assets": _asset_tag_plan(ag_grid=True, version=""),
            "load_ag_grid": True,
            "ag_grid_bundled": ag_grid_stylesheets_bundled(),
            "ag_grid_cdn_url": ag_grid_cdn_url(),
        }

    if request is not None and getattr(request, _ASSETS_JS_FLAG, False):
        return {
            "include_scripts": False,
            "load_charts": False,
            "load_ag_grid": False,
            "load_filter_workspace": False,
            "grid_view_i18n_catalog": mark_safe("{}"),
            "preferences_url": grid_preferences_url(),
            "ag_grid_cdn_url": "",
            "echarts_cdn_url": "",
            "core_bundle": CORE_BUNDLE_ID,
            "charts_bundle": CHARTS_BUNDLE_ID,
            "ag_grid_bundles": (),
        }

    load_ag_grid = force_ag_grid or _request_flag(request, AG_GRID_REQUEST_FLAG)
    load_charts = force_charts or _request_flag(request, CHARTS_REQUEST_FLAG)
    load_filter_workspace = _request_flag(request, FILTER_WORKSPACE_REQUEST_FLAG)
    include_scripts = (
        force_core or request is not None or load_ag_grid or load_charts or load_filter_workspace
    )
    from grid_view_spec.backends.django.conf import ag_grid_stylesheet_urls

    ag_grid_css, ag_grid_theme_css = ag_grid_stylesheet_urls()

    if request is not None:
        setattr(request, _ASSETS_JS_FLAG, True)

    version = grid_view_asset_version()
    return {
        "include_scripts": include_scripts,
        "assets": _asset_tag_plan(
            ag_grid=load_ag_grid,
            charts=load_charts,
            filter_workspace=load_filter_workspace,
            version=version,
        ),
        "load_charts": load_charts,
        "load_ag_grid": load_ag_grid,
        "load_filter_workspace": load_filter_workspace,
        # Selects static-vs-CDN URLs in the __GridViewAssets manifest. Must reflect
        # whether vendor assets are bundled regardless of load_ag_grid: the manifest
        # is consumed by the client lazy-loader after HTMX swaps, when AG-Grid was
        # not eagerly loaded this render. Gating on load_ag_grid emitted raw relative
        # vendor paths that resolved against the page URL (NS_ERROR_CORRUPTED_CONTENT).
        "ag_grid_bundled": ag_grid_stylesheets_bundled(),
        "grid_view_i18n_catalog": mark_safe(get_js_i18n_catalog_json()),
        "preferences_url": grid_preferences_url(),
        "ag_grid_cdn_url": ag_grid_cdn_url(),
        "echarts_cdn_url": echarts_cdn_url(),
        "ag_grid_css_url": ag_grid_css,
        "ag_grid_theme_css_url": ag_grid_theme_css,
        "core_bundle": CORE_BUNDLE_ID,
        "charts_bundle": CHARTS_BUNDLE_ID,
        "filter_workspace_bundle": FILTER_WORKSPACE_BUNDLE_ID,
        "grid_view_asset_version": version,
        "ag_grid_bundles": AG_GRID_BUNDLE_IDS if load_ag_grid else (),
    }
