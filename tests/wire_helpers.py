"""Typed narrowing helpers for asserting on wire (``object``-typed) payloads in tests."""

from __future__ import annotations

from grid_view_spec.types.wire import is_object_list, is_wire_mapping


def as_str(value: object) -> str:
    """Narrow a wire value to ``str`` for typed substring/equality assertions."""
    assert isinstance(value, str), f"expected str, got {type(value)!r}"
    return value


def put(value: object, place: tuple[str | int, ...], new: object) -> object:
    """A copy of the wire ``value`` with ``new`` at ``place``."""
    if not place:
        return new
    step, rest = place[0], place[1:]
    if is_object_list(value):
        return [put(item, rest, new) if index == step else item for index, item in enumerate(value)]
    assert is_wire_mapping(value) and isinstance(step, str)
    return {**value, step: put(value.get(step), rest, new)}
