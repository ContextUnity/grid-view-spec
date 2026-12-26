"""The export limit: one visitor gets five exports of one builder and format in 60 seconds."""

from __future__ import annotations

from hashlib import sha256

from django.contrib.sessions.backends.base import SessionBase
from django.core.cache import cache
from django.http import HttpRequest
from grid_view_spec.backends.django.conf import EXPORT_LIMIT_KEY, function_setting
from grid_view_spec.hosts.base import require_sync_result
from grid_view_spec.hosts.export import ExportLimitReachedError

_MAX_EXPORTS = 5
_SECONDS = 60


def _visitor(request: HttpRequest, subject_id: str | None) -> tuple[str, str]:
    key_function = function_setting(EXPORT_LIMIT_KEY)
    if key_function is not None:
        key = require_sync_result(key_function(request), EXPORT_LIMIT_KEY)
        if not isinstance(key, str):
            raise TypeError(f"{EXPORT_LIMIT_KEY} must return a string, not {type(key).__name__}")
        return "key", key
    if subject_id is not None:
        return "user", subject_id
    session: object = getattr(request, "session", None)
    # A client can make up a new cookie for each request: only a session that the server has counts
    if isinstance(session, SessionBase) and session.session_key:
        if session.exists(session.session_key):
            return "session", session.session_key
    return "address", str(request.META.get("REMOTE_ADDR", ""))


def count_export(request: HttpRequest, subject_id: str | None, export: str, builder: str) -> None:
    """Take one of the visitor's slots; without a free one raise ``ExportLimitReachedError``.

    ``cache.add`` is atomic, so parallel requests cannot take the same slot.
    """
    parts = repr((export, builder, *_visitor(request, subject_id)))
    key = f"grid_view_spec:export:{sha256(parts.encode()).hexdigest()}"
    if not any(cache.add(f"{key}:{slot}", 1, _SECONDS) for slot in range(_MAX_EXPORTS)):
        raise ExportLimitReachedError("Too many export requests")
