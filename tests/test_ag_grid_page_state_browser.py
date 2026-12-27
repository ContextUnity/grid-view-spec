"""Real-browser contract of AG Grid tables: rows from the spec, and the state in the address."""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import replace
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlsplit

from grid_view_spec.hosts.memory import InMemoryHost
from grid_view_spec.render import render_grid_view_spec
from grid_view_spec.search import parse_query, select_rows
from grid_view_spec.types.actions import GridViewActions, GridViewExportAction
from grid_view_spec.types.blocks import GridViewBlock
from grid_view_spec.types.filters_v2 import GridViewFilter, GridViewFilterOption, GridViewFilters
from grid_view_spec.types.json import JsonObject, JsonValue
from grid_view_spec.types.layout import GridViewArea, GridViewLayout
from grid_view_spec.types.spec import GridViewSpec
from grid_view_spec.types.table_v2 import GridViewColumn, GridViewDataSource, GridViewTable
from grid_view_spec.types.toolbar import GridViewSearch, GridViewToolbar
from tests.browser_testing import ChromiumSession, chromium_session, require_chromium

_STATIC = Path(__file__).resolve().parents[1] / "src/grid_view_spec/static/grid_view_spec"
_SCRIPT = """
const pause = ms => new Promise(done => setTimeout(done, ms));
const grid = id => GridView.byId.get(id);
window.names = id => {
  const found = [];
  grid(id)?.gridApi?.forEachNodeAfterFilterAndSort(node => found.push(node.data.name));
  return found.join();
};
window.search = async (id, text) => {
  const input = document.querySelector(`[data-cm-table-grid-id="${id}"] [data-cm-toolbar-search]`);
  input.value = text;
  input.dispatchEvent(new Event("input", { bubbles: true }));
  await pause(900);
};
window.pick = async (id, values) => {
  grid(id).gridApi.setFilterModel({ name: { values } });
  await pause(300);
};
window.clearAll = async id => {
  document.querySelector(`[data-cm-grid-action="clearAllFilters"][data-cm-grid-id="${id}"]`).click();
  await pause(300);
};
window.ready = async () => {
  const booted = () => document.querySelector(".cm-ag-grid-root--ready");
  for (let i = 0; i < 100 && !booted(); i++) await pause(50);
  await pause(300);
};
window.address = () => Object.fromEntries(new URLSearchParams(location.search));
"""


def _table(block_id: str, *names: str, backend: str = "ag_grid") -> GridViewTable:
    rows: list[JsonObject] = [{"name": name, "cost": 7} for name in names]
    values = GridViewFilter(id="name", label="Name", param="name", type="set")
    column = GridViewColumn(id="name", label="Name", filter=values)
    return GridViewTable(
        id=block_id,
        backend="ag_grid" if backend == "ag_grid" else "simple",
        columns=(column,),
        rows=tuple(rows),
    )


def _page(
    tmp_path: Path,
    *tables: GridViewTable,
    state: Mapping[str, str] | None = None,
    facets: str = "",
    presets: JsonObject | None = None,
) -> Path:
    toolbars = tuple(
        GridViewToolbar(
            id=f"bar_{table.id}",
            filters="days" if facets == table.id else None,
            actions=f"export_{table.id}",
            search=GridViewSearch(
                bind=table.id, backend="ag_grid" if table.backend == "ag_grid" else "client"
            ),
        )
        for table in tables
    )
    blocks: tuple[GridViewBlock, ...] = tuple(
        block for pair in zip(toolbars, tables, strict=True) for block in pair
    )
    root = GridViewArea(id="root", blocks=tuple(str(block.id) for block in blocks))
    blocks += tuple(
        GridViewActions(
            id=f"export_{table.id}", items=(GridViewExportAction(id="x", endpoint="/export"),)
        )
        for table in tables
    )
    days = GridViewFilter(
        id="day",
        label="Day",
        param="day",
        type="select",
        options=(GridViewFilterOption(value="1", label="1"),),
    )
    if facets:
        blocks += (
            GridViewFilters(
                id="days",
                target=facets,
                facets=True,
                facets_refresh_mode="in_place",
                schema=(days,),
            ),
        )
    spec = GridViewSpec(id="p", blocks=blocks, layout=GridViewLayout(root=root))
    host = InMemoryHost(filter_state=dict(state or {}))
    host.save_grid_prefs("test-subject", "a", col_presets=presets)
    body = render_grid_view_spec(spec, [], host=host, backend="html")
    scripts = ("vendor/ag-grid-community.min.js", "gridviewspec.js", "gridviewspec-ag-grid.js")
    tags = "".join(f'<script src="{(_STATIC / name).as_uri()}"></script>' for name in scripts)
    action = '<button data-cm-grid-action="clearAllFilters" data-cm-grid-id="{}"></button>'
    buttons = "".join(action.format(table.id) for table in tables)
    page = tmp_path / "page.html"
    page.write_text(
        '<!doctype html><html lang="en"><head><meta charset="utf-8"></head>'
        f"<body>{body}{buttons}{tags}<script>{_SCRIPT}</script></body></html>",
        encoding="utf-8",
    )
    return page


