"""Access to the package routes: one decision for every host."""

from __future__ import annotations

import logging
from typing import Final

from grid_view_spec.hosts.base import ROUTE_GRID_PREFS

NO_GUARD: Final = object()

logger = logging.getLogger(__name__)


def allow_all(request: object) -> bool:
    """Guard that opens every package route to everyone who can reach the application."""
    return True


class RouteClosedError(Exception):
    """Raised for a request that may not reach a package route."""


class RouteAccess:
    """Decides which requests reach the package routes of one host.

    ``how_to_open`` ends the log message that tells the developer why a route is closed.
    """

    def __init__(self, how_to_open: str) -> None:
        self._how_to_open = how_to_open
        self._logged = False

    def check(self, route: str, verdict: object) -> None:
        """Refuse every answer of the guard but ``True``; without a guard, pass ``NO_GUARD``."""
        if verdict is True:
            return
        if verdict is NO_GUARD:
            if route == ROUTE_GRID_PREFS:  # it only touches the user's own values
                return
            if not self._logged:
                self._logged = True
                logger.warning(
                    "GridViewSpec refused a request: without a guard, the export, lazy-block, and "
                    "filter-dictionary routes are closed. %s",
                    self._how_to_open,
                )
        raise RouteClosedError("Forbidden")
