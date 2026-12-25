"""Table inline-edit render metadata for ``GridViewTable.edit``."""

from __future__ import annotations

from dataclasses import dataclass

from grid_view_spec.types.json import JsonObject, json_attr
from grid_view_spec.types.table_v2 import (
    GridViewColumn,
    GridViewEditor,
    GridViewEditorType,
    GridViewTable,
    resolve_column_editor,
)

# Validator kind -> HTML constraint attribute enforced by the browser before commit.
_VALIDATOR_ATTRS = {
    "min": "min",
    "max": "max",
    "min_length": "minlength",
    "max_length": "maxlength",
    "pattern": "pattern",
}


@dataclass(frozen=True, slots=True)
class ColumnEditorView:
    """Template view of one column editor."""

    editor: GridViewEditor
    attrs: tuple[tuple[str, str], ...]

    @property
    def type(self) -> GridViewEditorType:
        return self.editor.type

    @property
    def input_type(self) -> str:
        return self.editor.type if self.editor.type in ("number", "date") else "text"

    def input_value(self, value: object) -> str:
        if value is None:
            return ""
        return str(value)[:10] if self.editor.type == "date" else str(value)


def column_editor_view(col: GridViewColumn) -> ColumnEditorView | None:
    """Editor view for the table template, or ``None`` for a read-only column."""
    editor = resolve_column_editor(col)
    if editor is None:
        return None
    attrs: list[tuple[str, str]] = []
    if editor.placeholder:
        attrs.append(("placeholder", editor.placeholder))
    if editor.type == "number":
        attrs.append(("step", "any"))
    for validator in editor.validators:
        if validator.kind == "required":
            attrs.append(("required", "required"))
        elif validator.kind in _VALIDATOR_ATTRS and validator.value is not None:
            attrs.append((_VALIDATOR_ATTRS[validator.kind], str(validator.value)))
    return ColumnEditorView(
        editor=editor,
        attrs=tuple(attrs),
    )


def column_editor_config(col: GridViewColumn) -> JsonObject | None:
    """Wire config of one column editor, shared by both table backends."""
    view = column_editor_view(col)
    if view is None:
        return None
    editor = view.editor
    meta: JsonObject = {
        "id": col.id,
        "field": col.field or col.id,
        "editor": editor.type,
    }
    if editor.display_field:
        meta["displayField"] = editor.display_field
    if editor.empty_label:
        meta["emptyLabel"] = editor.empty_label
    if editor.options:
        meta["options"] = tuple(
            {"value": option.value, "label": option.label} for option in editor.options
        )
    if view.attrs:
        meta["attrs"] = dict(view.attrs)
    return meta


def table_edit_config(block: GridViewTable) -> JsonObject | None:
    """Edit config of a table, or ``None`` when nothing is editable."""
    edit = block.edit
    if edit is None:
        return None
    editable = tuple(
        config for col in block.columns if (config := column_editor_config(col)) is not None
    )
    if not editable:
        return None
    payload: JsonObject = {
        "mode": edit.mode,
        "confirm": edit.confirm,
        "columns": editable,
    }
    if edit.commit_endpoint:
        payload["commitEndpoint"] = edit.commit_endpoint
    if edit.commit_callback:
        payload["commitCallback"] = edit.commit_callback
    return payload


def table_edit_config_json(block: GridViewTable) -> str:
    """Serialize edit config for ``data-cm-table-edit`` on the table shell."""
    payload = table_edit_config(block)
    if payload is None:
        return ""
    return json_attr(payload)
