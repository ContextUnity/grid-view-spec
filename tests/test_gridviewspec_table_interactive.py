"""GridViewTable interactive contract — row actions, button renderer, inline edit."""

from __future__ import annotations

import json
import re
from html import unescape

import pytest

from grid_view_spec.hosts.memory import InMemoryHost
from grid_view_spec.render import render_grid_view_spec
from grid_view_spec.render.row_template import interpolate_row_fields
from grid_view_spec.render.table_edit import table_edit_config_json
from grid_view_spec.types.actions import (
    GridViewButtonAction,
    GridViewConfirmConfig,
    GridViewLinkAction,
    GridViewSelectOption,
)
from grid_view_spec.types.json import JsonValue
from grid_view_spec.types.layout import GridViewArea, GridViewLayout
from grid_view_spec.types.spec import GridViewSpec
from grid_view_spec.types.table_v2 import (
    GridViewColumn,
    GridViewEditor,
    GridViewTable,
    GridViewTableEdit,
)
from grid_view_spec.validate import validate_spec


def _row_action_spec(
    action: GridViewLinkAction | GridViewButtonAction, row: dict[str, JsonValue]
) -> GridViewSpec:
    table = GridViewTable(
        id="t",
        columns=(GridViewColumn(id="a", label="A", field="a"),),
        rows=(row,),
        row_action=action,
    )
    layout = GridViewLayout(root=GridViewArea(id="r", blocks=("t",)))
    return GridViewSpec(id="p", blocks=(table,), layout=layout)


def test_interpolate_row_fields_replaces_placeholders() -> None:
    row = {"id": 42, "name": "Ada"}
    assert interpolate_row_fields("/doctors/{id}/", row) == "/doctors/42/"
    assert interpolate_row_fields("/x/{missing}/", row) == "/x/{missing}/"


_HARD = "a/b?c#d&e=f% {b}"
_HARD_PART = "a%2Fb%3Fc%23d%26e%3Df%25%20%7Bb%7D"


@pytest.mark.parametrize(
    ("href", "a", "b", "url"),
    [
        ("/doctors/{a}/", 7, "", "/doctors/7/"),
        ("/items/{a}", _HARD, "expanded", f"/items/{_HARD_PART}"),
        ("/items/?q={a}&tab={b}", _HARD, "x&y", f"/items/?q={_HARD_PART}&tab=x%26y"),
        ("/items/{a}/", None, "", "/items//"),
        ("/items/{gone}/", "x", "", "/items/{gone}/"),
        ("https://partner.example/{a}", "/x", "", "https://partner.example/%2Fx"),
        ("//partner.example/{a}", "x", "", "//partner.example/x"),
        ("mailto:{a}", "ada@example.org", "", "mailto:ada%40example.org"),
        ("../{a}", "x", "", "../x"),
        # A lone field holds a complete path of the same site.
        ("{a}", "/orders/7/?tab=a&b=1#top", "", "/orders/7/?tab=a&b=1#top"),
        ("{a}", "https://evil.example/", "", ""),
        ("{a}", "//evil.example/", "", ""),
        ("{a}", "/\\evil.example/", "", ""),
        ("{a}", "javascript:alert(1)", "", ""),
        ("{a}", "/orders\n/7", "", ""),
        ("{a}", None, "", ""),
        # The finished address leaves the site, takes its host from the row, or climbs the path.
        ("/{a}", "/evil.example", "", "/%2Fevil.example"),
        ("/{a}", "", "", "/"),
        ("/{a}/{b}", "", "evil.example", ""),
        ("{a}/{b}", "", "evil.example", ""),
        ("https://{a}/", "evil.example", "", ""),
        ("https://{a}.example/", "x", "", ""),
        ("https://partner.example{a}", ".evil.example", "", ""),
        ("https://partner.example{a}", "x", "", ""),
        ("{a}://partner.example/", "ftp", "", ""),
        ("/items/{a}/edit", "..", "", ""),
        ("/items/{a}", ".", "", ""),
        ("{a} ", "..", "", ""),
        (" {a}", "..", "", ""),
        (" /items/{a} ", "x", "", " /items/x "),
        ("/items/{a}{b}/edit", ".", ".", ""),
        ("/items/%2e{a}/edit", ".", "", ""),
        ("/items/?path={a}", "..", "", "/items/?path=.."),
    ],
)
def test_row_link_stays_on_its_site_and_keeps_its_parts(
    href: str, a: JsonValue, b: str, url: str
) -> None:
    spec = _row_action_spec(GridViewLinkAction(id="open", label="", href=href), {"a": a, "b": b})
    html = render_grid_view_spec(spec, (), host=InMemoryHost())
    found = re.search(r'data-cm-row-url="([^"]*)"', html)
    assert (unescape(found[1]) if found else "") == url
    assert 'data-cm-row-url=""' not in html


