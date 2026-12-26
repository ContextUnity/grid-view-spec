"""AG-Grid spec boot config emission."""

from __future__ import annotations

import json
from dataclasses import replace
from html.parser import HTMLParser

from grid_view_spec.hosts.memory import InMemoryHost
from grid_view_spec.render.ag_grid import ag_grid_spec_config, ag_grid_spec_config_json
from grid_view_spec.render.spec_renderer import render_grid_view_spec
from grid_view_spec.types.filters_v2 import GridViewFilter, GridViewFilterOption
from grid_view_spec.types.formatters import DateTimeFormatter
from grid_view_spec.types.json import RowDict
from grid_view_spec.types.layout import GridViewArea, GridViewLayout
from grid_view_spec.types.spec import GridViewSpec
from grid_view_spec.types.table_v2 import (
    GridViewColumn,
    GridViewColumnSource,
    GridViewDataSource,
    GridViewTable,
)


def test_ag_grid_spec_config_emits_column_source() -> None:
    table = GridViewTable(
        id="stock",
        backend="ag_grid",
        columns=(GridViewColumn(id="sku", label="SKU", field="sku"),),
        datasource=GridViewDataSource(endpoint="/api/"),
        column_source=GridViewColumnSource(
            endpoint="/api/columns/",
            depends_on=("region",),
            anchor="sku",
        ),
    )
    config = ag_grid_spec_config(table, "stock")
    assert config["columns"] == [
        {
            "id": "sku",
            "field": "sku",
            "label": "SKU",
            "hidden": False,
            "type": "text",
            "renderer": "",
            "editable": False,
            "width": "",
            "minWidth": "",
            "sortable": True,
            "pinned": "",
            "menuGroup": "",
            "agFilter": "",
            "columnFilter": "default",
            "checkboxSelection": False,
            "extra": {},
        }
    ]
    assert config["columnSource"] == {
        "endpoint": "/api/columns/",
        "method": "get",
        "dependsOn": ["region"],
        "params": {},
        "anchor": "sku",
    }


def test_ag_grid_spec_config_carries_only_the_fields_that_a_column_reads() -> None:
    columns = (
        GridViewColumn(id="user.name", label="User"),
        GridViewColumn(id="brand__name", label="Brand", extra={"label_from_field": "title"}),
    )
    table = GridViewTable(id="t", backend="ag_grid", columns=columns)
    row: RowDict = {
        "id": 1,
        "user": {"name": "Ann", "password_hash": "x"},
        "brand__name": "B",
        "brand__name__sort_val": 2,
        "brand__name_currency": "UAH",
        "title": "T",
        "brand__cost": 7,
    }
    shown = {**row, "user": {"name": "Ann"}}
    del shown["brand__cost"]
    assert ag_grid_spec_config(table, "t", rows=[row])["rows"] == [shown]
    # Python does not know the columns of these tables, or the server answers with the rows.
    for other in (
        replace(table, extra={"columns_var": "app.columns"}),
        replace(table, column_source=GridViewColumnSource(endpoint="/columns")),
        replace(table, datasource=GridViewDataSource(endpoint="/rows")),
    ):
        assert "rows" not in ag_grid_spec_config(other, "t", rows=[row])


def test_ag_grid_spec_config_carries_set_filter_option_labels() -> None:
    table = GridViewTable(
        id="orders",
        backend="ag_grid",
        columns=(
            GridViewColumn(
                id="status",
                label="Status",
                field="status",
                filter=GridViewFilter(
                    id="status",
                    label="Status",
                    param="status",
                    type="set",
                    options=(
                        GridViewFilterOption(value="open", label="Open"),
                        GridViewFilterOption(value="done", label="Done"),
                    ),
                ),
            ),
            GridViewColumn(id="sku", label="SKU", field="sku"),
        ),
        datasource=GridViewDataSource(endpoint="/api/"),
    )

    config = json.loads(ag_grid_spec_config_json(table, "orders"))

    assert [col.get("filterLabels") for col in config["columns"]] == [
        {"open": "Open", "done": "Done"},
        None,
    ]


def test_ag_grid_spec_config_emits_entire_row_drag() -> None:
    table = GridViewTable(
        id="brand_products",
        backend="ag_grid",
        columns=(GridViewColumn(id="title", label="Product", field="title"),),
        extra={
            "row_selection": "multiple",
            "row_drag_entire_row": True,
            "row_drag_multi_row": True,
            "row_click_selection": "toggle",
        },
    )

    config = ag_grid_spec_config(table, "brand_products")

    assert config["rowSelection"] == "multiple"
    assert config["rowDragEntireRow"] is True
    assert config["rowDragMultiRow"] is True
    assert config["rowClickSelection"] == "toggle"


def test_ag_grid_spec_config_emits_date_time_formatter_as_camel_case_boot_json() -> None:
    empty_value = '</script><script id="breakout">x</script><img src=x onerror="noop">'
    table = GridViewTable(
        id="events",
        backend="ag_grid",
        columns=(
            GridViewColumn(
                id="created",
                label="Created",
                field="created_at",
                type="date",
                date_time_formatter=DateTimeFormatter(
                    format="date",
                    locale="en-US",
                    timezone="Europe/Kyiv",
                    empty_value=empty_value,
                    strict=True,
                ),
            ),
        ),
    )

    config = ag_grid_spec_config(table, "events")

    assert config["columns"] == [
        {
            "id": "created",
            "field": "created_at",
            "label": "Created",
            "hidden": False,
            "type": "date",
            "renderer": "",
            "editable": False,
            "width": "",
            "minWidth": "",
            "sortable": True,
            "pinned": "",
            "menuGroup": "",
            "agFilter": "",
            "columnFilter": "default",
            "checkboxSelection": False,
            "extra": {},
            "dateTimeFormatter": {
                "format": "date",
                "locale": "en-US",
                "timezone": "Europe/Kyiv",
                "emptyValue": empty_value,
                "strict": True,
            },
        }
    ]
    boot_json = ag_grid_spec_config_json(table, "events")
    assert '"dateTimeFormatter"' in boot_json
    assert '"date_time_formatter"' not in boot_json
    assert "<" not in boot_json
    assert json.loads(boot_json)["columns"][0]["dateTimeFormatter"]["emptyValue"] == empty_value

    class ScriptReader(HTMLParser):
        def __init__(self) -> None:
            super().__init__()
            self.scripts: list[tuple[dict[str, str | None], str]] = []
            self._script_attrs: dict[str, str | None] | None = None
            self._script_text = ""

        def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
            if tag == "script":
                self._script_attrs = dict(attrs)
                self._script_text = ""

        def handle_data(self, data: str) -> None:
            if self._script_attrs is not None:
                self._script_text += data

        def handle_endtag(self, tag: str) -> None:
            if tag == "script" and self._script_attrs is not None:
                self.scripts.append((self._script_attrs, self._script_text))
                self._script_attrs = None

    rendered = render_grid_view_spec(
        GridViewSpec(
            id="events",
            blocks=(table,),
            layout=GridViewLayout(root=GridViewArea(id="root", blocks=("events",))),
        ),
        (),
        host=InMemoryHost(),
        backend="html",
    )
    assert isinstance(rendered, str)
    parser = ScriptReader()
    parser.feed(rendered)
    assert len(parser.scripts) == 1
    script_attrs, script_text = parser.scripts[0]
    assert script_attrs.get("type") == "application/json"
    assert script_attrs.get("class") == "cm-ag-grid-spec-config"
    assert json.loads(script_text)["columns"][0]["dateTimeFormatter"]["emptyValue"] == empty_value
