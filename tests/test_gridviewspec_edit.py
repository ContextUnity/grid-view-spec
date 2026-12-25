"""GridViewTableEdit — cell/row modes, editable columns, commit endpoint/callback.

Boot contract (verified here at the Python layer):
  bootScope(root) → initAllSimpleTables(root) + initTableEdit(root)

  initTableEdit scans for [data-cm-table-edit] and mounts the edit UI:
    - pencil toggle:  .cm-table-edit-toggle
    - done button:    .cm-table-edit-done
  These DOM nodes are JS-injected; this test suite verifies the Python side
  (data-cm-table-edit attr) that triggers the JS boot.
"""

from __future__ import annotations

import json

import pytest

from grid_view_spec.hosts.memory import InMemoryHost
from grid_view_spec.render import render_grid_view_spec
from grid_view_spec.render.ag_grid import ag_grid_spec_config_json
from grid_view_spec.render.table_edit import table_edit_config_json
from grid_view_spec.types.actions import GridViewSelectOption
from grid_view_spec.types.form import GridViewValidator
from grid_view_spec.types.json import JsonValue
from grid_view_spec.types.layout import GridViewArea, GridViewLayout
from grid_view_spec.types.spec import GridViewSpec
from grid_view_spec.types.table_v2 import (
    GridViewColumn,
    GridViewEditor,
    GridViewTable,
    GridViewTableEdit,
)
from grid_view_spec.validate import codes, spec_to_wire, validate_spec
from grid_view_spec.wire_decode import decode_spec


def _spec(*blocks: GridViewTable) -> GridViewSpec:
    return GridViewSpec(
        id="page",
        blocks=blocks,
        layout=GridViewLayout(
            root=GridViewArea(id="root", type="stack", blocks=tuple(b.id for b in blocks)),
        ),
    )


def _editable_column(col_id: str = "department") -> GridViewColumn:
    return GridViewColumn(
        id=col_id,
        label="Відділення",
        field=f"{col_id}_id",
        editable=True,
        editor=GridViewEditor(
            type="select",
            display_field=col_id,
            empty_label="— (Не визначено)",
            options=(
                GridViewSelectOption(value="", label="Не вибрано"),
                GridViewSelectOption(value="1", label="Кардіологія"),
            ),
        ),
    )


# ---------------------------------------------------------------------------
# table_edit_config_json
# ---------------------------------------------------------------------------


def test_edit_config_json_row_mode_with_callback() -> None:
    table = GridViewTable(
        id="t",
        edit=GridViewTableEdit(mode="row", commit_callback="my_commit", confirm=True),
        columns=(_editable_column(),),
    )
    raw = table_edit_config_json(table)
    assert '"mode":"row"' in raw
    assert '"confirm":true' in raw
    assert '"commitCallback":"my_commit"' in raw
    assert '"editor":"select"' in raw


def test_edit_config_json_cell_mode_with_endpoint() -> None:
    table = GridViewTable(
        id="t",
        edit=GridViewTableEdit(mode="cell", commit_endpoint="/api/update/"),
        columns=(_editable_column(),),
    )
    raw = table_edit_config_json(table)
    assert '"mode":"cell"' in raw
    assert '"commitEndpoint":"/api/update/"' in raw
    assert '"commitCallback"' not in raw


def test_edit_config_json_empty_when_no_edit() -> None:
    table = GridViewTable(id="t", columns=(_editable_column(),))
    assert table_edit_config_json(table) == ""


def test_edit_config_json_empty_when_no_editable_columns() -> None:
    table = GridViewTable(
        id="t",
        edit=GridViewTableEdit(mode="row", commit_callback="cb"),
        columns=(GridViewColumn(id="name", label="Ім'я"),),
    )
    assert table_edit_config_json(table) == ""


