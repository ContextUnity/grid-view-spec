"""Start-up checks of the Django host."""

from __future__ import annotations

from django.core.checks import CheckMessage, Error
from grid_view_spec.backends.django.conf import EXPORT_LIMIT_KEY, GUARD, function_setting


def check_functions(**kwargs: object) -> list[CheckMessage]:
    errors: list[CheckMessage] = []
    for number, setting in (("E001", GUARD), ("E002", EXPORT_LIMIT_KEY)):
        try:
            function_setting(setting)
        except (ImportError, TypeError) as exc:
            errors.append(Error(f"{setting}: {exc}", id=f"grid_view_spec.{number}"))
    return errors
