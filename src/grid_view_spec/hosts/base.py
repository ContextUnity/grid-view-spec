"""Default host configuration, route names, client JSON, and the synchronous callback rule."""

from __future__ import annotations

import inspect
import json
import math
from collections.abc import Awaitable
from typing import TypeVar

from grid_view_spec.types.host import GridViewHostConfig
from grid_view_spec.wire_decode import check_wire_depth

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


def _finite(number: str) -> float:
    value = float(number)
    if not math.isfinite(value):
        raise ValueError(f"{number} is not a finite number")
    return value


def load_json(text: str | bytes) -> object:
    """Parse JSON that a client sent; any value that no host can use is a ``ValueError``."""
    try:
        value: object = json.loads(text, parse_constant=_finite, parse_float=_finite)
    except RecursionError as exc:
        raise ValueError("JSON is nested too deeply") from exc
    check_wire_depth(value)  # Django fails on less nesting than the JSON parser accepts
    return value


def require_sync_result(result: T | Awaitable[T], source: str) -> T:
    """Return a callback result; an asynchronous callback is an error, not a value to render."""
    if inspect.isawaitable(result):
        if inspect.iscoroutine(result):
            result.close()
        raise TypeError(f"{source} is asynchronous; a synchronous callback is required here")
    return result
