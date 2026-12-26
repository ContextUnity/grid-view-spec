"""Row field interpolation for table row actions and commit URLs."""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping
from urllib.parse import quote

from grid_view_spec.types.json import JsonObject, JsonValue, json_attr
from grid_view_spec.types.link_url import dot_parts, is_same_site_url, url_site

_FIELD = re.compile(r"\{([^{}]+)\}")
_CONTROL = re.compile(r"[\x00-\x1f\x7f]")


def _fill(template: str, row: Mapping[str, object], text: Callable[[str], str]) -> str:
    """Fill each ``{field}`` once: braces that come from a value are never a placeholder."""

    def value(match: re.Match[str]) -> str:
        name = match[1]
        if name.startswith("__") or name not in row:
            return match[0]
        return text("" if row[name] is None else str(row[name]))

    return _FIELD.sub(value, template)


def interpolate_row_fields(template: str, row: Mapping[str, object]) -> str:
    """Replace ``{field}`` placeholders using plain row values (skips ``__`` keys)."""
    return _fill(template, row, str)


def row_link_url(href_template: str, row: Mapping[str, object]) -> str:
    """Resolve a ``GridViewLinkAction`` href for one table row; ``""`` means no link.

    A template that is one ``{field}`` takes a complete path of the same site from the row, not
    an absolute address. In any other template a value is encoded as one part of the path or
    query.
    """
    if _FIELD.fullmatch(href_template):
        url = _fill(href_template, row, str)
        return url if is_same_site_url(url) and not _CONTROL.search(url) else ""
    url = _fill(href_template, row, lambda value: quote(value, safe="", errors="replace"))
    # Values can still form "//host" or ".." together, so the finished address must have the
    # site and the dot parts of the template itself.
    same = url_site(url) == url_site(href_template) and dot_parts(url) == dot_parts(href_template)
    return url if same else ""


def row_action_params(params: Mapping[str, JsonValue], row: Mapping[str, object]) -> JsonObject:
    """Interpolate action params that contain ``{field}`` placeholders."""
    resolved: JsonObject = {}
    for key, value in params.items():
        if isinstance(value, str):
            resolved[key] = interpolate_row_fields(value, row)
        else:
            resolved[key] = value
    return resolved


def row_action_params_json(params: Mapping[str, JsonValue], row: Mapping[str, object]) -> str:
    """JSON-encode interpolated row action params for data attributes."""
    return json_attr(row_action_params(params, row))