def test_row_action_params_are_plain_text_filled_once() -> None:
    action = GridViewButtonAction(id="b", action="open", params={"q": "{a}/{b}", "n": 1})
    spec = _row_action_spec(action, {"a": "{b}&", "b": "x"})
    html = render_grid_view_spec(spec, (), host=InMemoryHost())
    found = re.search(r'data-cm-row-params="([^"]*)"', html)
    assert found is not None and json.loads(unescape(found[1])) == {"q": "{b}&/x", "n": 1}


def test_extra_cannot_name_an_unchecked_commit_address() -> None:
    config = '{"commitEndpoint": "https://evil.example/"}'
    table = GridViewTable(
        id="t",
        columns=(GridViewColumn(id="a", label="A", field="a"),),
        extra={"edit_config_json": config},
    )
    spec = GridViewSpec(
        id="p", blocks=(table,), layout=GridViewLayout(root=GridViewArea(id="r", blocks=("t",)))
    )
    assert "evil.example" not in render_grid_view_spec(spec, (), host=InMemoryHost())


def test_table_edit_config_json_serializes_editable_columns() -> None:
    table = GridViewTable(
        id="t1",
        edit=GridViewTableEdit(mode="row", commit_callback="cb", confirm=True),
        columns=(
            GridViewColumn(
                id="department",
                label="Dept",
                field="department_id",
                editable=True,
                editor=GridViewEditor(
                    type="select",
                    display_field="department",
                    options=(GridViewSelectOption(value="", label="None"),),
                ),
            ),
        ),
    )
    raw = table_edit_config_json(table)
    assert '"commitCallback":"cb"' in raw
    assert '"editor":"select"' in raw


def _table_spec(*blocks: GridViewTable) -> GridViewSpec:
    block_ids = tuple(block.id for block in blocks)
    return GridViewSpec(
        id="page",
        blocks=blocks,
        layout=GridViewLayout(
            root=GridViewArea(id="root", type="stack", blocks=block_ids),
        ),
    )


def test_table_renders_row_action_button_and_detail_column() -> None:
    spec = _table_spec(
        GridViewTable(
            id="doctor-1",
            columns=(
                GridViewColumn(id="status", label="S", field="status", renderer="badge"),
                GridViewColumn(
                    id="actions",
                    label="A",
                    field="id",
                    renderer="button",
                    extra={"action": "open_record_modal", "label": "Деталі"},
                ),
            ),
            rows=({"id": 99, "status": "Вкл"},),
            row_action=GridViewButtonAction(
                id="row",
                label="",
                action="open_record_modal",
                params={"status": "{status}", "tab": "history"},
            ),
        ),
    )
    html = render_grid_view_spec(spec, (), host=InMemoryHost())
    assert 'data-cm-row-action="open_record_modal"' in html
    assert (
        'data-cm-row-params="{&#34;status&#34;:&#34;Вкл&#34;,&#34;tab&#34;:&#34;history&#34;}"'
        in html
    )
    assert 'data-cm-row-id="99"' in html
    assert 'data-cm-cell-action="open_record_modal"' in html
    assert "Деталі" in html
    assert "__row_onclick__" not in html
    assert "__html" not in html


