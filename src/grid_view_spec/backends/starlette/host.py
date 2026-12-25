"""Starlette host adapter."""

from __future__ import annotations

from grid_view_spec.hosts.memory import InMemoryHost, MemoryPrefs
from grid_view_spec.types.host import GridViewHostConfig
from grid_view_spec.types.wire import is_object_dict

# Outlives the per-request host: preferences saved on one request are read on the next.
_PROCESS_PREFS = MemoryPrefs()


class StarletteGridViewHost(InMemoryHost):
    """Starlette request-backed host with process-local preference storage.

    The subject is the user that ``AuthenticationMiddleware`` put on the request.
    A request without an authenticated user has no subject and no saved preferences.
    """

    def __init__(self, request: object, *, config: GridViewHostConfig | None = None) -> None:
        query = getattr(request, "query_params", {})
        filter_state = dict(query) if hasattr(query, "items") else {}
        super().__init__(
            config=config, prefs=_PROCESS_PREFS, filter_state=filter_state, subject_id=None
        )
        self._request = request

    def current_subject_id(self) -> str | None:
        scope: object = getattr(self._request, "scope", None)
        if not is_object_dict(scope) or "user" not in scope:
            return None
        from starlette.authentication import BaseUser, SimpleUser

        user = scope["user"]
        if not isinstance(user, BaseUser) or not user.is_authenticated:
            return None
        if isinstance(user, SimpleUser):
            return user.username or None
        try:
            return user.identity or None
        except NotImplementedError:
            return None

    def url_for(self, route: str, /, **params: str) -> str:
        url_for = getattr(self._request, "url_for", None)
        if url_for is None:
            return super().url_for(route, **params)
        from starlette.routing import NoMatchFound

        try:
            return str(url_for(route, **params))
        except NoMatchFound:
            # Optional endpoints (prefs, export) the app did not mount keep the default path.
            return super().url_for(route, **params)
