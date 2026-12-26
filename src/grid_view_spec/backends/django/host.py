"""Django GridViewHost adapter."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace
from typing import TYPE_CHECKING

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.urls import NoReverseMatch, reverse
from django.utils.translation import get_language, gettext
from grid_view_spec.backends.django.conf import URL_NAMESPACE, max_rows, url_namespace
from grid_view_spec.hosts.base import ROUTE_GRID_PREFS
from grid_view_spec.types.host import (
    GridPrefs,
    GridViewHost,
    GridViewHostConfig,
    append_query,
)
from grid_view_spec.types.json import JsonObject, JsonScalar
from grid_view_spec.types.spec import GridViewSpec

if TYPE_CHECKING:
    from django.http import HttpRequest


class DjangoGridViewHost(GridViewHost):
    """Wrap Django request/settings as a :class:`GridViewHost`."""

    def __init__(self, request: HttpRequest, *, config: GridViewHostConfig | None = None) -> None:
        self.request = request
        config = config or GridViewHostConfig()
        # ``translate`` answers in the active language, so an export must name that language.
        # The language of the visitor must not change a number, so data has a locale of its own.
        self.config = replace(
            config,
            default_locale=get_language() or config.default_locale,
            data_locale=config.data_locale or settings.LANGUAGE_CODE,
            max_rows=max_rows() if config.max_rows == "default" else config.max_rows,
        )

    def translate(self, key: str, /) -> str:
        return str(gettext(key))

    def url_for(self, route: str, /, **params: str) -> str:
        """Address of a package route in the namespace of the project."""
        namespace = url_namespace()
        try:
            base = reverse(f"{namespace}:{route}")
        except NoReverseMatch as exc:
            if route == ROUTE_GRID_PREFS:
                return ""  # the browser still keeps presets, but no searches
            raise ImproperlyConfigured(
                f"No URL for the package route {route!r} in the namespace {namespace!r}: include "
                f"grid_view_spec.backends.django.urls, or name its namespace in {URL_NAMESPACE}"
            ) from exc
        return append_query(base, params)

    def template_exists(self, name: str, /) -> bool:
        from django.template import TemplateDoesNotExist
        from django.template.loader import get_template

        try:
            get_template(name)
        except TemplateDoesNotExist:
            return False
        return True

    def render_host_template(self, name: str, context: JsonObject, /) -> str:
        from django.template.loader import render_to_string

        return render_to_string(name, context, self.request)

    def get_grid_prefs(self, subject_id: str, grid_id: str, /) -> GridPrefs:
        from grid_view_spec.backends.django.prefs import DjangoOrmPrefs

        return DjangoOrmPrefs(self.request).get(subject_id, grid_id)

    def save_grid_prefs(
        self,
        subject_id: str,
        grid_id: str,
        /,
        *,
        col_presets: JsonObject | None = None,
        searches: Sequence[JsonScalar] | None = None,
    ) -> None:
        from grid_view_spec.backends.django.prefs import DjangoOrmPrefs

        DjangoOrmPrefs(self.request).save(
            subject_id, grid_id, col_presets=col_presets, searches=searches
        )

    def filter_state_from_request(self, spec: object, /) -> Mapping[str, object]:
        if not isinstance(spec, GridViewSpec):
            return {}
        return {key: value for key, value in self.request.GET.items()}

    def current_subject_id(self) -> str | None:
        user = getattr(self.request, "user", None)
        if user is None or not getattr(user, "is_authenticated", False):
            return None
        pk = getattr(user, "pk", None)
        return str(pk) if pk is not None else None

    def hidden_form_fields(self) -> Mapping[str, str]:
        from django.middleware.csrf import get_token

        return {"csrfmiddlewaretoken": get_token(self.request)}
