"""The named checks of ``grid-view-spec.rules.v2.json``, which describes each of them."""

from __future__ import annotations

from collections.abc import Callable, Mapping

from grid_view_spec.types.filters_v2 import GridViewFilters, is_set_filter_model
from grid_view_spec.types.form import GridViewField
from grid_view_spec.types.json import JsonValue
from grid_view_spec.types.link_url import is_safe_link_url, is_same_site_row_url, is_same_site_url
from grid_view_spec.types.spec import GridViewBlock


def _form_value(value: JsonValue, field: GridViewField) -> bool:
    if value is None:
        return True
    if field.type in ("text", "textarea", "date"):
        return isinstance(value, str)
    if field.type == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if field.type == "select":
        return isinstance(value, str) and value in {option.value for option in field.options}
    if field.type == "multiselect":
        if not isinstance(value, (list, tuple)):
            return False
        items = [item for item in value if isinstance(item, str)]
        known = {option.value for option in field.options}
        return len(items) == len(value) == len(set(items)) and known.issuperset(items)
    if field.type == "boolean":
        return isinstance(value, bool)
    if field.type == "date_range":
        if not isinstance(value, Mapping):
            return False
        bounds: Mapping[str, JsonValue] = value
        return set(bounds) == {"start", "end"} and all(
            bound is None or isinstance(bound, str) for bound in bounds.values()
        )
    return False


def _filter_target_match(
    blocks: Mapping[str, GridViewBlock], filters: str, target: str | None
) -> bool:
    block = blocks.get(filters)
    return not isinstance(block, GridViewFilters) or block.target == target


def _registered_renderer(
    renderer: str,
    backend: str,
    registered: tuple[str, ...],
    builtin: list[str],
    simple_only: list[str],
) -> bool:
    if renderer in registered:
        return True
    if backend == "ag_grid" and renderer in simple_only:
        return False
    return not registered or renderer in builtin


CHECKS: dict[str, Callable[..., bool]] = {
    "safe_url": is_safe_link_url,
    "same_site_url": is_same_site_url,
    "same_site_row_url": is_same_site_row_url,
    "form_value": _form_value,
    "set_filter_model": is_set_filter_model,
    "filter_target_match": _filter_target_match,
    "registered_renderer": _registered_renderer,
}
