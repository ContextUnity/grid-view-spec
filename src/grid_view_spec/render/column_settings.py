"""Column settings metadata for GridViewTable render + JS boot."""

from __future__ import annotations

from typing import TypedDict

from grid_view_spec.search.cells import is_number_column
from grid_view_spec.types.json import JsonObject, json_attr
from grid_view_spec.types.table_v2 import GridViewColumn, GridViewColumnGroup, GridViewTable


class ColumnSettingsLeafMeta(TypedDict):
    exportable: bool
    hide: bool


class ColumnSettingsMeta(TypedDict, total=False):
    colId: str
    label: str
    hide: bool
    menuGroup: str
    exportable: bool
    columnFilter: str
    isGroup: bool
    columnKeys: list[str]
    leafMeta: dict[str, ColumnSettingsLeafMeta]


def column_filter_wire(column: GridViewColumn) -> str:
    """Kind of the filter control in the header; ``nosearch`` has none."""
    kind = column.filter.type if column.filter is not None else ""
    if kind in ("set", "text"):
        return "list" if kind == "set" else "text"
    if not kind and not column.searchable:
        return "nosearch"
    return "numeric" if is_number_column(column) else "default"


def _column_meta_entry(column: GridViewColumn) -> ColumnSettingsMeta:
    return {
        "colId": column.id,
        "label": column.label,
        "hide": column.hidden,
        "menuGroup": column.menu_group,
        "exportable": column.exportable,
        "columnFilter": column_filter_wire(column),
        "isGroup": False,
    }


def _group_settings_id(group: GridViewColumnGroup) -> str:
    if group.id:
        return group.id
    if group.columns:
        return "-".join(group.columns)
    return group.label


def table_column_settings_meta(table: GridViewTable) -> list[ColumnSettingsMeta]:
    """Build JS column-settings descriptors (flat + grouped headers)."""
    groups = table.header.groups
    if not groups:
        return [_column_meta_entry(column) for column in table.columns]

    by_id = {column.id: column for column in table.columns}
    grouped_keys: set[str] = set()
    key_to_group: dict[str, tuple[GridViewColumnGroup, str]] = {}
    for group in groups:
        group_id = f"group:{_group_settings_id(group)}"
        for key in group.columns:
            grouped_keys.add(key)
            key_to_group[key] = (group, group_id)

    emitted_groups: set[str] = set()
    units: list[ColumnSettingsMeta] = []
    for column in table.columns:
        if column.id in grouped_keys:
            group, group_id = key_to_group[column.id]
            if group_id in emitted_groups:
                continue
            emitted_groups.add(group_id)
            leaves = [by_id[key] for key in group.columns if key in by_id]
            units.append(
                {
                    "colId": group_id,
                    "label": group.label,
                    "hide": all(leaf.hidden for leaf in leaves),
                    "menuGroup": "",
                    "exportable": True,
                    "isGroup": True,
                    "columnKeys": list(group.columns),
                    "leafMeta": {
                        leaf.id: {
                            "exportable": leaf.exportable,
                            "hide": leaf.hidden,
                        }
                        for leaf in leaves
                    },
                }
            )
        else:
            units.append(_column_meta_entry(column))
    return units


def table_column_settings_render_extra(table: GridViewTable) -> JsonObject:
    """Resolved-block extras consumed by ``table.html``."""
    meta = table_column_settings_meta(table)
    groups_order = list(table.header.groups_order)
    if not groups_order and table.header.groups:
        groups_order = [group.label for group in table.header.groups]
    return {
        "column_meta_json": json_attr(meta),
        "column_groups_order_json": json_attr(groups_order),
    }
