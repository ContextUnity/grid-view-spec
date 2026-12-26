"""Status, text, and headers of the package answers: one table for every host."""

from __future__ import annotations

from grid_view_spec.export.registry import ExportBuilderNotFoundError, ExportTableNotFoundError
from grid_view_spec.hosts.export import ExportLibraryMissingError, ExportLimitReachedError
from grid_view_spec.hosts.guard import RouteClosedError
from grid_view_spec.hosts.lazy import LazyPageLoaderNotFoundError, LazyRequestError
from grid_view_spec.search.facet_registry import (
    FacetFieldNotDeclaredError,
    FacetSourceNotFoundError,
)
from grid_view_spec.search.plan import InvalidQueryError
from grid_view_spec.search.source import TooManyRowsError

# The answers hold data of one user, so no cache may keep them.
PRIVATE_HEADERS = {"Cache-Control": "private, no-store"}

_STATUS: dict[type[Exception], int] = {
    RouteClosedError: 403,
    ExportBuilderNotFoundError: 404,
    LazyPageLoaderNotFoundError: 404,
    FacetSourceNotFoundError: 404,
    ExportTableNotFoundError: 400,
    LazyRequestError: 400,
    FacetFieldNotDeclaredError: 400,
    InvalidQueryError: 400,
    TooManyRowsError: 400,
    ExportLimitReachedError: 429,
    ExportLibraryMissingError: 501,
}
PACKAGE_ERRORS = tuple(_STATUS)


def error_answer(error: Exception) -> tuple[int, str]:
    """Return the status and the text of a package error.

    The text can repeat the request, so a host must send it as ``text/plain``, never as HTML.
    """
    return next(code for kind, code in _STATUS.items() if isinstance(error, kind)), str(error)
