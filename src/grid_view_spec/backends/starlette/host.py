"""Host of one request of an ASGI application, and the host functions that it calls."""

from __future__ import annotations

import inspect
from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import ParamSpec, Protocol, TypeVar
from urllib.parse import quote

from jinja2 import Environment

from grid_view_spec.hosts.base import (
    ROUTE_EXPORT_PDF,
    ROUTE_EXPORT_XLSX,
    ROUTE_FILTER_DICTIONARY,
    ROUTE_GRID_PREFS,
    ROUTE_LAZY,
    require_sync_result,
)
from grid_view_spec.hosts.i18n import shipped_text
from grid_view_spec.hosts.memory import InMemoryHost
from grid_view_spec.render.spec_renderer import preference_grid_ids
from grid_view_spec.types.host import GridPrefs, GridViewHostConfig, append_query
from grid_view_spec.types.json import JsonObject, JsonScalar
from grid_view_spec.types.spec import GridViewSpec
from starlette.applications import Starlette
from starlette.authentication import BaseUser, SimpleUser
from starlette.concurrency import run_in_threadpool
from starlette.requests import Request

P = ParamSpec("P")
T = TypeVar("T")

# The paths of backends/django/urls.py under its default prefix.
ROUTE_PATHS = {
    ROUTE_EXPORT_PDF: "/export/pdf/",
    ROUTE_EXPORT_XLSX: "/export/xlsx/",
    ROUTE_GRID_PREFS: "/preferences/",
    ROUTE_LAZY: "/lazy/",
    ROUTE_FILTER_DICTIONARY: "/filter-dictionary/",
}


class PreferenceStore(Protocol):
    """Preference storage of the host.

    Asynchronous methods run on the event loop, synchronous ones in worker threads.
    """

    def get(self, subject_id: str, grid_id: str, /) -> GridPrefs | Awaitable[GridPrefs]: ...

    def save(
        self,
        subject_id: str,
        grid_id: str,
        /,
        *,
        col_presets: JsonObject | None,
        searches: Sequence[JsonScalar] | None,
    ) -> None | Awaitable[None]:
        """Write only the given parts; ``None`` keeps the stored value, an empty one clears it."""
        ...


@dataclass(frozen=True, slots=True)
class HostSettings:
    """What the application gave to its ``GridView``."""

    app: Starlette
    prefix: str
    config: GridViewHostConfig
    jinja_env: Environment | None
    translate: Callable[[Request, str], str] | None
    preferences: PreferenceStore | None
    current_user: Callable[[Request], str | None | Awaitable[str | None]] | None


async def call_host(
    callback: Callable[P, T | Awaitable[T]], *args: P.args, **kwargs: P.kwargs
) -> T:
    """Await an asynchronous host function; call any other one off the event loop."""
    if inspect.iscoroutinefunction(callback):
        return await callback(*args, **kwargs)
    result = await run_in_threadpool(callback, *args, **kwargs)
    if not inspect.isawaitable(result):
        return result
    return await result


def _authenticated_user_id(request: Request) -> str | None:
    """Return the id of the user that ``AuthenticationMiddleware`` put on the request."""
    user: object = request.scope.get("user")
    if not isinstance(user, BaseUser) or not user.is_authenticated:
        return None
    if isinstance(user, SimpleUser):
        return user.username or None
    try:
        return user.identity or None
    except NotImplementedError:
        return None


def _text_result(result: object, source: str) -> str:
    """Return the text of a host callback; any other result would be shown on the page."""
    text = require_sync_result(result, source)
    if not isinstance(text, str):
        raise TypeError(f"{source} must return a string, not {type(text).__name__}")
    return text


class RequestHost(InMemoryHost):
    """Host of one request: path-only URLs, the app's templates, labels, and preferences.

    ``get_grid_prefs`` returns the values that :meth:`load` read for the specs of the response.
    """

    def __init__(self, request: Request, settings: HostSettings, root_path: str) -> None:
        super().__init__(
            config=settings.config, filter_state=dict(request.query_params), subject_id=None
        )
        self.request = request
        self.settings = settings
        self._root_path = root_path
        self._identified = False
        self._loaded: dict[tuple[str, str], GridPrefs] = {}

    async def load(self, *specs: GridViewSpec) -> None:
        """Load the user and the preferences of ``specs``, so that no render thread waits."""
        if not self._identified:
            self._subject_id = await self._current_user()
            self._identified = True
        store = self.settings.preferences
        if store is None or self._subject_id is None:
            return
        for grid_id in frozenset[str]().union(*map(preference_grid_ids, specs)):
            prefs = await call_host(store.get, self._subject_id, grid_id)
            self._loaded[self._subject_id, grid_id] = prefs

    async def _current_user(self) -> str | None:
        if self.settings.current_user is None:
            return _authenticated_user_id(self.request)
        user = await call_host(self.settings.current_user, self.request)
        # An empty id is no user; any other type is an error of the host function.
        return _text_result(user, "GridView current_user") or None if user is not None else None

    def get_grid_prefs(self, subject_id: str, grid_id: str, /) -> GridPrefs:
        if self.settings.preferences is None:
            return GridPrefs()  # nothing is stored without a store
        try:
            return self._loaded[subject_id, grid_id]
        except KeyError:  # an empty answer would hide the saved values
            raise LookupError(f"{grid_id!r}: read from the preference store") from None

    def save_grid_prefs(
        self,
        subject_id: str,
        grid_id: str,
        /,
        *,
        col_presets: JsonObject | None = None,
        searches: Sequence[JsonScalar] | None = None,
    ) -> None:
        raise NotImplementedError("save with the preference store of the application")

    def translate(self, key: str, /) -> str:
        translate = self.settings.translate
        text = ""
        if translate is not None:
            text = _text_result(translate(self.request, key), "GridView translate")
        return text if text and text != key else shipped_text(self.config.default_locale, key)

    def path(self, path: str) -> str:
        """Return the public path of ``path`` in the application."""
        # One leading slash: "//name" would be the address of another host.
        return "/" + quote(self._root_path + path).lstrip("/")

    def url_for(self, route: str, /, **params: str) -> str:
        if route in ROUTE_PATHS:
            return append_query(self.path(self.settings.prefix + ROUTE_PATHS[route]), params)
        return self.path(str(self.settings.app.url_path_for(route, **params)))

    def template_exists(self, name: str, /) -> bool:
        try:
            self._jinja_env(name).get_template(name)
        except LookupError:  # TemplateNotFound is one
            return False
        return True

    def render_host_template(self, name: str, context: Mapping[str, object], /) -> str:
        html = self._jinja_env(name).get_template(name).render({**context, "request": self.request})
        # A NativeEnvironment returns Python values instead of text.
        return _text_result(html, f"template {name!r}")

    def _jinja_env(self, name: str) -> Environment:
        if self.settings.jinja_env is None:
            raise LookupError(f"template {name!r} needs GridView(app, jinja_env=...)")
        return self.settings.jinja_env