def test_edit_config_json_options_serialized() -> None:
    table = GridViewTable(
        id="t",
        edit=GridViewTableEdit(mode="row", commit_callback="cb"),
        columns=(_editable_column(),),
    )
    raw = table_edit_config_json(table)
    assert "Кардіологія" in raw
    assert "Не вибрано" in raw


# ---------------------------------------------------------------------------
# HTML render — data-cm-table-edit boot trigger
# ---------------------------------------------------------------------------


def test_html_has_table_edit_attr_when_edit_configured() -> None:
    """data-cm-table-edit on the shell triggers JS initTableEdit → .cm-table-edit-toggle."""
    spec = _spec(
        GridViewTable(
            id="doctor-1",
            edit=GridViewTableEdit(mode="row", commit_callback="cb"),
            columns=(
                _editable_column(),
                GridViewColumn(id="name", label="Ім'я"),
            ),
            rows=({"id": 1, "department_id": 1, "department": "Кардіологія"},),
        )
    )
    html = render_grid_view_spec(spec, (), host=InMemoryHost())
    assert "data-cm-table-edit=" in html


def test_html_no_table_edit_attr_when_edit_is_none() -> None:
    spec = _spec(
        GridViewTable(
            id="doctor-2",
            columns=(GridViewColumn(id="name", label="Ім'я"),),
            rows=({"id": 1, "name": "Іван"},),
        )
    )
    html = render_grid_view_spec(spec, (), host=InMemoryHost())
    assert "data-cm-table-edit=" not in html


@pytest.mark.parametrize(
    ("identity", "row_id"), [({"id": 1}, "1"), ({"id": 0}, "0"), ({"id": None}, ""), ({}, "")]
)
def test_html_select_cell_rendered_for_editable_column(
    identity: dict[str, int | None], row_id: str
) -> None:
    spec = _spec(
        GridViewTable(
            id="doctor-3",
            edit=GridViewTableEdit(mode="row", commit_callback="cb", confirm=True),
            columns=(_editable_column(),),
            rows=({**identity, "department_id": 1, "department": "Кардіологія"},),
        )
    )
    html = render_grid_view_spec(spec, (), host=InMemoryHost())
    assert f'data-cm-row-id="{row_id}"' in html
    assert 'data-cm-row-id="None"' not in html
    assert "data-cm-cell-edit" in html
    assert 'class="cm-cell-edit"' in html
    assert "data-cm-inline-edit" in html
    assert "cm-cell-edit-input" in html


def test_html_editable_badge_column_keeps_badge_tone_and_label() -> None:
    status = GridViewColumn(
        id="status",
        label="Status",
        field="status",
        editable=True,
        renderer="badge",
        editor=GridViewEditor(
            type="select",
            options=(
                GridViewSelectOption(value="open", label="Open"),
                GridViewSelectOption(value="done", label="Done"),
            ),
        ),
        extra={
            "badges": {"open": "badge-amber", "done": "badge-green"},
            "badge_labels": {"open": "Open", "done": "Done"},
        },
    )
    spec = _spec(
        GridViewTable(
            id="tasks",
            edit=GridViewTableEdit(mode="cell", commit_callback="cb"),
            columns=(status,),
            rows=({"id": 1, "status": "open"},),
        )
    )

    html = render_grid_view_spec(spec, (), host=InMemoryHost())

    view = '<span class="cm-cell-edit-view badge badge-amber" data-cm-badge-class="badge-amber">'
    assert f"{view}Open</span>" in html
    assert '<option value="done" data-cm-badge-class="badge-green">Done</option>' in html


def test_html_non_editable_column_renders_plain_cell() -> None:
    spec = _spec(
        GridViewTable(
            id="doctor-4",
            edit=GridViewTableEdit(mode="row", commit_callback="cb"),
            columns=(GridViewColumn(id="name", label="Ім'я", editable=False),),
            rows=({"id": 1, "name": "Іван"},),
        )
    )
    html = render_grid_view_spec(spec, (), host=InMemoryHost())
    assert "data-cm-cell-edit" not in html
    assert "Іван" in html


