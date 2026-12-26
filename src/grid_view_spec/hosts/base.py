"""Default host configuration, route name constants, and the synchronous callback rule."""

from __future__ import annotations

import inspect
from collections.abc import Awaitable
from typing import TypeVar

from grid_view_spec.types.host import GridViewHostConfig

T = TypeVar("T")

ROUTE_EXPORT_PDF = "export_pdf"
ROUTE_EXPORT_XLSX = "export_xlsx"
ROUTE_GRID_PREFS = "grid_prefs"
ROUTE_LAZY = "lazy"
ROUTE_FILTER_DICTIONARY = "filter_dictionary"

DEFAULT_HOST_CONFIG = GridViewHostConfig(
    export_pdf_route=ROUTE_EXPORT_PDF,
    export_xlsx_route=ROUTE_EXPORT_XLSX,
    grid_prefs_route=ROUTE_GRID_PREFS,
    lazy_route=ROUTE_LAZY,
)


def require_sync_result(result: T | Awaitable[T], source: str) -> T:
    """Return a callback result; an asynchronous callback is an error, not a value to render."""
    if inspect.isawaitable(result):
        if inspect.iscoroutine(result):
            result.close()
        raise TypeError(f"{source} is asynchronous; a synchronous callback is required here")
    return result
