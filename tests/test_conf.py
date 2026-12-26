"""The ``GRID_VIEW_SPEC_*`` settings: library addresses and start-up checks."""

from __future__ import annotations

import pytest
from django.core.checks import run_checks
from pytest_django.fixtures import SettingsWrapper

from grid_view_spec.backends.django.conf import ag_grid_urls, echarts_url
from grid_view_spec.hosts.assets import DEFAULT_ECHARTS_URL, AgGridUrls

_JSDELIVR = "https://cdn.jsdelivr.net/npm/ag-grid-community@"


@pytest.mark.parametrize(
    ("values", "expected"),
    [
        ({}, AgGridUrls()),
        ({"CDN_URL": ""}, AgGridUrls()),
        ({"VERSION": "32.0.0"}, AgGridUrls()),
        ({"CSS_URL": "/a.css", "THEME_CSS_URL": "/t.css"}, AgGridUrls("", "/a.css", "/t.css")),
        ({"THEME_CSS_URL": "/t.css"}, AgGridUrls("", "", "/t.css")),
        (
            {"CDN_URL": "/a.js"},
            AgGridUrls(
                "/a.js",
                f"{_JSDELIVR}31.3.4/styles/ag-grid.css",
                f"{_JSDELIVR}31.3.4/styles/ag-theme-quartz.css",
            ),
        ),
        (
            {"CDN_URL": "/a.js", "VERSION": "32.0.0", "CSS_URL": "/a.css"},
            AgGridUrls("/a.js", "/a.css", f"{_JSDELIVR}32.0.0/styles/ag-theme-quartz.css"),
        ),
    ],
)
def test_ag_grid_urls(
    settings: SettingsWrapper, values: dict[str, str], expected: AgGridUrls
) -> None:
    """An empty address keeps the vendored file."""
    for name, value in values.items():
        setattr(settings, f"GRID_VIEW_SPEC_AG_GRID_{name}", value)
    assert ag_grid_urls() == expected


def test_echarts_url(settings: SettingsWrapper) -> None:
    assert echarts_url() == DEFAULT_ECHARTS_URL
    settings.GRID_VIEW_SPEC_ECHARTS_VERSION = "5.6.0"
    assert echarts_url() == "https://cdn.jsdelivr.net/npm/echarts@5.6.0/dist/echarts.min.js"
    settings.GRID_VIEW_SPEC_ECHARTS_CDN_URL = "/echarts.js"
    assert echarts_url() == "/echarts.js"


@pytest.mark.parametrize(
    ("setting", "value", "errors"),
    [
        ("GRID_VIEW_SPEC_PDF_ENGINE", "weasyprint", {}),
        ("GRID_VIEW_SPEC_PDF_ENGINE", "chrome", {"E003": "known engines: weasyprint"}),
        ("GRID_VIEW_SPEC_XLSX_ENGINE", "openpyxl", {}),
        ("GRID_VIEW_SPEC_XLSX_ENGINE", "excel", {"E004": "known engines: xlsxwriter, openpyxl"}),
        ("GRID_VIEW_SPEC_MAX_ROWS", 5_000_000, {}),
        ("GRID_VIEW_SPEC_MAX_ROWS", None, {}),
        ("GRID_VIEW_SPEC_MAX_ROWS", 0, {"E006": "a number above 0"}),
        ("GRID_VIEW_SPEC_MAX_ROWS", True, {"E006": "a number above 0"}),
        ("GRID_VIEW_SPEC_MAX_ROWS", "1000", {"E006": "a number above 0"}),
        ("GRID_VIEW_PDF_BACKEND", "weasyprint", {"E005": "GRID_VIEW_SPEC_PDF_ENGINE"}),
        ("GRID_VIEW_XLSX_ENGINE", "openpyxl", {"E005": "GRID_VIEW_SPEC_XLSX_ENGINE"}),
        ("GRID_VIEW_SPEC_EXPORT_PDF_URL", "x", {"E005": "GRID_VIEW_SPEC_URL_NAMESPACE"}),
        ("GRID_VIEW_SPEC_EXPORT_XLSX_URL", "x", {"E005": "GRID_VIEW_SPEC_URL_NAMESPACE"}),
        ("GRID_VIEW_SPEC_GRID_PREFERENCES_URL", "x", {"E005": "GRID_VIEW_SPEC_URL_NAMESPACE"}),
        ("GRID_VIEW_SPEC_LAZY_URL", "x", {"E005": "GRID_VIEW_SPEC_URL_NAMESPACE"}),
        ("GRID_VIEW_SPEC_SORTABLE_CDN_URL", "x", {"E005": "nothing replaces it"}),
        ("GRID_VIEW_SPEC_SORTABLE_VERSION", "1", {"E005": "nothing replaces it"}),
    ],
)
def test_a_start_up_check_names_a_wrong_setting(
    settings: SettingsWrapper, setting: str, value: object, errors: dict[str, str]
) -> None:
    setattr(settings, setting, value)
    found = {str(error.id).removeprefix("grid_view_spec."): error.msg for error in run_checks()}
    assert found.keys() == errors.keys()
    for number, text in errors.items():
        assert setting in found[number] and text in found[number]
