"""Grid preference saves: every rule for a posted body, and the answers of all hosts."""

from __future__ import annotations

import json
from dataclasses import dataclass

from grid_view_spec.hosts.base import load_json
from grid_view_spec.types.grid_settings import GridSettingsPayload
from grid_view_spec.types.host import GridViewHost
from grid_view_spec.types.json import JsonObject, JsonScalar, is_json_object
from grid_view_spec.types.wire import is_object_list

MAX_BODY_BYTES = 2_621_440
MAX_GRID_ID_LENGTH = 100  # the column of the Django model

Answer = tuple[int, JsonObject]

SAVED: Answer = (200, {"status": "ok"})
LOCAL_ONLY: Answer = (
    200,
    {
        "status": "ok",
        "local_only": True,
        "message": "Anonymous user: preferences saved in browser localStorage",
    },
)


def _error(status: int, message: str) -> Answer:
    return status, {"status": "error", "message": message}


@dataclass(frozen=True, slots=True)
class PreferenceSave:
    """A valid save; a part that ``data`` does not carry keeps its stored value."""

    grid_id: str
    data: GridSettingsPayload


def search_items(value: object) -> list[JsonScalar]:
    """The plain values of a posted or stored list; nothing else can be a saved search."""
    items = value if is_object_list(value) else []
    return [item for item in items if item is None or isinstance(item, (str, int, float))]


def _posted_object(body: bytes) -> JsonObject:
    raw = load_json(body)
    text = json.dumps(raw, ensure_ascii=False)
    text.encode()  # a lone surrogate would break each later page of the user
    if not is_json_object(raw) or "\\u0000" in text.replace("\\\\", ""):  # PostgreSQL refuses it
        raise ValueError("not an object of plain text")
    return raw


def read_preference_save(body: bytes) -> PreferenceSave | Answer:
    """Return the save that ``body`` asks for, or the answer that refuses it."""
    if len(body) > MAX_BODY_BYTES:
        return _error(413, "Request body is too large")
    try:
        raw = _posted_object(body)
    except ValueError:
        return _error(400, "Invalid JSON")
    grid_id = raw.get("grid_id")
    if not isinstance(grid_id, str) or not grid_id:
        return _error(400, "Missing grid_id parameter")
    if len(grid_id) > MAX_GRID_ID_LENGTH:
        return _error(400, f"grid_id is longer than {MAX_GRID_ID_LENGTH} characters")
    data: GridSettingsPayload = {}
    col_presets, searches = raw.get("colPresets"), raw.get("searches")
    if is_json_object(col_presets):
        data["colPresets"] = col_presets
    if is_object_list(searches):
        data["searches"] = search_items(searches)
    return PreferenceSave(grid_id, data)


def save_preferences(host: GridViewHost, body: bytes) -> Answer:
    """Save the posted parts for the host's subject; return the status and JSON answer."""
    save = read_preference_save(body)
    if not isinstance(save, PreferenceSave):
        return save
    subject_id = host.current_subject_id()
    if subject_id is None:
        return LOCAL_ONLY
    host.save_grid_prefs(
        subject_id,
        save.grid_id,
        col_presets=save.data.get("colPresets"),
        searches=save.data.get("searches"),
    )
    return SAVED
