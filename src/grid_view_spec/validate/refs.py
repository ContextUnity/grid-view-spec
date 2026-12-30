from __future__ import annotations

from collections.abc import Callable, Iterable, Iterator, Mapping
from dataclasses import fields
from types import UnionType
from typing import NamedTuple, get_args

from grid_view_spec.types.actions import (
    GridViewAction,
    GridViewActions,
    GridViewExportAction,
    GridViewLinkAction,
    GridViewMenuAction,
)
from grid_view_spec.types.content import GridViewCards, GridViewKpi
from grid_view_spec.types.filters_v2 import GridViewFilter, GridViewFilters
from grid_view_spec.types.form import GridViewField, GridViewForm
from grid_view_spec.types.header import GridViewHeader as HeaderBlock
from grid_view_spec.types.layout import GridViewArea
from grid_view_spec.types.link_url import is_safe_link_url
from grid_view_spec.types.media import GridViewGallery
from grid_view_spec.types.nav import GridViewNav, GridViewNavItem
from grid_view_spec.types.overlay import GridViewOverlay
from grid_view_spec.types.spec import GridViewBlock, GridViewSpec
from grid_view_spec.types.table_v2 import GridViewTable
from grid_view_spec.types.toolbar import GridViewToolbar

# A link ``target`` with one of these is the HTML attribute, not a block id.
_HTML_LINK_TARGETS = frozenset({"_blank", "_self", "_parent", "_top"})


def iter_nested_specs(spec: GridViewSpec) -> Iterator[GridViewSpec]:
    yield spec
    for block in spec.blocks:
        if isinstance(block, GridViewOverlay) and block.spec is not None:
            yield from iter_nested_specs(block.spec)


def build_block_index(spec: GridViewSpec) -> dict[str, GridViewBlock]:
    index: dict[str, GridViewBlock] = {}
    for nested in iter_nested_specs(spec):
        for block in nested.blocks:
            index[block.id] = block
    return index


def iter_area_block_ids(area: GridViewArea) -> Iterator[str]:
    yield from area.blocks
    for child in area.areas:
        yield from iter_area_block_ids(child)


def collect_layout_block_ids(spec: GridViewSpec) -> set[str]:
    return set(iter_area_block_ids(spec.layout.root))


def collect_area_ids(area: GridViewArea) -> set[str]:
    ids = {area.id}
    for child in area.areas:
        ids |= collect_area_ids(child)
    return ids


def iter_all_blocks(spec: GridViewSpec) -> Iterator[GridViewBlock]:
    for nested in iter_nested_specs(spec):
        yield from nested.blocks


def iter_action_targets(action: GridViewAction) -> Iterator[str]:
    """Block ids that ``action`` and the items of a menu, at every depth, point at."""
    html_target = isinstance(action, GridViewLinkAction) and action.target in _HTML_LINK_TARGETS
    if action.target and not html_target:
        yield action.target
    if isinstance(action, GridViewMenuAction):
        for item in action.items:
            yield from iter_action_targets(item)


def iter_actions(block: GridViewBlock) -> Iterator[GridViewAction]:
    if isinstance(block, GridViewActions):
        for action in block.items:
            yield action
            if isinstance(action, GridViewMenuAction):
                yield from action.items
    elif isinstance(block, GridViewForm) and block.submit:
        yield block.submit
    elif isinstance(block, GridViewTable) and block.row_action:
        yield block.row_action
    elif isinstance(block, HeaderBlock) and block.entity:
        yield from block.entity.links


def search_bind_target(toolbar: GridViewToolbar) -> str | None:
    if toolbar.search is None:
        return None
    if toolbar.search.bind:
        return toolbar.search.bind
    return toolbar.target


class BoundSearch(NamedTuple):
    """The toolbars whose search is bound to one table id."""

    table: str
    toolbars: list[str]
    first: str


def iter_bound_searches(spec: GridViewSpec) -> Iterator[BoundSearch]:
    toolbars: dict[str, list[str]] = {}
    for block in iter_all_blocks(spec):
        if isinstance(block, GridViewToolbar):
            target = search_bind_target(block)
            if target is not None:
                toolbars.setdefault(target, []).append(block.id)
    for table, ids in toolbars.items():
        yield BoundSearch(table, ids, ids[0])


class BlockUrl(NamedTuple):
    path: str
    url: str


def _nav_items(block: GridViewNav) -> Iterator[GridViewNavItem]:
    pending = list(block.items)
    while pending:
        item = pending.pop()
        pending.extend(item.children)
        yield item


def iter_link_urls(block: GridViewBlock) -> Iterator[BlockUrl]:
    """Every link URL written in ``block``, with its path inside the block."""
    for action in iter_actions(block):
        if isinstance(action, GridViewLinkAction):
            yield BlockUrl(f"actions.{action.id}.href", action.href)
        elif isinstance(action, GridViewExportAction):
            yield BlockUrl(f"actions.{action.id}.endpoint", action.endpoint)
    if isinstance(block, GridViewNav):
        for item in _nav_items(block):
            yield BlockUrl(f"items.{item.id}.href", item.href)
    elif isinstance(block, GridViewCards):
        for card in block.cards:
            yield BlockUrl(f"cards.{card.id}.href", card.href)
    elif isinstance(block, GridViewKpi):
        for idx, item in enumerate(block.items):
            if item.href:
                yield BlockUrl(f"items[{idx}].href", item.href)
    elif isinstance(block, GridViewForm):
        yield BlockUrl("endpoint", block.endpoint)
    elif isinstance(block, GridViewTable):
        if block.empty_action_href:
            yield BlockUrl("empty_action_href", block.empty_action_href)
        if block.pagination is not None:
            yield BlockUrl("pagination.fragment_endpoint", block.pagination.fragment_endpoint)
            yield BlockUrl("pagination.page_endpoint", block.pagination.page_endpoint)


