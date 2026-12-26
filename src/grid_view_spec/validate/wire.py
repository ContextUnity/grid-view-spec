"""Encode :class:`GridViewSpec` dataclasses into JSON-serializable wire objects.

Wire format is a tree of ``dict`` / ``list`` / scalars produced by walking every
dataclass field recursively (:func:`spec_to_wire`). The ``wire_*`` readers are used
by :mod:`grid_view_spec.wire_decode` when parsing untrusted input back into typed
values: each reads one key and rejects a value of another type.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import fields, is_dataclass
from typing import TypeVar

from grid_view_spec.types.json import JsonObject, JsonValue
from grid_view_spec.types.result import GridViewDiagnostic
from grid_view_spec.types.spec import GridViewSpec
from grid_view_spec.types.wire import (
    WireObject,
    WireValue,
    is_object_list,
    is_object_tuple,
    is_wire_mapping,
)

INVALID_WIRE = "INVALID_WIRE"

T = TypeVar("T", bound=str)
V = TypeVar("V")
D = TypeVar("D")


class WireError(ValueError):
    """A wire object cannot be decoded; ``path`` names the place, such as ``blocks.0.type``."""

    def __init__(self, message: str, path: str | int = "") -> None:
        super().__init__(message)
        self.path = str(path)

    def inside(self, step: str | int) -> WireError:
        """This error, seen from the object or list that holds its place under ``step``."""
        self.path = ".".join(filter(None, (str(step), self.path)))
        return self

    def diagnostic(self, prefix: str = "") -> GridViewDiagnostic:
        path = ".".join(filter(None, (prefix, self.path)))
        return GridViewDiagnostic("error", INVALID_WIRE, path, str(self))


def _read(
    raw: Mapping[str, object],
    key: str,
    default: D,
    parse: Callable[[object], V | None],
    expected: str,
) -> V | D:
    """Return ``raw[key]``, or ``default`` when it is absent.

    The one rule of every reader: a present value of another type, for which ``parse``
    gives ``None``, is rejected, so that the author sees the mistake. Null is absent only
    where the default is null.
    """
    value = raw.get(key, default)
    if value is None and default is None:
        return default
    parsed = parse(value)
    if parsed is None:
        raise WireError(f"expected {expected}", key)
    return parsed


def _read_items(
    raw: Mapping[str, object], key: str, parse: Callable[[object], V | None], expected: str
) -> tuple[V, ...]:
    items: list[V] = []
    for index, item in enumerate(wire_list(raw, key)):
        parsed = parse(item)
        if parsed is None:
            raise WireError(f"expected {expected}", f"{key}.{index}")
        items.append(parsed)
    return tuple(items)


def _str(value: object) -> str | None:
    return value if isinstance(value, str) else None


def _bool(value: object) -> bool | None:
    return value if isinstance(value, bool) else None


def _int(value: object) -> int | None:
    """Accept ``3.0`` as 3, as JSON Schema does."""
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _str_or_int(value: object) -> str | int | None:
    return value if isinstance(value, str) else _int(value)


def _str_or_number(value: object) -> str | int | float | None:
    return value if isinstance(value, float) else _str_or_int(value)


def _list(value: object) -> list[object] | None:
    return value if is_object_list(value) else None


def wire_literal(raw: Mapping[str, object], key: str, allowed: frozenset[T], default: T) -> T:
    """Return the member of ``allowed`` equal to ``raw[key]``; ``default`` when it is absent.

    A present value outside ``allowed`` is rejected: a renamed or misspelled
    enum must not silently become the default.
    """
    if key not in raw:
        return default
    value = raw[key]
    for candidate in allowed:
        if value == candidate:
            return candidate
    expected = ", ".join(sorted(str(item) for item in allowed))
    raise WireError(f"{key}: {value!r} is not one of: {expected}", key)


def wire_optional_literal(raw: Mapping[str, object], key: str, allowed: frozenset[T]) -> T | None:
    """Like :func:`wire_literal`, with ``None`` for an absent or null value."""
    return None if raw.get(key) is None else wire_literal(raw, key, allowed, next(iter(allowed)))


def wire_str(raw: Mapping[str, object], key: str, default: str = "") -> str:
    return _read(raw, key, default, _str, "a string")


def wire_optional_str(raw: Mapping[str, object], key: str) -> str | None:
    return _read(raw, key, None, _str, "a string or null")


def wire_bool(raw: Mapping[str, object], key: str, default: bool = False) -> bool:
    return _read(raw, key, default, _bool, "a boolean")


def wire_int(raw: Mapping[str, object], key: str, default: int = 0) -> int:
    return _read(raw, key, default, _int, "an integer")


def wire_optional_int(raw: Mapping[str, object], key: str) -> int | None:
    return _read(raw, key, None, _int, "an integer or null")


def wire_str_or_int(raw: Mapping[str, object], key: str, default: str | int = "") -> str | int:
    return _read(raw, key, default, _str_or_int, "a string or an integer")


def wire_optional_str_or_int(raw: Mapping[str, object], key: str) -> str | int | None:
    return _read(raw, key, None, _str_or_int, "a string, an integer, or null")


def wire_number(raw: Mapping[str, object], key: str) -> str | int | float:
    return _read(raw, key, "", _str_or_number, "a string or a number")


def wire_optional_number(raw: Mapping[str, object], key: str) -> str | int | float | None:
    return _read(raw, key, None, _str_or_number, "a string, a number, or null")


def wire_list(raw: Mapping[str, object], key: str) -> list[object]:
    return _read(raw, key, list[object](), _list, "a list")


def wire_str_tuple(raw: Mapping[str, object], key: str) -> tuple[str, ...]:
    return _read_items(raw, key, _str, "a string")


def wire_int_tuple(raw: Mapping[str, object], key: str) -> tuple[int, ...]:
    return _read_items(raw, key, _int, "an integer")


def wire_json_value(value: object) -> JsonValue:
    """Decode a JSON leaf or a nested structure."""
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    if is_wire_mapping(value):
        return wire_json_object(value)
    if is_object_list(value) or is_object_tuple(value):
        return tuple(wire_json_at(index, item) for index, item in enumerate(value))
    raise WireError("expected a JSON value")


def wire_json_object(raw: object) -> JsonObject:
    """Decode an object that holds any JSON values."""
    if not is_wire_mapping(raw):
        raise WireError("expected an object")
    return {key: wire_json_at(key, item) for key, item in raw.items()}


def wire_json_at(step: str | int, value: object) -> JsonValue:
    """Decode the JSON value found under ``step``."""
    try:
        return wire_json_value(value)
    except WireError as exc:
        raise exc.inside(step)


def spec_to_wire(spec: GridViewSpec) -> WireObject:
    """Serialize a :class:`GridViewSpec` into its wire (JSON) representation."""
    encoded = _encode_value(spec)
    if not isinstance(encoded, dict):
        raise TypeError("spec wire root must be a dict")
    return encoded


def _encode_value(value: object) -> WireValue:
    """Recursively encode dataclasses, mappings, sequences, and scalars."""
    if is_dataclass(value):
        return {field.name: _encode_value(getattr(value, field.name)) for field in fields(value)}
    if is_wire_mapping(value):
        return {key: _encode_value(item) for key, item in value.items()}
    if is_object_tuple(value) or is_object_list(value):
        return [_encode_value(item) for item in value]
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    raise TypeError(f"unsupported wire value: {type(value)!r}")