def _read(browser: ChromiumSession, *ids: str) -> list[JsonValue]:
    browser.evaluate("ready()")
    return [browser.evaluate(f"names({json.dumps(table)})") for table in ids]


def test_ag_grid_shows_searches_and_filters_the_rows_of_the_spec(tmp_path: Path) -> None:
    page = _page(tmp_path, _table("a", "Ann", "Bob", "Bob", "</script>"))
    assert '"cost"' not in page.read_text(encoding="utf-8")  # no column shows this field
    with chromium_session(require_chromium(), page, tmp_path) as browser:
        assert _read(browser, "a") == ["Ann,Bob,Bob,</script>"]
        browser.evaluate("search('a', 'bo')")
        assert _read(browser, "a") == ["Bob,Bob"]
        assert browser.evaluate("address()") == {"q": "bo"}  # one table keeps the plain name
        browser.evaluate("search('a', '')")
        browser.evaluate("pick('a', ['Ann'])")
        assert _read(browser, "a") == ["Ann"]


def test_a_header_filter_of_an_ag_grid_selects_the_rows_that_python_selects(tmp_path: Path) -> None:
    cells: tuple[JsonValue, ...] = (
        *(None, "", 0, 5, 45.5, -5, 1234, "1 234,56", "900 грн", "50% off", "5 / 25", "foo"),
        *("foo-bar", "alpha beta", "Їжа", "2024-05-03", "A-10"),
    )
    rows: tuple[JsonObject, ...] = tuple(
        {"name": str(index), "num": cell, "any": cell, "text": cell}
        for index, cell in enumerate(cells)
    )
    as_text = GridViewFilter(id="text", label="", param="text", type="text")
    table = GridViewTable(
        id="a",
        backend="ag_grid",
        columns=(
            GridViewColumn(id="name", label="Name"),
            GridViewColumn(id="num", label="Num", type="number"),
            GridViewColumn(id="any", label="Any"),
            GridViewColumn(id="text", label="Text", type="number", filter=as_text),
        ),
        rows=rows,
    )
    expressions = (
        *("5", "-5", "1234", "1 234", "> 1 000", ">10", ">10+<100", "!>10", "!5", "=0", "10..50"),
        *("^foo", "bar$", "a%", "%", "50% off", "foo", "!foo", "foo -bar", "foo+", "alpha beta"),
        *('"5"', "їжа", "2024", ">", "10..", '"abc'),
    )
    asked: list[JsonObject] = [
        *({"filterType": "cm-expr", "expr": text} for text in expressions),
        *({"filterType": "cm-expr", "mode": mode} for mode in ("empty", "non_empty")),
    ]
    models: list[JsonObject] = [
        {column: entry} for column in ("num", "any", "text") for entry in asked
    ]
    script = f"""(async () => {{
      const found = [];
      for (const model of {json.dumps(models)}) {{
        grid("a").gridApi.setFilterModel(model);
        await pause(0);
        found.push(names("a"));
      }}
      return found;
    }})()"""
    with chromium_session(require_chromium(), _page(tmp_path, table), tmp_path) as browser:
        browser.evaluate("ready()")
        answers = browser.evaluate(script)
    expected: list[JsonValue] = [
        ",".join(
            str(row["name"])
            for row in select_rows(rows, parse_query(table, {"filters": json.dumps(model)}))
        )
        for model in models
    ]
    assert isinstance(answers, list)
    pairs = zip(models, answers, expected, strict=True)
    assert not [entry for entry in pairs if entry[1] != entry[2]]


