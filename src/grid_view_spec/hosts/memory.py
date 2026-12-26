"""In-memory GridViewHost for unit tests and headless renderers."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from grid_view_spec.types.host import (
    GridPrefs,
    GridViewHost,
    GridViewHostConfig,
    append_query,
)
from grid_view_spec.types.json import JsonObject, JsonScalar


class MemoryPrefs:
    """Process-local grid preference storage."""

    def __init__(self) -> None:
        # Apart, so that a save of one part never has to read the other one.
        self._col_presets: dict[tuple[str, str], JsonObject] = {}
        self._searches: dict[tuple[str, str], tuple[JsonScalar, ...]] = {}

    def get(self, subject_id: str, grid_id: str) -> GridPrefs:
        key = subject_id, grid_id
        return GridPrefs(self._col_presets.get(key, {}), self._searches.get(key, ()))

    def save(
        self,
        subject_id: str,
        grid_id: str,
        *,
        col_presets: JsonObject | None = None,
        searches: Sequence[JsonScalar] | None = None,
    ) -> None:
        if col_presets is not None:
            self._col_presets[subject_id, grid_id] = col_presets
        if searches is not None:
            self._searches[subject_id, grid_id] = tuple(searches)


class InMemoryHost(GridViewHost):
    """Minimal :class:`GridViewHost` for tests — no framework dependencies."""

    def __init__(
        self,
        *,
        config: GridViewHostConfig | None = None,
        prefs: MemoryPrefs | None = None,
        translations: Mapping[str, str] | None = None,
        filter_state: Mapping[str, object] | None = None,
        subject_id: str | None = "test-subject",
    ) -> None:
        self.config = config or GridViewHostConfig()
        self.prefs = prefs or MemoryPrefs()
        self._translations = dict(translations or {})
        self._filter_state = dict(filter_state or {})
        self._subject_id = subject_id
        self._templates: dict[str, str] = {}

    def register_template(self, name: str, html: str) -> None:
        self._templates[name] = html

    def translate(self, key: str, /) -> str:
        return self._translations.get(key, key)

    def url_for(self, route: str, /, **params: str) -> str:
        base = f"/{route}"
        return append_query(base, params)

    def template_exists(self, name: str, /) -> bool:
        return name in self._templates

    def render_host_template(self, name: str, context: JsonObject, /) -> str:
        template = self._templates.get(name, "")
        for key, value in context.items():
            template = template.replace(f"{{{{ {key} }}}}", str(value))
        return template

    def get_grid_prefs(self, subject_id: str, grid_id: str, /) -> GridPrefs:
        return self.prefs.get(subject_id, grid_id)

    def save_grid_prefs(
        self,
        subject_id: str,
        grid_id: str,
        /,
        *,
        col_presets: JsonObject | None = None,
        searches: Sequence[JsonScalar] | None = None,
    ) -> None:
        self.prefs.save(subject_id, grid_id, col_presets=col_presets, searches=searches)

    def filter_state_from_request(self, spec: object, /) -> Mapping[str, object]:
        _ = spec
        return self._filter_state

    def current_subject_id(self) -> str | None:
        return self._subject_id

    def hidden_form_fields(self) -> Mapping[str, str]:
        return {}
