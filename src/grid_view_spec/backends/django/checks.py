"""Start-up checks of the Django host."""

from __future__ import annotations

from django.core.checks import CheckMessage, Error
from grid_view_spec.backends.django.conf import project_guard


def check_guard(**kwargs: object) -> list[CheckMessage]:
    try:
        project_guard()
    except (ImportError, TypeError) as exc:
        return [Error(f"GRID_VIEW_SPEC_GUARD: {exc}", id="grid_view_spec.E001")]
    return []
