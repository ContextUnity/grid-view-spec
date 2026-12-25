"""Grid preference saves: payload parsing, answers, and the merge with stored values."""

from __future__ import annotations

import json
from dataclasses import dataclass

from grid_view_spec.types.grid_settings import GridSettingsPayload
from grid_view_spec.types.host import GridPrefs, GridViewHost
from grid_view_spec.types.json import JsonObject, is_json_object
from grid_view_spec.types.wire import is_object_list


def _parse_prefs_payload(body: bytes) -> GridSettingsPayload | None:
    try:
        raw: object = json.loads(body)
    except (ValueError, RecursionError):  # bad syntax or encoding, huge integer, deep nesting
        return None
    if not is_json_object(raw):
        return None
    payload: GridSettingsPayload = {}
    grid_id = raw.get("grid_id")
    if isinstance(grid_id, str):
        payload["grid_id"] = grid_id
    col_presets = raw.get("colPresets")
    if is_json_object(col_presets):
        payload["colPresets"] = col_presets
    searches = raw.get("searches")
    if is_object_list(searches):
        payload["searches"] = [
            item for item in searches if item is None or isinstance(item, (str, int, float))
        ]
    return payload


@dataclass(frozen=True, slots=True)
class PreferenceSave:
    """A valid save of a known user; the host reads and writes its own storage."""

    subject_id: str
    grid_id: str
    data: GridSettingsPayload

    def merged(self, stored: GridPrefs) -> GridPrefs:
        """Replace only the keys the payload carries: the runtime posts each one on its own."""
        return GridPrefs(
            col_presets=self.data.get("colPresets", stored.col_presets),
            searches=tuple(self.data["searches"]) if "searches" in self.data else stored.searches,
        )


SAVED: tuple[int, JsonObject] = (200, {"status": "ok"})


def read_preference_save(
    subject_id: str | None, body: bytes
) -> PreferenceSave | tuple[int, JsonObject]:
    """Return the save that ``body`` asks for, or the status and answer if nothing is stored."""
    data = _parse_prefs_payload(body)
    if data is None:
        return 400, {"status": "error", "message": "Invalid JSON"}
    grid_id = data.get("grid_id")
    if not grid_id:
        return 400, {"status": "error", "message": "Missing grid_id parameter"}
    if subject_id is None:
        return 200, {
            "status": "ok",
            "local_only": True,
            "message": "Anonymous user: preferences saved in browser localStorage",
        }
    return PreferenceSave(subject_id, grid_id, data)


def save_preferences(host: GridViewHost, body: bytes) -> tuple[int, JsonObject]:
    """Save the posted preferences for the host's subject; return the status and JSON answer."""
    save = read_preference_save(host.current_subject_id(), body)
    if not isinstance(save, PreferenceSave):
        return save
    stored = host.get_grid_prefs(save.subject_id, save.grid_id)
    host.save_grid_prefs(save.subject_id, save.grid_id, save.merged(stored))
    return SAVED
