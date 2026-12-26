"""Real-browser sort contract for simple tables (flat and sectioned)."""

import json
from pathlib import Path

from grid_view_spec.hosts.memory import InMemoryHost
from grid_view_spec.render import render_grid_view_spec
from grid_view_spec.types.formatters import CurrencyFormatter
from grid_view_spec.types.json import JsonObject
from grid_view_spec.types.layout import GridViewArea, GridViewLayout
from grid_view_spec.types.spec import GridViewSpec
from grid_view_spec.types.table_v2 import GridViewColumn, GridViewTable
from tests.browser_testing import require_chromium, run_headless_chromium


def test_simple_table_sort_in_browser(tmp_path: Path) -> None:
    chromium = require_chromium()
    bundle = (
        Path(__file__).resolve().parents[1]
        / "src/grid_view_spec/static/grid_view_spec/gridviewspec.js"
    )
    columns = (
        GridViewColumn(id="name", label="Name", sortable=True),
        GridViewColumn(id="ver", label="Version", sortable=True),
        GridViewColumn(id="code", label="Code", sortable=True),
        GridViewColumn(id="date", label="Date", sortable=True),
        GridViewColumn(id="num", label="Number", type="number", sortable=True),
        GridViewColumn(id="money", label="Money", type="currency", sortable=True),
        GridViewColumn(id="rank", label="Rank", type="text", sortable=True),
        GridViewColumn(id="weight", label="Weight", type="number", sortable=True),
        GridViewColumn(id="mixed", label="Mixed", sortable=True),
        GridViewColumn(
            id="own",
            label="Own locale",
            type="currency",
            sortable=True,
            currency_formatter=CurrencyFormatter(locale="uk-UA"),
        ),
    )
    flat_rows: tuple[JsonObject, ...] = (
        {
            "id": "r1",
            "weight": 5.0,
            "mixed": "two",
            "mixed__sort_val": -2,
            "own": "20",
            "name": "Ten",
            "ver": "3.10",
            "code": "A-10",
            "date": "2024-12-01",
            "num": "10",
            "money": "$1.234",
            "rank": "high",
            "rank__sort_val": 1.5,
        },
        {
            "id": "r2",
            "name": "Dash",
            "ver": "—",
            "code": "—",
            "date": "—",
            "num": "—",
            "money": "—",
            "rank": "—",
        },
        {
            "id": "r3",
            "weight": 1.234,
            "mixed": "-5",
            "own": "1.234",
            "name": "Nine",
            "ver": "3.9",
            "code": "A-2",
            "date": "2024-05-03",
            "num": "2",
            "money": "$20",
            "rank": "low",
            "rank__sort_val": 1.125,
        },
        {
            "id": "r4",
            "name": "Blank",
            "ver": "",
            "code": "",
            "date": "",
            "num": "",
            "money": "",
            "rank": "",
        },
        {
            "id": "r5",
            "weight": 700,
            "mixed": "ten",
            "mixed__sort_val": -10,
            "own": "300",
            "name": "Neg",
            "ver": "3.2",
            "code": "A-1",
            "date": "2024-05-10",
            "num": "\u221250",
            "money": "$100",
            "rank": "neg",
            "rank__sort_val": -10,
        },
        {
            "id": "r6",
            "name": "Neg2",
            "ver": "3.1",
            "code": "A-20",
            "date": "2024-01-01",
            "num": "-2",
            "money": "$5",
            "rank": "neg2",
            "rank__sort_val": -2,
        },
    )
    sectioned_rows: tuple[JsonObject, ...] = (
        {"__section__": True, "section_label": "S1"},
        {
            "id": "s1a",
            "name": "A",
            "ver": "3.10",
            "code": "A-10",
            "date": "2024-12-01",
            "num": "10",
            "money": "$100",
            "rank": "a",
            "rank__sort_val": 10,
        },
        {
            "id": "s1b",
            "name": "Blank",
            "ver": "",
            "code": "",
            "date": "",
            "num": "",
            "money": "",
            "rank": "",
        },
        {
            "id": "s1c",
            "name": "B",
            "ver": "3.9",
            "code": "A-2",
            "date": "2024-05-03",
            "num": "2",
            "money": "$20",
            "rank": "b",
            "rank__sort_val": 2,
        },
    )
    flat = GridViewTable(id="flat", columns=columns, rows=flat_rows)
    sectioned = GridViewTable(id="sect", columns=columns, rows=sectioned_rows)
    spec = GridViewSpec(
        id="sort_browser",
        blocks=(flat, sectioned),
        layout=GridViewLayout(root=GridViewArea(id="root", blocks=(flat.id, sectioned.id))),
    )
    markup = render_grid_view_spec(spec, (), host=InMemoryHost(), backend="html")
    expected = {
        "ver_asc": ["r6", "r5", "r3", "r1", "r2", "r4"],
        "ver_desc": ["r1", "r3", "r5", "r6", "r2", "r4"],
        "code_asc": ["r5", "r3", "r1", "r6", "r2", "r4"],
        "code_desc": ["r6", "r1", "r3", "r5", "r2", "r4"],
        "date_asc": ["r6", "r3", "r5", "r1", "r2", "r4"],
        "date_desc": ["r1", "r5", "r3", "r6", "r2", "r4"],
        "num_asc": ["r5", "r6", "r3", "r1", "r2", "r4"],
        "num_desc": ["r1", "r3", "r6", "r5", "r2", "r4"],
        "money_asc": ["r6", "r3", "r5", "r1", "r2", "r4"],
        "money_desc": ["r1", "r5", "r3", "r6", "r2", "r4"],
        "rank_asc": ["r5", "r6", "r3", "r1", "r2", "r4"],
        "rank_desc": ["r1", "r3", "r6", "r5", "r2", "r4"],
        "weight_asc": ["r3", "r1", "r5", "r2", "r4", "r6"],
        "weight_desc": ["r5", "r1", "r3", "r2", "r4", "r6"],
        "mixed_asc": ["r5", "r1", "r3", "r2", "r4", "r6"],
        "own_asc": ["r3", "r1", "r5", "r2", "r4", "r6"],
        "search_weight": ["r3"],
        "search_unit": ["r5"],
        "search_shown_text": ["r1"],
        "search_sort_value": [],
        "compare_sort_value": ["r1", "r3"],
        "search_edited": [],
        "search_edited_text": ["r3"],
        "sect_num_asc": ["s1c", "s1a", "s1b"],
        "sect_num_desc": ["s1a", "s1c", "s1b"],
        "sect_ver_asc": ["s1c", "s1a", "s1b"],
        "sect_ver_desc": ["s1a", "s1c", "s1b"],
    }
    script = """
    function order(tableId, colKey, clicks) {
      const wrap = document.getElementById("cm-table-" + tableId);
      const th = wrap.querySelector('th[data-cm-sort="' + colKey + '"]');
      for (let i = 0; i < clicks; i++) th.click();
      const ids = Array.from(wrap.querySelectorAll("tbody tr.cm-row"))
        .map((r) => r.dataset.cmRowId);
      // Reset to original order by clicking until unsorted
      while (th.classList.contains("cm-th-sorted")) th.click();
      return ids;
    }
    const box = document.createElement("input");
    box.setAttribute("data-cm-search", "");
    document.getElementById("cm-table-flat").prepend(box);
    window.GridView.SimpleTable.initAll(document);
    function found(query) {
      box.value = query;
      box.dispatchEvent(new Event("input", { bubbles: true }));
      const rows = document.querySelectorAll("#cm-table-flat tbody tr.cm-row:not([hidden])");
      const ids = Array.from(rows).map((r) => r.dataset.cmRowId);
      box.value = "";
      box.dispatchEvent(new Event("input", { bubbles: true }));
      return ids;
    }
    // An edit stores what the user typed, with its last zero.
    function foundAfterEdit(query) {
      const cell = document.querySelector('[data-cm-row-id="r3"] td[data-cm-col-key="weight"]');
      cell.dataset.cmSortVal = cell.dataset.cmExportRaw = "1.250";
      return found(query);
    }
    const got = {
      ver_asc: order("flat", "ver", 1),
      ver_desc: order("flat", "ver", 2),
      code_asc: order("flat", "code", 1),
      code_desc: order("flat", "code", 2),
      date_asc: order("flat", "date", 1),
      date_desc: order("flat", "date", 2),
      num_asc: order("flat", "num", 1),
      num_desc: order("flat", "num", 2),
      money_asc: order("flat", "money", 1),
      money_desc: order("flat", "money", 2),
      rank_asc: order("flat", "rank", 1),
      rank_desc: order("flat", "rank", 2),
      weight_asc: order("flat", "weight", 1),
      weight_desc: order("flat", "weight", 2),
      mixed_asc: order("flat", "mixed", 1),
      own_asc: order("flat", "own", 1),
      search_weight: found("Weight:<2"),
      search_unit: found("Weight:>600kg"),
      search_shown_text: found("high"),
      search_sort_value: found("1.5"),
      compare_sort_value: found("Rank:>1"),
      search_edited: foundAfterEdit("Weight:>1000"),
      search_edited_text: foundAfterEdit("Weight:1.250"),
      sect_num_asc: order("sect", "num", 1),
      sect_num_desc: order("sect", "num", 2),
      sect_ver_asc: order("sect", "ver", 1),
      sect_ver_desc: order("sect", "ver", 2),
    };
    document.getElementById("out").textContent = JSON.stringify(got);
    """
    page = tmp_path / "sort.html"
    page.write_text(
        # Texts are German here, but the numbers that Python writes keep their point.
        '<html><body><script type="application/json" id="grid-view-config">'
        '{"locale": "de"}</script>'
        f'{markup}<pre id="out"></pre>'
        f'<script src="{bundle.as_uri()}"></script>'
        f"<script>{script}</script></body></html>",
        encoding="utf-8",
    )
    result = run_headless_chromium(chromium, page, tmp_path)
    assert result.returncode == 0, result.stderr
    marker = 'id="out">'
    raw = result.stdout.split(marker, 1)[1].split("</pre>", 1)[0]
    assert json.loads(raw) == expected
