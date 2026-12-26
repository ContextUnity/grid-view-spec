"""Real-browser contract of a saved view: columns, widths, the export link, the clear button."""

import json
from pathlib import Path

from grid_view_spec.hosts.memory import InMemoryHost
from grid_view_spec.render import render_grid_view_spec
from grid_view_spec.types.actions import GridViewActions, GridViewExportAction
from grid_view_spec.types.layout import GridViewArea, GridViewLayout
from grid_view_spec.types.spec import GridViewSpec
from grid_view_spec.types.table_v2 import GridViewColumn, GridViewTable
from grid_view_spec.types.toolbar import GridViewSearch, GridViewToolbar
from tests.browser_testing import chromium_session, require_chromium

_BUNDLE = (
    Path(__file__).resolve().parents[1] / "src/grid_view_spec/static/grid_view_spec/gridviewspec.js"
)
_SCRIPT = """
const settings = () => document.querySelector("[data-grid-id=t]")._colSettings;
const button = document.querySelector("#clear");
window.presets = () => Object.keys(settings().savedColPresets).join();
window.view = (name) => {
  settings().applyPreset(name);
  const link = document.querySelector("a[data-cm-export-sync]");
  return {
    columns: new URL(link.href).searchParams.get("export_cols"),
    widths: settings().adapter.getColumnState().map((column) => column.width),
  };
};
window.reset = () => {
  settings().adapter.resetColumnState();
  return settings().adapter.getColumnState().map((column) => column.width);
};
window.search = async (text) => {
  const input = document.querySelector("[data-cm-toolbar-search]");
  input.value = text;
  input.dispatchEvent(new Event("input", { bubbles: true }));
  await new Promise((done) => setTimeout(done, 700));
  return button.classList.contains("is-hidden") ? "hidden" : "shown";
};
"""


def test_a_saved_view_sets_columns_widths_and_the_export(tmp_path: Path) -> None:
    table = GridViewTable(
        id="t",
        columns=(
            GridViewColumn(id="name", label="Name"),
            GridViewColumn(id="cost", label="Cost", hidden=True),
        ),
        rows=({"name": "Ann", "cost": 7}, {"name": "Bob", "cost": 8}),
        settings=("modal",),
    )
    spec = GridViewSpec(
        id="p",
        blocks=(
            GridViewToolbar(id="bar", target="t", search=GridViewSearch()),
            GridViewActions(
                id="files", items=(GridViewExportAction(id="x", endpoint="/export", target="t"),)
            ),
            table,
        ),
        layout=GridViewLayout(root=GridViewArea(id="root", blocks=("bar", "files", "t"))),
    )
    host = InMemoryHost()
    host.save_grid_prefs(
        "test-subject",
        "t",
        col_presets={
            "wide": [{"colId": "cost", "width": "120"}, {"colId": "name", "width": "30%"}],
            "broken": [{"width": 5}],
            "__proto__": [{"colId": "name"}],
        },
    )
    body = render_grid_view_spec(spec, [], host=host, backend="html")
    page = tmp_path / "page.html"
    page.write_text(
        '<!doctype html><html lang="en"><head><meta charset="utf-8"></head><body>'
        f'{body}<button id="clear" data-cm-grid-action="clearAllFilters" data-cm-grid-id="t">'
        f'</button><script src="{_BUNDLE.as_uri()}"></script><script>{_SCRIPT}</script>'
        "</body></html>",
        encoding="utf-8",
    )
    with chromium_session(require_chromium(), page, tmp_path) as browser:
        assert browser.evaluate("presets()") == "wide"
        assert browser.evaluate(f"view({json.dumps('wide')})") == {
            "columns": "cost,name",
            "widths": ["120px", "30%"],
        }
        assert browser.evaluate("reset()") == [None, None]
        assert browser.evaluate("search('')") == "hidden"
        assert browser.evaluate("search('bo')") == "shown"
        assert browser.evaluate("search('')") == "hidden"