@pytest.mark.parametrize(
    ("target", "href", "rendered"),
    [
        ("", "/doctors/{id}/", "/doctors/5/"),
        ("_blank", "/doctors/{id}/", "/doctors/5/"),
        # Row values are checked after interpolation.
        ("", "{url}", None),
    ],
)
def test_table_renders_row_action_link_href(target: str, href: str, rendered: str | None) -> None:
    spec = _table_spec(
        GridViewTable(
            id="doctors",
            columns=(
                GridViewColumn(id="name", label="N", field="name", type="link"),
                GridViewColumn(id="visits", label="V", field="visits", renderer="period_pills"),
            ),
            rows=(
                {
                    "id": 5,
                    "name": "Doc",
                    "url": " JavaScript:alert(1)",
                    "name__url": "java\nscript:alert(2)",
                    "visits": [{"label": "May", "url": "data:text/html,alert(3)"}],
                },
            ),
            row_action=GridViewLinkAction(id="row", label="", href=href, target=target),
        ),
    )
    html = render_grid_view_spec(spec, (), host=InMemoryHost())
    assert validate_spec(spec).ok
    assert ('data-cm-row-url="/doctors/5/"' in html) is (rendered is not None)
    assert ("data-cm-row-url=" in html) is (rendered is not None)
    assert (f'data-cm-row-target="{target}"' in html) is bool(target)
    # The refused cell and pill URLs leave their text without a link.
    assert "Doc" in html
    assert "May" in html
    assert re.search(r'href="[^"]*(script|data):', html, re.IGNORECASE) is None


def test_table_renders_one_typed_confirmation_for_row_and_cell_actions() -> None:
    """Row and cell actions expose the same snake_case confirmation payload."""
    confirm = GridViewConfirmConfig(
        title="Delete record",
        message="This cannot be undone.",
        confirm_text="Delete",
        cancel_text="Keep",
        close_on_backdrop=False,
    )
    spec = _table_spec(
        GridViewTable(
            id="records",
            columns=(
                GridViewColumn(
                    id="action",
                    label="Action",
                    field="id",
                    renderer="button",
                    extra={"action": "delete", "confirm": {"message": "This cannot be undone."}},
                ),
            ),
            rows=({"id": 5},),
            row_action=GridViewLinkAction(
                id="row",
                href="/records/{id}/",
                confirm=confirm,
            ),
        ),
    )

    html = render_grid_view_spec(spec, (), host=InMemoryHost())
    assert 'data-cm-confirm="{&#34;title&#34;:&#34;Delete record&#34;' in html
    assert 'data-cm-confirm="{&#34;message&#34;:&#34;This cannot be undone.&#34;}"' in html


def test_table_renders_editable_select_cell() -> None:
    spec = _table_spec(
        GridViewTable(
            id="doctor-1",
            edit=GridViewTableEdit(mode="row", commit_callback="cb", confirm=True),
            columns=(
                GridViewColumn(
                    id="department",
                    label="Dept",
                    field="department_id",
                    editable=True,
                    editor=GridViewEditor(
                        type="select",
                        display_field="department",
                        empty_label="—",
                        options=(
                            GridViewSelectOption(value="", label="Clear"),
                            GridViewSelectOption(value="1", label="A"),
                        ),
                    ),
                ),
            ),
            rows=({"id": 1, "department_id": 1, "department": "A"},),
        ),
    )
    html = render_grid_view_spec(spec, (), host=InMemoryHost())
    assert "data-cm-table-edit=" in html
    assert "data-cm-cell-edit" in html
    assert 'class="cm-cell-edit"' in html
    assert "data-cm-inline-edit" in html
