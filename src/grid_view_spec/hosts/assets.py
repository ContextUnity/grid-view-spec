"""Asset tag plan: ordered stylesheets, scripts, and the runtime manifest of a page.

Which bundles a spec needs is decided in :mod:`grid_view_spec.render.block_registry`.
``templates/grid_view/assets`` renders the plan; it uses only syntax that Django and Jinja2 share.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path

from grid_view_spec.render.block_registry import (
    AG_GRID_PLUGINS_BUNDLE_ID,
    CHARTS_BUNDLE_ID,
    FILTER_WORKSPACE_BUNDLE_ID,
    blocks_require_ag_grid,
    blocks_require_charts,
    blocks_require_filter_workspace,
)
from grid_view_spec.types.spec import GridViewSpec
from grid_view_spec.validate.refs import iter_all_blocks

DEFAULT_AG_GRID_VERSION = "31.3.4"
DEFAULT_ECHARTS_VERSION = "5.5.1"
DEFAULT_ECHARTS_URL = (
    f"https://cdn.jsdelivr.net/npm/echarts@{DEFAULT_ECHARTS_VERSION}/dist/echarts.min.js"
)
DEFAULT_HTMX_URL = "https://cdn.jsdelivr.net/npm/htmx.org@2.0.4/dist/htmx.min.js"

_CORE_JS = "gridviewspec.min.js"
_CORE_CSS = "gridviewspec.min.css"
_FILTER_WORKSPACE_JS = "gridviewspec-filter-workspace.min.js"
_FILTER_WORKSPACE_CSS = "gridviewspec-filter-workspace.min.css"
_AG_GRID_JS = "gridviewspec-ag-grid.min.js"
_AG_GRID_THEME_CSS = "gridviewspec-ag-grid-theme.min.css"
_CHARTS_JS = "gridviewspec-charts.min.js"

_STATIC_ROOT = Path(__file__).resolve().parents[1] / "static" / "grid_view_spec"
_OWNED_ASSET_FILES = (
    _CORE_JS,
    _CORE_CSS,
    _FILTER_WORKSPACE_JS,
    _FILTER_WORKSPACE_CSS,
    _AG_GRID_JS,
    _AG_GRID_THEME_CSS,
    _CHARTS_JS,
)
_JS_STRING_ESCAPES = {
    ord(char): f"\\u{ord(char):04X}" for char in (*map(chr, range(32)), *"\\'\"<>&=-;`\u2028\u2029")
}


def grid_view_asset_version() -> str:
    """Return a stable cache key for the installed GridViewSpec asset set."""
    try:
        return str(max((_STATIC_ROOT / name).stat().st_mtime_ns for name in _OWNED_ASSET_FILES))
    except (OSError, ValueError):
        return "1"


def required_bundles(specs: Iterable[GridViewSpec]) -> frozenset[str]:
    """Return the optional bundles that a page with ``specs`` loads next to the core bundle."""
    blocks = [block for spec in specs for block in iter_all_blocks(spec)]
    needed = {
        AG_GRID_PLUGINS_BUNDLE_ID: blocks_require_ag_grid(blocks),
        CHARTS_BUNDLE_ID: blocks_require_charts(blocks),
        FILTER_WORKSPACE_BUNDLE_ID: blocks_require_filter_workspace(blocks),
    }
    return frozenset(bundle for bundle, wanted in needed.items() if wanted)


@dataclass(frozen=True, slots=True)
class AgGridUrls:
    """Host-configured AG Grid URLs; an empty one keeps the vendored file."""

    script: str = ""
    stylesheet: str = ""
    theme: str = ""


@dataclass(frozen=True, slots=True)
class Stylesheet:
    url: str
    marker: str = ""


@dataclass(frozen=True, slots=True)
class AssetTagPlan:
    """URLs in load order; ``static_url`` maps a package static path to its public URL."""

    bundles: frozenset[str]
    static_url: Callable[[str], str]
    echarts_url: str
    preferences_url: str
    ag_grid: AgGridUrls | None = None
    version: str = ""
    htmx_url: str = ""

    def _bundle_url(self, name: str) -> str:
        url = self.static_url(f"grid_view_spec/{name}")
        return f"{url}?v={self.version}" if self.version else url

    def _ag_grid_urls(self) -> AgGridUrls:
        host = self.ag_grid or AgGridUrls()
        vendor = "grid_view_spec/vendor"
        return AgGridUrls(
            script=host.script or self.static_url(f"{vendor}/ag-grid-community.min.js"),
            stylesheet=host.stylesheet or self.static_url(f"{vendor}/ag-grid.css"),
            theme=host.theme or self.static_url(f"{vendor}/ag-theme-quartz.css"),
        )

    @property
    def stylesheets(self) -> tuple[Stylesheet, ...]:
        sheets = [Stylesheet(self._bundle_url(_CORE_CSS))]
        if FILTER_WORKSPACE_BUNDLE_ID in self.bundles:
            url = self._bundle_url(_FILTER_WORKSPACE_CSS)
            sheets.append(Stylesheet(url, "data-cm-filter-workspace-asset"))
        if AG_GRID_PLUGINS_BUNDLE_ID in self.bundles:
            vendor = self._ag_grid_urls()
            urls = (vendor.stylesheet, vendor.theme, self._bundle_url(_AG_GRID_THEME_CSS))
            sheets.extend(Stylesheet(url, "data-cm-ag-grid-asset") for url in urls)
        return tuple(sheets)

    @property
    def ag_grid_scripts(self) -> tuple[str, str]:
        return self._ag_grid_urls().script, self._bundle_url(_AG_GRID_JS)

    @property
    def scripts(self) -> tuple[str, ...]:
        """AG Grid itself loads before the core bundle, its plugins and the charts after it."""
        ag_grid = self.ag_grid_scripts if AG_GRID_PLUGINS_BUNDLE_ID in self.bundles else ()
        urls = [*ag_grid[:1], self._bundle_url(_CORE_JS)]
        if self.htmx_url:
            urls.insert(0, self.htmx_url)
        if FILTER_WORKSPACE_BUNDLE_ID in self.bundles:
            urls.append(self._bundle_url(_FILTER_WORKSPACE_JS))
        urls.extend(ag_grid[1:])
        if CHARTS_BUNDLE_ID in self.bundles:
            urls.extend((self.echarts_url, self._bundle_url(_CHARTS_JS)))
        return tuple(urls)

    @property
    def manifest(self) -> dict[str, str]:
        """URLs for the browser runtime, which loads a bundle that a later HTMX swap needs.

        Host-configured URLs are escaped for a JavaScript string.
        """
        vendor = self._ag_grid_urls()
        if self.ag_grid is not None:
            vendor = AgGridUrls(
                *(
                    url.translate(_JS_STRING_ESCAPES)
                    for url in (vendor.script, vendor.stylesheet, vendor.theme)
                )
            )
        return {
            "preferencesUrl": self.preferences_url.translate(_JS_STRING_ESCAPES),
            "agGridCdn": vendor.script,
            "agGridPlugin": self._bundle_url(_AG_GRID_JS),
            "chartsCdn": self.echarts_url.translate(_JS_STRING_ESCAPES),
            "chartsPlugin": self._bundle_url(_CHARTS_JS),
            "filterWorkspacePlugin": self._bundle_url(_FILTER_WORKSPACE_JS),
            "filterWorkspaceCss": self._bundle_url(_FILTER_WORKSPACE_CSS),
            "agGridCoreCss": vendor.stylesheet,
            "agGridThemeCss": vendor.theme,
            "agGridPluginCss": self._bundle_url(_AG_GRID_THEME_CSS),
        }
