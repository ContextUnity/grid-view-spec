from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Literal, Protocol
from urllib.parse import parse_qsl, urlencode, urlsplit

from grid_view_spec.types.json import JsonObject, empty_json_map

JsonScalar = str | int | float | bool | None


def append_query(base: str, params: Mapping[str, str]) -> str:
    """Add ``params`` to an address in stable key order; they replace its own of the same name."""
    if not params:
        return base
    parts = urlsplit(base)
    own = [pair for pair in parse_qsl(parts.query, keep_blank_values=True) if pair[0] not in params]
    return parts._replace(query=urlencode([*own, *sorted(params.items())])).geturl()


@dataclass(frozen=True, slots=True)
class GridPrefs:
    col_presets: JsonObject = field(default_factory=empty_json_map)
    searches: tuple[JsonScalar, ...] = ()


DEFAULT_MAX_ROWS = 1_000_000  # a sheet of Excel holds 1,048,576


@dataclass(frozen=True, slots=True)
class GridViewHostConfig:
    default_locale: str = "en"
    # Locale of numbers that are stored as text; empty means ``default_locale``.
    data_locale: str = ""
    # Most rows that an export reads from a source; None means no limit.
    max_rows: int | Literal["default"] | None = "default"
    ag_grid_cdn_url: str = ""
    echarts_cdn_url: str = ""
    htmx_cdn_url: str = ""

    def __post_init__(self) -> None:
        limit: object = self.max_rows
        is_number = isinstance(limit, int) and not isinstance(limit, bool)
        if limit not in (None, "default") and not (is_number and limit > 0):
            raise ValueError(f"max_rows is {limit!r}; use a number above 0, or None for no limit")


class GridViewHost(Protocol):
    """Framework adapter — not part of the spec contract."""

    config: GridViewHostConfig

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


def host_locale(host: GridViewHost) -> str:
    """Locale in which ``host`` shows a page."""
    return host.config.default_locale or "en"


def row_limit(host: GridViewHost) -> int | None:
    """Most rows that an export of ``host`` reads from a source."""
    limit = host.config.max_rows
    return DEFAULT_MAX_ROWS if limit == "default" else limit


def data_locale(host: GridViewHost) -> str:
    """Locale in which ``host`` reads a number from text; never that of the visitor."""
    return host.config.data_locale or host_locale(host)
