from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Protocol
from urllib.parse import urlencode

from grid_view_spec.types.json import JsonObject, empty_json_map

JsonScalar = str | int | float | bool | None


def append_query(base: str, params: Mapping[str, str]) -> str:
    """Append ``params`` to a host route URL in stable key order."""
    if not params:
        return base
    return f"{base}?{urlencode(sorted(params.items()))}"


@dataclass(frozen=True, slots=True)
class GridPrefs:
    col_presets: JsonObject = field(default_factory=empty_json_map)
    searches: tuple[JsonScalar, ...] = ()


@dataclass(frozen=True, slots=True)
class GridViewHostConfig:
    default_locale: str = "en"
    export_pdf_route: str = "export_pdf"
    export_xlsx_route: str = "export_xlsx"
    grid_prefs_route: str = "grid_prefs"
    lazy_route: str = "lazy"
    ag_grid_cdn_url: str = ""
    echarts_cdn_url: str = ""
    htmx_cdn_url: str = ""


class GridViewHost(Protocol):
    """Framework adapter — not part of the spec contract."""

    def translate(self, key: str, /) -> str: ...

    def url_for(self, route: str, /, **params: str) -> str: ...

    def template_exists(self, name: str, /) -> bool: ...

    def render_host_template(self, name: str, context: JsonObject, /) -> str: ...

    def get_grid_prefs(self, subject_id: str, grid_id: str, /) -> GridPrefs: ...

    def save_grid_prefs(
        self,
        subject_id: str,
        grid_id: str,
        /,
        *,
        col_presets: JsonObject | None = None,
        searches: Sequence[JsonScalar] | None = None,
    ) -> None:
        """Write only the given parts; ``None`` keeps the stored value, an empty one clears it."""
        ...

    def filter_state_from_request(self, spec: object, /) -> Mapping[str, object]: ...

    def current_subject_id(self) -> str | None: ...

    def hidden_form_fields(self) -> Mapping[str, str]: ...
