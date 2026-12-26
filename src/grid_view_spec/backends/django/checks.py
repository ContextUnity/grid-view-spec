"""Start-up checks of the Django host."""

from __future__ import annotations

from django.conf import settings
from django.core.checks import CheckMessage, Error
from grid_view_spec.backends.django import conf
from grid_view_spec.export.pdf.backends import get_pdf_backend
from grid_view_spec.export.xlsx import get_xlsx_backend

_READERS = (
    ("E001", conf.GUARD, lambda: conf.function_setting(conf.GUARD)),
    ("E002", conf.EXPORT_LIMIT_KEY, lambda: conf.function_setting(conf.EXPORT_LIMIT_KEY)),
    ("E003", conf.PDF_ENGINE, lambda: get_pdf_backend(conf.pdf_engine())),
    ("E004", conf.XLSX_ENGINE, lambda: get_xlsx_backend(conf.xlsx_engine())),
    ("E006", conf.MAX_ROWS, conf.max_rows),
)
_REPLACED = {
    "GRID_VIEW_PDF_BACKEND": conf.PDF_ENGINE,
    "GRID_VIEW_XLSX_ENGINE": conf.XLSX_ENGINE,
    "GRID_VIEW_SPEC_EXPORT_PDF_URL": conf.URL_NAMESPACE,
    "GRID_VIEW_SPEC_EXPORT_XLSX_URL": conf.URL_NAMESPACE,
    "GRID_VIEW_SPEC_GRID_PREFERENCES_URL": conf.URL_NAMESPACE,
    "GRID_VIEW_SPEC_LAZY_URL": conf.URL_NAMESPACE,
    "GRID_VIEW_SPEC_SORTABLE_CDN_URL": "nothing",
    "GRID_VIEW_SPEC_SORTABLE_VERSION": "nothing",
}


def check_settings(**kwargs: object) -> list[CheckMessage]:
    errors: list[CheckMessage] = []
    for number, setting, read in _READERS:
        try:
            read()
        except (ImportError, TypeError, ValueError) as exc:
            errors.append(Error(f"{setting}: {exc}", id=f"grid_view_spec.{number}"))
    for old, new in _REPLACED.items():
        if hasattr(settings, old):
            text = f"The setting {old} has no effect any more; {new} replaces it."
            errors.append(Error(text, id="grid_view_spec.E005"))
    return errors
