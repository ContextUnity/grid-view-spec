"""Readers of the ``GRID_VIEW_SPEC_*`` settings."""

from __future__ import annotations

from collections.abc import Callable
from inspect import iscoroutinefunction

from django.conf import settings
from django.utils.module_loading import import_string
from grid_view_spec.hosts.assets import (
    AG_GRID_STYLES_URL,
    DEFAULT_AG_GRID_VERSION,
    DEFAULT_ECHARTS_VERSION,
    ECHARTS_URL,
    AgGridUrls,
)
from grid_view_spec.types.host import DEFAULT_MAX_ROWS, GridViewHostConfig

GUARD = "GRID_VIEW_SPEC_GUARD"
EXPORT_LIMIT_KEY = "GRID_VIEW_SPEC_EXPORT_LIMIT_KEY"
PDF_ENGINE = "GRID_VIEW_SPEC_PDF_ENGINE"
XLSX_ENGINE = "GRID_VIEW_SPEC_XLSX_ENGINE"
URL_NAMESPACE = "GRID_VIEW_SPEC_URL_NAMESPACE"
MAX_ROWS = "GRID_VIEW_SPEC_MAX_ROWS"


def _text_setting(name: str, default: str) -> str:
    value = getattr(settings, name, None)
    return default if value is None else str(value).strip()


def function_setting(setting: str) -> Callable[..., object] | None:
    """The function that ``setting`` names by its import path, or ``None`` without the setting."""
    if getattr(settings, setting, None) is None:
        return None
    name = _text_setting(setting, "")
    function: object = import_string(name)
    if not callable(function):
        raise TypeError(f"{name} is not a function")
    if iscoroutinefunction(function):
        raise TypeError(f"{name} is asynchronous; a synchronous function is required here")
    return function


def pdf_engine() -> str:
    return _text_setting(PDF_ENGINE, "weasyprint")


def xlsx_engine() -> str:
    return _text_setting(XLSX_ENGINE, "xlsxwriter")


def max_rows() -> int | None:
    """Limit of the rows in an export; here ``None`` is a value, not a missing setting."""
    limit: int | None = getattr(settings, MAX_ROWS, DEFAULT_MAX_ROWS)
    GridViewHostConfig(max_rows=limit)  # refuses a wrong value
    return limit


def url_namespace() -> str:
    """Namespace of the package routes, such as ``shop:grid_view_spec`` for a nested mount."""
    return _text_setting(URL_NAMESPACE, "grid_view_spec")


def ag_grid_urls() -> AgGridUrls:
    """URLs of the project; an empty one keeps the vendored file."""
    script = _text_setting("GRID_VIEW_SPEC_AG_GRID_CDN_URL", "")
    version = _text_setting("GRID_VIEW_SPEC_AG_GRID_VERSION", DEFAULT_AG_GRID_VERSION)
    # Another script can be another release, which the vendored stylesheets do not fit.
    styles = AG_GRID_STYLES_URL.format(version) if script else ""
    return AgGridUrls(
        script=script,
        stylesheet=_text_setting("GRID_VIEW_SPEC_AG_GRID_CSS_URL", "")
        or (styles and f"{styles}/ag-grid.css"),
        theme=_text_setting("GRID_VIEW_SPEC_AG_GRID_THEME_CSS_URL", "")
        or (styles and f"{styles}/ag-theme-quartz.css"),
    )


def echarts_url() -> str:
    version = _text_setting("GRID_VIEW_SPEC_ECHARTS_VERSION", DEFAULT_ECHARTS_VERSION)
    return _text_setting("GRID_VIEW_SPEC_ECHARTS_CDN_URL", "") or ECHARTS_URL.format(version)