def _table_addresses(table: GridViewTable) -> Iterator[tuple[str, object]]:
    if table.column_source is not None:
        yield "column_source.endpoint", table.column_source.endpoint
    if table.pagination is not None:
        yield "pagination.fragment_endpoint", table.pagination.fragment_endpoint
    yield "extra.dictionary_url", table.extra.get("dictionary_url")
    for column in table.columns:
        if column.filter is not None:
            path = f"columns.{column.id}.filter.options_endpoint"
            yield path, column.filter.options_endpoint


def _filters_addresses(filters: GridViewFilters) -> Iterator[tuple[str, object]]:
    yield "fragment_endpoint", filters.fragment_endpoint
    yield "facets_endpoint", filters.facets_endpoint
    for item in filters.schema:
        yield f"schema.{item.id}.options_endpoint", item.options_endpoint


def _nav_addresses(nav: GridViewNav) -> Iterator[tuple[str, object]]:
    for item in _nav_items(nav):
        yield f"items.{item.id}.extra.hx_get", item.extra.get("hx_get")
        yield f"items.{item.id}.extra.action_url", item.extra.get("action_url")
    yield "extra.create_url", nav.extra.get("create_url")
    options = nav.extra.get("create_options")
    for index, option in enumerate(options if isinstance(options, (list, tuple)) else ()):
        if isinstance(option, Mapping):
            yield f"extra.create_options.{index}.hx_get", option.get("hx_get")


def _data_addresses(block: GridViewBlock) -> Iterator[tuple[str, object]]:
    if block.lazy is not None:
        yield "lazy.endpoint", block.lazy.endpoint
    if isinstance(block, (GridViewTable, GridViewGallery)) and block.datasource is not None:
        yield "datasource.endpoint", block.datasource.endpoint
    if isinstance(block, GridViewTable):
        yield from _table_addresses(block)
    elif isinstance(block, GridViewFilters):
        yield from _filters_addresses(block)
    elif isinstance(block, GridViewNav):
        yield from _nav_addresses(block)
    elif isinstance(block, GridViewForm):
        yield "endpoint", block.endpoint


def iter_data_urls(block: GridViewBlock) -> Iterator[BlockUrl]:
    """Every address that ``block`` loads data or HTML from or sends a form to.

    ``table.edit.commit_endpoint`` is a row template and has its own check.
    """
    links = {link.path for link in iter_link_urls(block)}
    for path, url in _data_addresses(block):
        # The renderer and the runtime trim some of them, so "\u00a0//host" would name a host.
        if not isinstance(url, str) or not (address := url.strip()):
            continue
        # The rule for link URLs reports a wrong scheme of the addresses that it also covers.
        if path not in links or is_safe_link_url(address):
            yield BlockUrl(path, address)


class Entry(NamedTuple):
    """One map entry or listed name, with the filter or form field it names."""

    key: str
    value: object
    definition: GridViewField | GridViewFilter | None = None


Names = Mapping[str, object] | tuple[str, ...]


def _entries(
    names: Names, definitions: Mapping[str, GridViewField | GridViewFilter]
) -> Iterator[Entry]:
    pairs = names.items() if isinstance(names, Mapping) else ((name, None) for name in names)
    for key, value in pairs:
        yield Entry(key, value, definitions.get(key))


def _map_entries(names: Mapping[str, object]) -> Iterator[Entry]:
    return _entries(names, {})


def _field_entries(items: Iterable[GridViewField], names: Names) -> Iterator[Entry]:
    first: dict[str, GridViewField] = {}
    for item in items:
        first.setdefault(item.name, item)
    return _entries(names, first)


def _filter_entries(items: Iterable[GridViewFilter], names: Names) -> Iterator[Entry]:
    return _entries(names, {item.id: item for item in items})


def _distinct_ids(items: Iterable[GridViewFilter]) -> Iterable[str]:
    return dict.fromkeys(item.id for item in items)


def _layout_blocks(spec: GridViewSpec) -> Iterable[str]:
    return dict.fromkeys(iter_area_block_ids(spec.layout.root))


def _optional(value: object) -> tuple[object, ...]:
    return () if value is None else (value,)


def _classes(union: UnionType) -> dict[str, type]:
    """The dataclasses of ``union`` by the default of their ``type`` field."""
    return {
        str(item.default): cls
        for cls in get_args(union)
        for item in fields(cls)
        if item.name == "type"
    }


BLOCK_CLASSES = _classes(GridViewBlock)
ACTION_CLASSES = _classes(GridViewAction)


def _block_of_type(block: GridViewBlock, name: str) -> tuple[GridViewBlock, ...]:
    return (block,) if isinstance(block, BLOCK_CLASSES[name]) else ()


def _action_of_type(action: GridViewAction, name: str) -> tuple[GridViewAction, ...]:
    return (action,) if isinstance(action, ACTION_CLASSES[name]) else ()


# The collection sources that ``grid-view-spec.rules.v2.json`` names and describes.
SOURCES: dict[str, Callable[..., Iterable[object]]] = {
    "list": tuple,
    "entries": _map_entries,
    "optional": _optional,
    "block": _block_of_type,
    "action": _action_of_type,
    "specs": iter_nested_specs,
    "all_blocks": iter_all_blocks,
    "layout_blocks": _layout_blocks,
    "actions": iter_actions,
    "action_targets": iter_action_targets,
    "bound_searches": iter_bound_searches,
    "link_urls": iter_link_urls,
    "data_urls": iter_data_urls,
    "distinct_ids": _distinct_ids,
    "field_entries": _field_entries,
    "filter_entries": _filter_entries,
}