# ---------------------------------------------------------------------------
# Column editors — one contract for both backends and the wire format
# ---------------------------------------------------------------------------

_OPTIONS = (
    GridViewSelectOption(value="a", label="Alpha"),
    GridViewSelectOption(value="b", label="Beta"),
)


@pytest.mark.parametrize(
    ("column", "value", "editor", "html_parts"),
    [
        (
            GridViewColumn(id="c", label="C", editable=True),
            "x",
            "text",
            ('type="text"', 'value="x"'),
        ),
        (
            GridViewColumn(id="c", label="C", editable=True, type="number"),
            7,
            "number",
            ('type="number"', 'value="7"'),
        ),
        (
            GridViewColumn(id="c", label="C", editable=True, type="currency"),
            7.5,
            "number",
            ('type="number"',),
        ),
        (
            GridViewColumn(id="c", label="C", editable=True, type="date"),
            "2026-01-05T10:00:00",
            "date",
            ('type="date"', 'value="2026-01-05"'),
        ),
        (
            GridViewColumn(id="c", label="C", editable=True, type="boolean"),
            True,
            "checkbox",
            ('type="checkbox"', " checked"),
        ),
        (
            GridViewColumn(
                id="c",
                label="C",
                editable=True,
                editor=GridViewEditor(type="select", options=_OPTIONS),
            ),
            "b",
            "select",
            (
                '<option value="b" selected>Beta</option>',
                '<span class="cm-cell-edit-view">Beta</span>',
            ),
        ),
        (
            GridViewColumn(
                id="c",
                label="C",
                editable=True,
                type="number",
                editor=GridViewEditor(
                    type="number",
                    placeholder="Qty",
                    validators=(
                        GridViewValidator(kind="required"),
                        GridViewValidator(kind="min", value=1),
                        GridViewValidator(kind="max", value=9),
                    ),
                ),
            ),
            3,
            "number",
            ('placeholder="Qty"', 'required="required"', 'min="1"', 'max="9"'),
        ),
        (
            GridViewColumn(
                id="c",
                label="C",
                editable=True,
                editor=GridViewEditor(
                    type="text",
                    validators=(
                        GridViewValidator(kind="min_length", value=2),
                        GridViewValidator(kind="max_length", value=5),
                    ),
                ),
            ),
            "abc",
            "text",
            ('minlength="2"', 'maxlength="5"'),
        ),
    ],
)
def test_column_editor_reaches_html_ag_grid_and_wire(
    column: GridViewColumn, value: JsonValue, editor: str, html_parts: tuple[str, ...]
) -> None:
    table = GridViewTable(
        id="t",
        edit=GridViewTableEdit(mode="cell", commit_endpoint="/save/{id}/"),
        columns=(column,),
        rows=({"id": 1, "c": value},),
    )
    spec = _spec(table)
    assert validate_spec(spec).ok

    html = render_grid_view_spec(spec, (), host=InMemoryHost())
    assert f'data-cm-editor="{editor}"' in html
    for part in html_parts:
        assert part in html

    edit_config = json.loads(table_edit_config_json(table))
    assert [item["editor"] for item in edit_config["columns"]] == [editor]

    grid_config = json.loads(ag_grid_spec_config_json(table, "t"))
    assert grid_config["edit"] == edit_config
    assert grid_config["columns"][0]["editor"] == edit_config["columns"][0]

    restored = decode_spec(json.loads(json.dumps(spec_to_wire(spec))))
    assert restored.blocks[0] == table


def test_select_editor_without_options_is_rejected() -> None:
    table = GridViewTable(
        id="t",
        edit=GridViewTableEdit(commit_callback="cb"),
        columns=(
            GridViewColumn(id="c", label="C", editable=True, editor=GridViewEditor(type="select")),
        ),
    )
    result = validate_spec(_spec(table))
    assert [d.code for d in result.diagnostics] == [codes.EDITOR_SELECT_WITHOUT_OPTIONS]
