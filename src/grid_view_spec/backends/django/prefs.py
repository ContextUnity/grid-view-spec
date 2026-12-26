"""Django ORM grid preference adapter."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING

from grid_view_spec.hosts.preferences import search_items
from grid_view_spec.types.host import GridPrefs
from grid_view_spec.types.json import JsonObject, JsonScalar

if TYPE_CHECKING:
    from django.contrib.auth.models import AbstractUser
    from django.http import HttpRequest


class DjangoOrmPrefs:
    """Load/save :class:`GridPrefs` via ``GridPreference`` ORM rows."""

    def __init__(self, request: HttpRequest) -> None:
        self.request = request

    def _user_for_subject(self, subject_id: str) -> AbstractUser | None:
        user = getattr(self.request, "user", None)
        if user is None or not getattr(user, "is_authenticated", False):
            return None
        if str(getattr(user, "pk", "")) != str(subject_id):
            return None
        return user

    def get(self, subject_id: str, grid_id: str) -> GridPrefs:
        from grid_view_spec.backends.django.models import GridPreference

        user = self._user_for_subject(subject_id)
        if user is None:
            return GridPrefs()
        try:
            pref = GridPreference.objects.get(user=user, grid_id=grid_id)
        except GridPreference.DoesNotExist:
            return GridPrefs()
        return GridPrefs(pref.col_presets, tuple(search_items(pref.searches)))

    def save(
        self,
        subject_id: str,
        grid_id: str,
        *,
        col_presets: JsonObject | None = None,
        searches: Sequence[JsonScalar] | None = None,
    ) -> None:
        """Write the given parts in one statement: a read before it could restore an old part."""
        from django.db import connections, router
        from grid_view_spec.backends.django.models import GridPreference

        user = self._user_for_subject(subject_id)
        if user is None:
            return
        row = GridPreference(user=user, grid_id=grid_id)
        parts: list[str] = []
        if col_presets is not None:
            row.col_presets = col_presets
            parts.append("col_presets")
        if searches is not None:
            row.searches = list(searches)
            parts.append("searches")
        if not parts:
            return
        # MySQL finds the unique key itself and refuses to be told.
        features = connections[router.db_for_write(GridPreference)].features
        named = features.supports_update_conflicts_with_target
        GridPreference.objects.bulk_create(
            [row],
            update_conflicts=True,
            update_fields=parts,
            unique_fields=["user", "grid_id"] if named else None,
        )
