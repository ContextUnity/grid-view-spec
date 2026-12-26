"""The browser and Python select and order the same rows of one rendered table."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from grid_view_spec.hosts.memory import InMemoryHost
from grid_view_spec.render import render_grid_view_spec
from grid_view_spec.search import parse_query, select_rows
from grid_view_spec.types.filters_v2 import GridViewFilter
from grid_view_spec.types.formatters import CurrencyFormatter
from grid_view_spec.types.host import GridViewHostConfig
from grid_view_spec.types.json import JsonObject, JsonValue, json_script
from grid_view_spec.types.layout import GridViewArea, GridViewLayout
from grid_view_spec.types.spec import GridViewSpec
from grid_view_spec.types.table_v2 import GridViewColumn, GridViewTable
from tests.browser_testing import require_chromium, run_headless_chromium

_BUNDLE = (
    Path(__file__).resolve().parents[1] / "src/grid_view_spec/static/grid_view_spec/gridviewspec.js"
)
_CELLS: tuple[JsonValue, ...] = (
    *(None, "", "-", "—", [], 0, "0", "0 kg", 5, 5.0, 45.5, -5, "−50", 1234, "1 234,56", "1.234"),
    *("1,200", "$1,200.50", "900 грн", "1 200 грн", "50%", "50% off", "a%b", "5 / 25", "10-20"),
    *("20px", "3.9", "3.10", "A-2", "A-10", "2024-05-03", "03.05.2024", True, False, "true"),
    *("Alpha", "alpha beta", "Beta", "foo", "foo-bar", "Їжак", "їжа", "Straße", 'say "hi"', "a:b"),
    *(["lab", "xray"], ["lab"], [5, 7], "a, b", "a/b", "C++", "x..y", "^top", "5$", "!bang"),
)
_COLUMNS = (
    GridViewColumn(id="any", label="Any", sortable=True),
    GridViewColumn(id="num", label="Num", type="number", sortable=True),
    GridViewColumn(
        id="money",
        label="Money",
        type="currency",
        sortable=True,
        currency_formatter=CurrencyFormatter(locale="uk-UA"),
    ),
    GridViewColumn(id="text", label="Text", filter=GridViewFilter("text", "", "text", "text")),
    GridViewColumn(id="set", label="Set", filter=GridViewFilter("set", "", "set", "set")),
    GridViewColumn(id="own", label="Own", sortable=True),
)
_QUERIES = (
    *("5", "50", "-5", "45.5", "1234", "1 234", "alpha", "ALPHA", "alpha beta", "alpha+beta"),
    *("alpha,foo", "alpha/foo", "foo -bar", "-foo", "-alpha+-foo", "!foo", "!!foo", "!>10"),
    *(">10", ">=5", "<0", "<=0", "=0", "=5", "=1200", "> 1 000", ">10+<100", ">10,<0", "10..50"),
    *("50..10", "-10..0", "^a", "^foo", "a$", "bar$", "a%", "%a", "%a%", "%", "%%", "50% off"),
    *("a%b", "50%", '"alpha beta"', '"hi"', '"-"', '"a:b"', '""', "a:b", "x..y", "їжа", "ЇЖА"),
    *(
        "straße",
        "2024",
        "2024-05",
        "2024-05-03",
        "03.05",
        "A-10",
        "lab",
        "lab+xray",
        "true",
        "20px",
    ),
    *("грн", "900 грн", "c++", "0", "—", "-", "own1", "7", "nothing"),
    # A query that is not finished hides no row.
    *(">", ">=", "10..", "..10", '"abc', "foo+", "foo,", "foo -", "!", "^", "$"),
)
_SCOPED = (
    *("num:5", "num:>10", "NUM:=0", "any:alpha", "any:^a", "num:10..50", "any:!foo", "own:3"),
    *("money:>100", "any:alpha+num:<9", "any:", "num:>", "nosuch:5", '"any:alpha"', "-any:foo"),
)
_MODES: tuple[JsonValue, ...] = ({"mode": "empty"}, {"mode": "non_empty"})
# A checklist offers the texts that its cells show.
_CHOICES: tuple[JsonValue, ...] = (
    *({"values": []}, {"values": ["7"]}, {"values": ["5.0"]}, {"values": ["Alpha", "foo"]}),
    *({"values": ["lab"]}, {"values": ["True"]}, {"values": ["0"]}),
)


def _rows() -> tuple[JsonObject, ...]:
    rows: list[JsonObject] = []
    for index, cell in enumerate(_CELLS):
        other = _CELLS[(index * 7 + 3) % len(_CELLS)]
        row: JsonObject = {"id": str(index), "any": cell, "num": cell, "money": cell}
        row |= {"text": other, "set": other, "own": f"own{index}", "own__sort_val": index % 9 - 4}
        rows.append(row)
    return tuple(rows)


@pytest.mark.parametrize("locale", ["en", "uk", "de"])
def test_the_browser_and_python_agree(tmp_path: Path, locale: str) -> None:
    chromium = require_chromium()
    rows = _rows()
    table = GridViewTable(id="t", columns=_COLUMNS, rows=rows)
    spec = GridViewSpec(
        id="parity",
        blocks=(table,),
        layout=GridViewLayout(root=GridViewArea(id="root", blocks=("t",))),
    )
    host = InMemoryHost(config=GridViewHostConfig(data_locale=locale))
    markup = render_grid_view_spec(spec, (), host=host, backend="html")
    asked: list[dict[str, str]] = [{"q": query} for query in (*_QUERIES, *_SCOPED)]
    for column in _COLUMNS:
        for entry in (*_QUERIES, *_MODES, *(_CHOICES if column.id == "set" else ())):
            asked.append({"col_q": json.dumps({column.id: entry})})
        if column.sortable:
            for direction in ("asc", "desc"):
                asked.append({"sort": json.dumps([{"colId": column.id, "sort": direction}])})
    script = """
    const wrap = document.getElementById("cm-table-t");
    const box = document.createElement("input");
    box.setAttribute("data-cm-search", "");
    wrap.prepend(box);
    window.GridView.SimpleTable.initAll(document);
    const ids = () => Array.from(wrap.querySelectorAll("tbody tr.cm-row:not([hidden])"))
      .map((row) => row.dataset.cmRowId);
    const apply = () => box.dispatchEvent(new Event("input", { bubbles: true }));
    const answers = JSON.parse(document.getElementById("asked").textContent).map((query) => {
      if (query.sort) {
        const [{ colId, sort }] = JSON.parse(query.sort);
        const th = wrap.querySelector(`th[data-cm-sort="${colId}"]`);
        th.click();
        if (sort === "desc") th.click();
        const found = ids();
        while (th.classList.contains("cm-th-sorted")) th.click();
        return found;
      }
      const [[key, entry]] = query.col_q ? Object.entries(JSON.parse(query.col_q)) : [[null, null]];
      const th = key && wrap.querySelector(`th[data-cm-col-key="${key}"]`);
      const text = typeof entry === "string" ? entry : JSON.stringify(entry);
      if (th) th.dataset.cmColFilterValue = text;
      box.value = query.q ?? "";
      apply();
      const found = ids();
      if (th) delete th.dataset.cmColFilterValue;
      box.value = "";
      apply();
      return found;
    });
    document.getElementById("out").textContent = JSON.stringify(answers);
    """
    page = tmp_path / "parity.html"
    config = json_script({"locale": locale})
    page.write_text(
        '<html><head><meta charset="utf-8"></head><body>'
        f'<script type="application/json" id="grid-view-config">{config}</script>'
        f'<script type="application/json" id="asked">{json_script(asked)}</script>'
        f'{markup}<pre id="out"></pre><script src="{_BUNDLE.as_uri()}"></script>'
        f"<script>{script}</script></body></html>",
        encoding="utf-8",
    )
    result = run_headless_chromium(chromium, page, tmp_path)
    raw = result.stdout.split('id="out">', 1)[1].split("</pre>", 1)[0]
    answers = json.loads(raw)
    assert len(answers) == len(asked)
    different: list[str] = []
    for query, browser in zip(asked, answers, strict=True):
        plan = parse_query(table, query, locale=locale)
        python = [str(row["id"]) for row in select_rows(rows, plan)]
        if python != browser:
            only = [
                [_CELLS[int(key)] for key in a if key not in b]
                for a, b in ((python, browser), (browser, python))
            ]
            different.append(f"{query}: only Python {only[0]}, only the browser {only[1]}")
    assert not different, f"{len(different)} of {len(asked)}\n" + "\n".join(different)
