"""Tests for InMemoryHost."""

from __future__ import annotations

import pytest
from starlette.authentication import BaseUser, SimpleUser, UnauthenticatedUser

from grid_view_spec.backends.starlette.host import StarletteGridViewHost
from grid_view_spec.hosts.memory import InMemoryHost, MemoryPrefs
from grid_view_spec.types.host import GridPrefs, GridViewHost


def test_in_memory_host_satisfies_protocol() -> None:
    host: GridViewHost = InMemoryHost(translations={"key.one": "One"})
    assert host.translate("key.one") == "One"
    assert host.url_for("export_pdf", table="t1") == "/export_pdf?table=t1"
    assert host.current_subject_id() == "test-subject"


def test_memory_prefs_roundtrip() -> None:
    store = MemoryPrefs()
    host = InMemoryHost(prefs=store, subject_id="u1")
    prefs = GridPrefs(searches=("q",))
    host.save_grid_prefs("u1", "grid1", prefs)
    assert host.get_grid_prefs("u1", "grid1") == prefs


def test_filter_state_from_request() -> None:
    host = InMemoryHost(filter_state={"period": ("2024-01",)})
    state = host.filter_state_from_request(object())
    assert state["period"] == ("2024-01",)


@pytest.mark.parametrize(
    ("user", "subject"),
    [(SimpleUser("ada"), "ada"), (UnauthenticatedUser(), None), (None, None)],
    ids=["authenticated", "anonymous", "no-auth-middleware"],
)
def test_starlette_host_identity_and_preferences_across_requests(
    user: BaseUser | None, subject: str | None
) -> None:
    scope: dict[str, object] = {"type": "http"} if user is None else {"type": "http", "user": user}

    class _Request:
        def __init__(self) -> None:
            self.scope = scope

    first = StarletteGridViewHost(_Request())
    assert first.current_subject_id() == subject
    if subject is not None:
        first.save_grid_prefs(subject, "records", GridPrefs(searches=("q",)))
        second = StarletteGridViewHost(_Request())
        assert second.get_grid_prefs(subject, "records").searches == ("q",)