def test_a_saved_view_of_an_ag_grid_keeps_its_sort(tmp_path: Path) -> None:
    view: JsonObject = {"up": [{"colId": "name", "hide": False, "pinned": None, "sort": "asc"}]}
    page = _page(tmp_path, _table("a", "Bob", "Ann"), presets=view)
    with chromium_session(require_chromium(), page, tmp_path) as browser:
        assert _read(browser, "a") == ["Bob,Ann"]
        browser.evaluate("grid('a').renderSavedPresets()")
        browser.evaluate("grid('a')._colSettings.applyPreset('up')")
        assert _read(browser, "a") == ["Ann,Bob"]


def test_two_ag_grids_keep_their_own_search_and_filters(tmp_path: Path) -> None:
    page = _page(tmp_path, _table("a", "Ann", "Bob"), _table("b", "Ann", "Bob"))
    chromium = require_chromium()
    with chromium_session(chromium, page, tmp_path / "one") as browser:
        browser.evaluate("ready()")
        browser.evaluate("search('a', 'bo')")
        browser.evaluate("pick('b', ['Ann'])")
        assert _read(browser, "a", "b") == ["Bob", "Ann"]
        address = browser.evaluate("location.href")
    # Another profile: only the address tells the state.
    with chromium_session(chromium, str(address), tmp_path / "two") as browser:
        assert _read(browser, "a", "b") == ["Bob", "Ann"]
        browser.evaluate("clearAll('a')")
        assert _read(browser, "a", "b") == ["Ann,Bob", "Ann"]
        assert browser.evaluate("Object.keys(address())") == ["b.filters"]


_FETCH = """
window.calls = [];
window.fetch = async url => {
  calls.push(String(url));
  return new Response(JSON.stringify({ data: [], lastRow: 0, values: [] }));
};
"""


def _requests(browser: ChromiumSession) -> dict[str, dict[str, list[str]]]:
    """The query of the last request to each address."""
    calls = browser.evaluate("calls")
    assert isinstance(calls, list)
    addresses = [urlsplit(str(url)) for url in calls]
    return {url.path: parse_qs(url.query) for url in addresses}


def _export(browser: ChromiumSession, table: str) -> dict[str, list[str]]:
    """The query of the export link of one table."""
    link = f'[data-cm-export-sync][data-cm-grid-id="{table}"]'
    href = browser.evaluate(f"document.querySelector({json.dumps(link)}).href")
    return parse_qs(urlsplit(str(href)).query)


def _with_datasource(name: str) -> GridViewTable:
    source = GridViewDataSource(endpoint=f"/{name}/rows")
    extra: JsonObject = {"dictionary_url": f"/{name}/values"}
    return replace(_table(name), rows=(), datasource=source, extra=extra)


def test_the_search_of_a_simple_table_stays_out_of_an_ag_grid(tmp_path: Path) -> None:
    simple = _table("b", "Ann", "Bob", backend="simple")
    page = _page(tmp_path, _with_datasource("a"), simple, state={"q": "bo"})
    address = f"{page.as_uri()}?q=bo"
    with chromium_session(require_chromium(), address, tmp_path, init_script=_FETCH) as browser:
        browser.evaluate("ready()")
        assert "q" not in _requests(browser)["/a/rows"]
        assert [_export(browser, name).get("q") for name in ("a", "b")] == [None, ["bo"]]


def test_a_faceted_search_of_an_ag_grid_stays_out_of_a_simple_table(tmp_path: Path) -> None:
    simple = _table("b", "Ann", "Bob", backend="simple")
    page = _page(tmp_path, _table("a", "Ann", "Bob"), simple, facets="a")
    chromium = require_chromium()
    # The facet request stays open, so the page does not load itself again after an odd answer.
    fetch = _FETCH.replace(
        "return new Response", "await new Promise(() => {}); return new Response"
    )
    with chromium_session(chromium, page, tmp_path / "one", init_script=fetch) as browser:
        browser.evaluate("ready()")
        browser.evaluate("search('a', 'bo')")
        assert _requests(browser)[page.as_uri().removeprefix("file://")]["q"] == ["bo"]
        address = browser.evaluate("location.href")
        assert browser.evaluate("address()") == {"a.q": "bo", "page": "1"}
    with chromium_session(chromium, str(address), tmp_path / "two") as browser:
        assert _read(browser, "a") == ["Bob"]
        rows = "[...document.querySelectorAll('#cm-table-b tbody tr')]"
        assert browser.evaluate(f"{rows}.filter(row => row.offsetParent).length") == 2


