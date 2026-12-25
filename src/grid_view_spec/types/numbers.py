"""Numeric coercion helpers for rows, charts, and aggregates."""

from __future__ import annotations

from decimal import Decimal


def parse_number(value: object) -> float | None:
    """Parse a grid cell or wire value to ``float``; non-numeric → ``None``.

    Handles locale-style strings (spaces, comma decimals). ``bool`` values map to
    ``0.0`` / ``1.0`` like ``float(bool)``.
    """
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        return float(value)
    if isinstance(value, (int, float, Decimal)):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value.replace(" ", "").replace(",", "."))
        except ValueError:
            return None
    try:
        return float(str(value).replace(" ", "").replace(",", "."))
    except (TypeError, ValueError):
        return None
