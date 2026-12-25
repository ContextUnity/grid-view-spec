"""JSON value contracts used at GridViewSpec typing boundaries.

``JsonValue`` / ``JsonObject`` describe host-controlled extension payloads
(``extra``, chart options, form values) that must remain JSON-serializable.
"""

from __future__ import annotations

import json
import math
from collections.abc import Mapping
from typing import TypeAlias, TypeGuard

from grid_view_spec.types.wire import is_object_dict, is_object_list, is_object_tuple

JsonScalar: TypeAlias = str | int | float | bool | None

# JSON-serializable leaf contract (architecture doc Typing Boundaries).
JsonValue: TypeAlias = (
    JsonScalar | Mapping[str, "JsonValue"] | list["JsonValue"] | tuple["JsonValue", ...]
)
JsonObject: TypeAlias = dict[str, JsonValue]
RowDict: TypeAlias = Mapping[str, JsonValue]


def empty_json_map() -> dict[str, JsonValue]:
    """Return a new empty :class:`JsonObject` for dataclass field defaults."""
    return {}


def _finite(value: object) -> object:
    """Copy ``value`` with non-finite floats replaced by ``None``."""
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if is_object_dict(value):
        return {key: _finite(item) for key, item in value.items()}
    if is_object_list(value) or is_object_tuple(value):
        return [_finite(item) for item in value]
    return value


def json_attr(value: object) -> str:
    """Serialize JSON for HTML ``data-*`` attributes.

    ``NaN`` and infinities are written as ``null``: browsers reject them in JSON.
    """
    return json.dumps(
        _finite(value),
        ensure_ascii=False,
        default=str,
        allow_nan=False,
        separators=(",", ":"),
    )


def json_script(value: object) -> str:
    """:func:`json_attr` for the body of a ``<script>``: no text in it can end the element."""
    serialized = json_attr(value)
    return serialized.replace("&", "\\u0026").replace("<", "\\u003c").replace(">", "\\u003e")


def is_json_object(value: object) -> TypeGuard[JsonObject]:
    return isinstance(value, dict)


def is_json_value_list(value: object) -> TypeGuard[list[JsonValue]]:
    return isinstance(value, list)


def as_str_object_dict(value: object) -> dict[str, object]:
    if not is_object_dict(value):
        return {}
    return {str(k): v for k, v in value.items()}


def json_object_list_from(value: object | None) -> list[JsonObject]:
    if value is None or not is_object_list(value):
        return []
    objects: list[JsonObject] = []
    for item in value:
        if is_json_object(item):
            objects.append(item)
    return objects