def test_requests_of_one_ag_grid_carry_only_its_state_under_the_plain_names(tmp_path: Path) -> None:
    filters = json.dumps({"name": {"values": ["Bob"]}})
    state = {"a.q": "bo", "a.filters": filters, "b.q": "an", "day": "1"}
    page = _page(tmp_path, _with_datasource("a"), _with_datasource("b"), state=state)
    address = f"{page.as_uri()}?{urlencode(state)}"
    with chromium_session(require_chromium(), address, tmp_path, init_script=_FETCH) as browser:
        browser.evaluate("ready()")
        column = 'grid("a").gridApi.getColumnFilterInstance("name")'
        browser.evaluate(f"{column}.then(filter => filter._loadValues()).then(() => null)")
        sent = _requests(browser)
        export = _export(browser, "a")
    assert sent["/a/rows"]["q"] == ["bo"]
    assert '"values":["Bob"]' in sent["/a/rows"]["filters"][0]
    assert sent["/b/rows"]["q"] == ["an"]
    assert "filters" not in sent["/b/rows"]
    assert '"values":["Bob"]' in export.pop("filters")[0]
    assert export == {"builder": ["p"], "q": ["bo"], "day": ["1"], "export_cols": ["name"]}
    values = sent["/a/values"]
    assert '"values":["Bob"]' in values.pop("filters")[0].replace(" ", "")
    assert values == {"field": ["name"], "grid": ["a"], "q": ["bo"], "day": ["1"]}


def test_the_search_box_of_an_ag_grid_selects_the_rows_that_python_selects(tmp_path: Path) -> None:
    cells: tuple[JsonValue, ...] = (
        *(None, "", 0, 5, 45.5, -5, 1234, "1 234,56", "900 грн", "50% off", "5 / 25", "foo"),
        *("foo-bar", "alpha beta", "Їжа", "2024-05-03", "A-10", ["lab", "xray"]),
    )
    rows: tuple[JsonObject, ...] = tuple(
        {"name": f"r{index}", "num": cell, "any": cell, "secret": "zzz"}
        for index, cell in enumerate(cells)
    )
    table = GridViewTable(
        id="a",
        backend="ag_grid",
        columns=(
            GridViewColumn(id="name", label="Name"),
            GridViewColumn(id="num", label="Num", type="number"),
            GridViewColumn(id="any", label="Any"),
            GridViewColumn(id="secret", label="Secret", searchable=False),
        ),
        rows=rows,
    )
    queries = (
        *(">10", ">10+<100", "!>10", "=0", "10..50", "5", "1 234", "^foo", "bar$", "a%"),
        *("!foo", "foo -bar", "foo+", "alpha beta", "lab+xray", "num:>10", "any:^a", "name:r1"),
        *('"5"', "їжа", "2024", "a-10", "a10", "zzz", ">", ""),
    )
    script = f"""(async () => {{
      const found = [];
      for (const query of {json.dumps(queries)}) {{
        grid("a").setQuickFilter(query);
        await pause(0);
        found.push(names("a"));
      }}
      grid("a").setQuickFilter(">10");
      grid("a").gridApi.setColumnsVisible(["num", "any"], false);
      await pause(50);
      found.push(names("a"));
      return found;
    }})()"""
    with chromium_session(require_chromium(), _page(tmp_path, table), tmp_path) as browser:
        browser.evaluate("ready()")
        answers = browser.evaluate(script)
    expected: list[JsonValue] = [
        ",".join(str(row["name"]) for row in select_rows(rows, parse_query(table, {"q": query})))
        for query in queries
    ]
    assert isinstance(answers, list)
    different = [
        (query, want, got)
        for query, want, got in zip(queries, expected, answers[:-1], strict=True)
        if want != got
    ]
    assert not different
    # As an export of the visible columns: only the names hold a number then.
    shown = (table.columns[0], table.columns[3])
    plan = parse_query(table, {"q": ">10"}, search_columns=shown)
    assert answers[-1] == ",".join(str(row["name"]) for row in select_rows(rows, plan))


def test_an_ag_grid_opened_with_a_comparison_in_the_address_shows_its_rows(tmp_path: Path) -> None:
    page = _page(tmp_path, _table("a", "Ann 3", "Bob 7"))
    with chromium_session(require_chromium(), page.as_uri() + "?q=%3E5", tmp_path) as browser:
        assert _read(browser, "a") == ["Bob 7"]
