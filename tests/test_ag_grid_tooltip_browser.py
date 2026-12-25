"""Browser proof for the public AG Grid tooltip and inline table editing."""

from __future__ import annotations

import html
import json
import re
from pathlib import Path

import pytest

from grid_view_spec.hosts.memory import InMemoryHost
from grid_view_spec.render.spec_renderer import render_grid_view_spec
from grid_view_spec.types.json import JsonValue
from grid_view_spec.validate import spec_from_wire
from tests.browser_testing import chromium_session, require_chromium, run_headless_chromium


def test_ag_grid_tooltip_keeps_its_skin_and_displays_falsey_scalars(tmp_path: Path) -> None:
    chromium = require_chromium()

    static = Path(__file__).resolve().parents[1] / "src/grid_view_spec/static/grid_view_spec"
    page = tmp_path / "ag-grid-tooltip.html"
    page.write_text(
        f"""<!doctype html>
<html><head><link rel="stylesheet" href="{(static / "gridviewspec.css").as_uri()}"></head>
<body>
<script src="{(static / "gridviewspec.js").as_uri()}"></script>
<script src="{(static / "gridviewspec-ag-grid.js").as_uri()}"></script>
<pre id="result"></pre>
<script>
window.addEventListener("load", () => {{
  const Tooltip = window.GridView?.AgGrid?.Tooltip;
  if (typeof Tooltip !== "function") throw new Error("AG Grid tooltip was not installed");
  const render = value => {{
    const component = new Tooltip();
    component.init({{ value }});
    const element = component.getGui();
    document.body.appendChild(element);
    return {{
      element,
      text: element.textContent,
      display: getComputedStyle(element).display,
      position: getComputedStyle(element).position,
      floating: element.classList.contains("cm-ellipsis-tip--floating"),
    }};
  }};
  const zero = render(0);
  const falseValue = render(false);
  const blank = render("  ");
  const hostile = render("<img src=x onerror=alert(1)>");
  document.getElementById("result").textContent = JSON.stringify({{
    zero: [zero.text, zero.display, zero.position, zero.floating],
    falseValue: [falseValue.text, falseValue.display, falseValue.position, falseValue.floating],
    blank: [blank.text, blank.display],
    hostile: [hostile.text, hostile.element.querySelector("img") === null],
  }});
}});
</script>
</body></html>
""",
        encoding="utf-8",
    )
    result = run_headless_chromium(chromium, page, tmp_path)
    assert result.returncode == 0, result.stderr
    match = re.search(r'<pre id="result">(.*?)</pre>', result.stdout, re.S)
    assert match is not None, result.stdout
    state = json.loads(html.unescape(match.group(1)))
    assert state["zero"] == ["0", "block", "fixed", True]
    assert state["falseValue"] == ["false", "block", "fixed", True]
    assert state["blank"] == ["", "none"]
    assert state["hostile"] == ["<img src=x onerror=alert(1)>", True]


_EDIT_COLUMNS: list[JsonValue] = [
    {
        "id": "sku",
        "label": "S",
        "field": "sku",
        "editable": True,
        "editor": {
            "type": "text",
            "validators": [{"kind": "pattern", "value": "[A-Za-z]+"}],
        },
    },
    {
        "id": "qty",
        "label": "Q",
        "field": "qty",
        "editable": True,
        "editor": {
            "type": "number",
            "validators": [{"kind": "min", "value": 0}, {"kind": "max", "value": 100}],
        },
    },
    {
        "id": "day",
        "label": "D",
        "field": "day",
        "editable": True,
        "editor": {
            "type": "date",
            "validators": [
                {"kind": "min", "value": "2026-01-01"},
                {"kind": "max", "value": "2026-12-31"},
            ],
        },
    },
    {
        "id": "code",
        "label": "C",
        "field": "code",
        "editable": True,
        "editor": {"type": "text", "validators": [{"kind": "max_length", "value": 3}]},
    },
    {
        "id": "kind",
        "label": "K",
        "field": "kind",
        "editable": True,
        "editor": {"type": "select", "options": [{"value": "a", "label": "Alpha"}]},
    },
    {"id": "ok", "label": "O", "field": "ok", "type": "boolean", "editable": True},
    {"id": "note", "label": "N", "field": "note", "renderer": "nobody"},
]
_MARKUP = "<img src=x onerror=alert(1)>"
_ROW: dict[str, JsonValue] = {
    "id": 7,
    "sku": "A",
    "qty": 1,
    "day": "2026-03-01",
    "code": "ab",
    "kind": "zz",
    "ok": 1,
    "note": _MARKUP,
}
_NO_ID = {key: value for key, value in _ROW.items() if key != "id"}
# Stored values the editors cannot hold as they are: none of them may be sent or redrawn.
_BLANK: dict[str, JsonValue] = {"id": 7, "sku": "A", "note": _MARKUP} | dict.fromkeys(
    ("qty", "day", "code", "kind", "ok")
)
_OTHER_TYPES: dict[str, JsonValue] = _ROW | {
    "qty": "1.50",
    "day": "2026-03-01T10:00:00",
    "code": 5,
    "kind": 1,
    "ok": "false",
}

# The page half of the table driver; Python types into the editor it opens.
_EDIT_SCRIPT = """
const sleep = (ms) => new Promise((done) => setTimeout(done, ms));
const until = async (ready) => {
  for (let tries = 0; !ready() && tries < 100; tries += 1) await sleep(50);
};
const posts = [], answers = [];
let toasts = 0, last = "sku", loaded = "";
const names = [];
const nameOf = (el) => el.getAttribute("aria-labelledby")
  ? document.getElementById(el.getAttribute("aria-labelledby"))?.textContent.trim()
  : el.getAttribute("aria-label");
window.fetch = (url, init = {}) => {
  if (init.method !== "POST") {
    return Promise.resolve(new Response(JSON.stringify({ data: [ROW], lastRow: 1 })));
  }
  posts.push(JSON.parse(init.body));
  return new Promise((done) => answers.push(done));
};
const ag = BACKEND === "ag_grid";
const cell = (col) => document.querySelector(
  ag ? `.ag-center-cols-container [col-id="${col}"]` : `td[data-cm-col-key="${col}"]`);
const view = (col) => (ag ? cell(col) : cell(col).querySelector(".cm-cell-edit-view"))
  .textContent.trim();
window.table = {
  async ready() {
    const added = (records) => records.flatMap((record) => [...record.addedNodes]);
    new MutationObserver((records) => {
      toasts += added(records).filter((node) => node.classList?.contains("cm-toast")).length;
    }).observe(document.body, { childList: true, subtree: true });
    GridView.bootScope(document);
    await until(() => cell("sku")?.textContent.includes("A"));
    await sleep(200);
    loaded = [view("kind"), view("ok")];
  },
  // Open the editor of a cell and select its text; false when it does not open.
  async open(col) {
    last = col;
    if (ag) GridView.byId.get("t").gridApi.startEditingCell({ rowIndex: 0, colKey: col });
    else if (!cell(col).querySelector("input, select").disabled) {
      cell(col).querySelector("[data-cm-cell-edit]").click();
    }
    await sleep(100);
    const input = cell(col).querySelector("input, select, [tabindex]");
    if (!input || input.disabled || !cell(col).contains(document.activeElement)) return false;
    names.push(nameOf(cell(col).querySelector("input, select, [role=combobox]")));
    input.select?.();
    return true;
  },
  async answer(index, status, body) {
    await until(() => answers[index]);
    answers[index](new Response(JSON.stringify(body ?? {}), { status }));
    await sleep(200);
  },
  state: () => ({
    posts: posts.map((post) => [post.row_id, post.values]),
    toasts,
    loaded,
    names,
    cells: [view("sku"), view("qty")],
    cell: view(last),
    message: ag ? "" : cell(last).querySelector("input, select").validationMessage,
    markup: ag ? [view("note"), cell("note").querySelector("img") === null] : null,
  }),
};
"""

_STALE_QTY = {"row": {"sku": "NEW", "qty": 1}}


@pytest.mark.parametrize(
    ("backend", "mode", "endpoint", "row", "steps", "expected"),
    [
        pytest.param(
            "ag_grid",
            "cell",
            "/save/{id}",
            _ROW,
            [["edit", "sku", "new"], ["answer", 0, 400]],
            {"posts": [["7", {"sku": "new"}]], "toasts": 1, "cells": ["A", "1"]},
            id="cell-refused",
        ),
        pytest.param(
            "ag_grid",
            "cell",
            "/save/{id}",
            _NO_ID,
            [["edit", "sku", "new"]],
            {"posts": [], "toasts": 1, "cells": ["A", "1"]},
            id="cell-no-id-for-id-endpoint",
        ),
        pytest.param(
            "ag_grid",
            "cell",
            "/save",
            _NO_ID,
            [["edit", "sku", "new"], ["answer", 0, 200]],
            {"posts": [["", {"sku": "new"}]], "toasts": 0, "cells": ["new", "1"]},
            id="cell-no-id",
        ),
        pytest.param(
            "ag_grid",
            "cell",
            "/save/{id}",
            _ROW,
            [["edit", "sku", "n3w"]],
            {"posts": [], "toasts": 1, "cells": ["A", "1"]},
            id="cell-invalid",
        ),
        pytest.param(
            "ag_grid",
            "row",
            "/save/{id}",
            _ROW,
            [
                ["edit", "sku", "new"],
                ["edit", "qty", "9"],
                ["answer", 0, 400],
                ["edit", "qty", "5"],
                ["answer", 1, 200],
            ],
            {
                "posts": [["7", {"sku": "new"}], ["7", {"qty": 5}]],
                "opened": [True, False, True],
                "toasts": 1,
                "cells": ["A", "5"],
            },
            id="row-refused-then-next-edit",
        ),
        pytest.param(
            "ag_grid",
            "cell",
            "/save/{id}",
            _ROW,
            [
                ["edit", "sku", "new"],
                ["edit", "sku", "newer"],
                ["edit", "qty", "5"],
                ["answer", 0, 200, _STALE_QTY],
                ["answer", 1, 200],
            ],
            {
                "posts": [["7", {"sku": "new"}], ["7", {"qty": 5}]],
                "opened": [True, False, True],
                "toasts": 0,
                "cells": ["NEW", "5"],
            },
            id="cell-edits-while-saving",
        ),
        pytest.param(
            "html",
            "cell",
            "/save/{id}",
            _ROW,
            [
                ["edit", "sku", "new"],
                ["edit", "qty", "5"],
                ["answer", 0, 200, _STALE_QTY],
                ["answer", 1, 200],
            ],
            {
                "posts": [["7", {"sku": "new"}], ["7", {"qty": 5}]],
                "toasts": 0,
                "cells": ["new", "5"],
            },
            id="simple-row-answer-keeps-saving-cell",
        ),
        pytest.param(
            "ag_grid",
            "cell",
            "/save/{id}",
            _ROW,
            [["edit", "qty", "999"]],
            {"posts": [], "cell": "1", "toasts": 1},
            id="cell-number-over-max",
        ),
        pytest.param(
            "ag_grid",
            "cell",
            "/save/{id}",
            _ROW,
            [["edit", "qty", "-1"]],
            {"posts": [], "cell": "1", "toasts": 1},
            id="cell-number-under-min",
        ),
        pytest.param(
            "ag_grid",
            "cell",
            "/save/{id}",
            _ROW,
            [["edit", "qty", "abc"]],
            {"posts": [], "cell": "1", "toasts": 1},
            id="cell-number-text",
        ),
        pytest.param(
            "ag_grid",
            "cell",
            "/save/{id}",
            _ROW,
            [["edit", "qty", "1,5"]],
            {"posts": [], "cell": "1", "toasts": 1},
            id="cell-number-comma",
        ),
        pytest.param(
            "ag_grid",
            "cell",
            "/save/{id}",
            _ROW,
            [["edit", "qty", "99.1234567890123456"]],
            {"posts": [], "cell": "1", "toasts": 1},
            id="cell-number-too-precise",
        ),
        pytest.param(
            "ag_grid",
            "cell",
            "/save/{id}",
            _ROW,
            [["edit", "day", "06152025"]],
            {"posts": [], "cell": "2026-03-01", "toasts": 1},
            id="cell-date-under-min",
        ),
        pytest.param(
            "ag_grid",
            "cell",
            "/save/{id}",
            _ROW,
            [["edit", "day", "06152027"]],
            {"posts": [], "cell": "2026-03-01", "toasts": 1},
            id="cell-date-over-max",
        ),
        pytest.param(
            "ag_grid",
            "cell",
            "/save/{id}",
            _ROW,
            [["edit", "code", "abcd"]],
            {"posts": [], "cell": "ab", "toasts": 1},
            id="cell-text-over-max-length",
        ),
        pytest.param(
            "ag_grid",
            "cell",
            "/save/{id}",
            _ROW,
            [["edit", "day", "02302026"]],
            {"posts": [], "cell": "2026-03-01", "toasts": 1},
            id="cell-date-unreadable",
        ),
        pytest.param(
            "ag_grid",
            "cell",
            "/save/{id}",
            _ROW,
            [["edit", "qty", "1.5"], ["answer", 0, 200]],
            {"posts": [["7", {"qty": 1.5}]], "cell": "1.5", "toasts": 0},
            id="cell-number-decimal",
        ),
        pytest.param(
            "ag_grid",
            "cell",
            "/save/{id}",
            _ROW,
            [["edit", "qty", ["Delete", "Enter"]], ["answer", 0, 200]],
            {"posts": [["7", {"qty": None}]], "cell": "", "toasts": 0},
            id="cell-number-clear",
        ),
        pytest.param(
            "ag_grid",
            "cell",
            "/save/{id}",
            _ROW,
            [["edit", "day", "06152026"], ["answer", 0, 200]],
            {"posts": [["7", {"day": "2026-06-15"}]], "cell": "2026-06-15", "toasts": 0},
            id="cell-date-typed",
        ),
        pytest.param(
            "ag_grid",
            "cell",
            "/save/{id}",
            _ROW,
            [
                [
                    "edit",
                    "day",
                    ["Delete", "ArrowRight", "Delete", "ArrowRight", "Delete", "Enter"],
                ],
                ["answer", 0, 200],
            ],
            {"posts": [["7", {"day": ""}]], "cell": "", "toasts": 0},
            id="cell-date-clear",
        ),
        pytest.param(
            "html",
            "cell",
            "/save/{id}",
            _ROW,
            [["edit", "qty", "999"]],
            {"posts": [], "cell": "1", "message": "Invalid value"},
            id="simple-number-over-max",
        ),
        pytest.param(
            "html",
            "cell",
            "/save/{id}",
            _ROW,
            [["edit", "qty", "-1"]],
            {"posts": [], "cell": "1", "message": "Invalid value"},
            id="simple-number-under-min",
        ),
        pytest.param(
            "html",
            "cell",
            "/save/{id}",
            _ROW,
            [["edit", "qty", "abc"]],
            {"posts": [], "cell": "1", "message": "Invalid value"},
            id="simple-number-text",
        ),
        pytest.param(
            "html",
            "cell",
            "/save/{id}",
            _ROW,
            [["edit", "qty", "1,5"]],
            {"posts": [], "cell": "1", "message": "Invalid value"},
            id="simple-number-comma",
        ),
        pytest.param(
            "html",
            "cell",
            "/save/{id}",
            _ROW,
            [["edit", "qty", "99.1234567890123456"]],
            {"posts": [], "cell": "1", "message": "Invalid value"},
            id="simple-number-too-precise",
        ),
        pytest.param(
            "html",
            "cell",
            "/save/{id}",
            _ROW,
            [["edit", "day", "06152025"]],
            {"posts": [], "cell": "2026-03-01", "message": "Value must be 01/01/2026 or later."},
            id="simple-date-under-min",
        ),
        pytest.param(
            "html",
            "cell",
            "/save/{id}",
            _ROW,
            [["edit", "day", "06152027"]],
            {"posts": [], "cell": "2026-03-01", "message": "Value must be 12/31/2026 or earlier."},
            id="simple-date-over-max",
        ),
        pytest.param(
            "html",
            "cell",
            "/save/{id}",
            _ROW,
            [["edit", "code", "abcd"]],
            {"posts": [], "cell": "ab", "message": "Invalid value"},
            id="simple-text-over-max-length",
        ),
        pytest.param(
            "html",
            "cell",
            "/save/{id}",
            _ROW,
            [["edit", "day", "02302026"]],
            {"posts": [], "cell": "2026-03-01"},
            id="simple-date-unreadable",
        ),
        pytest.param(
            "html",
            "cell",
            "/save/{id}",
            _ROW,
            [["edit", "qty", "1.5"], ["answer", 0, 200]],
            {"posts": [["7", {"qty": 1.5}]], "cell": "1.5"},
            id="simple-number-decimal",
        ),
        pytest.param(
            "html",
            "cell",
            "/save/{id}",
            _ROW,
            [["edit", "qty", ["Delete", "Enter"]], ["answer", 0, 200]],
            {"posts": [["7", {"qty": None}]], "cell": "—"},
            id="simple-number-clear",
        ),
        pytest.param(
            "html",
            "cell",
            "/save/{id}",
            _ROW,
            [["edit", "day", "06152026"], ["answer", 0, 200]],
            {"posts": [["7", {"day": "2026-06-15"}]], "cell": "2026-06-15"},
            id="simple-date-typed",
        ),
        pytest.param(
            "html",
            "cell",
            "/save/{id}",
            _ROW,
            [
                [
                    "edit",
                    "day",
                    ["Delete", "ArrowRight", "Delete", "ArrowRight", "Delete", "Enter"],
                ],
                ["answer", 0, 200],
            ],
            {"posts": [["7", {"day": ""}]], "cell": "—"},
            id="simple-date-clear",
        ),
        pytest.param(
            "ag_grid",
            "cell",
            "/save/{id}",
            _ROW,
            [["edit", "kind", ["Enter"]], ["edit", "kind", ["Escape"]]],
            {"posts": [], "loaded": ["zz", "✓"], "cell": "zz", "toasts": 0},
            id="cell-select-unlisted-value",
        ),
        pytest.param(
            "ag_grid",
            "cell",
            "/save/{id}",
            _ROW,
            [["lang", "uk"], ["edit", "qty", "2,5"], ["answer", 0, 200]],
            {"posts": [["7", {"qty": 2.5}]], "cell": "2.5", "toasts": 0},
            id="cell-uk-comma",
        ),
        pytest.param(
            "ag_grid",
            "cell",
            "/save/{id}",
            _ROW,
            [["lang", "uk"], ["edit", "qty", "2.5"], ["answer", 0, 200]],
            {"posts": [["7", {"qty": 2.5}]], "cell": "2.5", "toasts": 0},
            id="cell-uk-point",
        ),
        pytest.param(
            "ag_grid",
            "cell",
            "/save/{id}",
            {**_ROW, "qty": "1.5"},
            [["lang", "uk"], ["edit", "qty", "1,50"]],
            {"posts": [], "cell": "1.5", "toasts": 0},
            id="cell-uk-comma-same-number",
        ),
        pytest.param(
            "ag_grid",
            "cell",
            "/save/{id}",
            _ROW,
            [["lang", "uk"], ["edit", "qty", "1.000,5"]],
            {"posts": [], "cell": "1", "toasts": 1},
            id="cell-uk-both-separators",
        ),
        pytest.param(
            "ag_grid",
            "cell",
            "/save/{id}",
            _ROW,
            [["lang", "uk"], ["edit", "qty", "1,0,5"]],
            {"posts": [], "cell": "1", "toasts": 1},
            id="cell-uk-two-commas",
        ),
        pytest.param(
            "ag_grid",
            "cell",
            "/save/{id}",
            _ROW,
            [["lang", "uk"], ["edit", "qty", "1 5"]],
            {"posts": [], "cell": "1", "toasts": 1},
            id="cell-uk-space",
        ),
        pytest.param(
            "ag_grid",
            "cell",
            "/save/{id}",
            _ROW,
            [["lang", "uk_UA"], ["edit", "qty", "1,5"]],
            {"posts": [], "cell": "1", "toasts": 1},
            id="cell-invalid-lang-comma",
        ),
        pytest.param(
            "html",
            "cell",
            "/save/{id}",
            _ROW,
            [["lang", "uk"], ["edit", "qty", "2,5"], ["answer", 0, 200]],
            {"posts": [["7", {"qty": 2.5}]], "cell": "2.5"},
            id="simple-uk-comma",
        ),
        pytest.param(
            "html",
            "cell",
            "/save/{id}",
            _ROW,
            [["lang", "uk"], ["edit", "qty", "2.5"], ["answer", 0, 200]],
            {"posts": [["7", {"qty": 2.5}]], "cell": "2.5"},
            id="simple-uk-point",
        ),
        pytest.param(
            "html",
            "cell",
            "/save/{id}",
            {**_ROW, "qty": "1.5"},
            [["lang", "uk"], ["edit", "qty", "1,50"]],
            {"posts": [], "cell": "1.5"},
            id="simple-uk-comma-same-number",
        ),
        pytest.param(
            "html",
            "cell",
            "/save/{id}",
            _ROW,
            [["lang", "uk"], ["edit", "qty", "1.000,5"]],
            {"posts": [], "cell": "1", "message": "Invalid value"},
            id="simple-uk-both-separators",
        ),
        pytest.param(
            "html",
            "cell",
            "/save/{id}",
            _ROW,
            [["lang", "uk"], ["edit", "qty", "1,0,5"]],
            {"posts": [], "cell": "1", "message": "Invalid value"},
            id="simple-uk-two-commas",
        ),
        pytest.param(
            "html",
            "cell",
            "/save/{id}",
            _ROW,
            [["lang", "uk"], ["edit", "qty", "1 5"]],
            {"posts": [], "cell": "1", "message": "Invalid value"},
            id="simple-uk-space",
        ),
        pytest.param(
            "html",
            "cell",
            "/save/{id}",
            _ROW,
            [["lang", "uk_UA"], ["edit", "qty", "1,5"]],
            {"posts": [], "cell": "1", "message": "Invalid value"},
            id="simple-invalid-lang-comma",
        ),
        pytest.param(
            "html",
            "cell",
            "/save/{id}",
            _ROW,
            [["lang", "en"], ["edit", "kind", ["Escape"]]],
            {"posts": [], "cell": "zz"},
            id="simple-select-unlisted-value-shown",
        ),
        pytest.param(
            "html",
            "cell",
            "/save/{id}",
            _ROW,
            [["lang", "en"], ["edit", "kind", ["ArrowDown"]], ["answer", 0, 200]],
            {"posts": [["7", {"kind": "a"}]], "cell": "Alpha"},
            id="simple-select-unlisted-pick",
        ),
        pytest.param(
            "html",
            "cell",
            "/save/{id}",
            _ROW,
            [
                ["edit", "qty", "5"],
                ["answer", 0, 200, {"row": {"kind": "q"}}],
                ["edit", "kind", ["Escape"]],
            ],
            {"posts": [["7", {"qty": 5}]], "cell": "q"},
            id="simple-select-unlisted-answer",
        ),
        pytest.param(
            "ag_grid",
            "cell",
            "/save/{id}",
            _ROW,
            [
                ["lang", "en"],
                ["edit", "kind", ["ArrowDown", "ArrowDown", "Enter"]],
                ["answer", 0, 200],
            ],
            {"posts": [["7", {"kind": "a"}]], "cell": "Alpha", "toasts": 0},
            id="cell-select-unlisted-pick",
        ),
        pytest.param(
            "ag_grid",
            "row",
            "/save/{id}",
            _ROW,
            [["edit", "sku", "new"], ["answer", 0, 200]],
            {"posts": [["7", {"sku": "new"}]], "toasts": 0},
            id="row-other-cell-keeps-stored-one",
        ),
        pytest.param(
            "ag_grid",
            "row",
            "/save/{id}",
            _BLANK,
            [["edit", "sku", "new"], ["answer", 0, 200]],
            {"posts": [["7", {"sku": "new"}]], "toasts": 0},
            id="row-other-cell-keeps-blank-values",
        ),
        pytest.param(
            "ag_grid",
            "row",
            "/save/{id}",
            _OTHER_TYPES,
            [["edit", "sku", "new"], ["answer", 0, 200]],
            {"posts": [["7", {"sku": "new"}]], "toasts": 0},
            id="row-other-cell-keeps-other-types",
        ),
        pytest.param(
            "ag_grid",
            "cell",
            "/save/{id}",
            _ROW | {"ok": 1},
            [["edit", "ok", ["Enter"]]],
            {"posts": [], "cell": "✓", "names": ["O"], "toasts": 0},
            id="cell-checkbox-open-one",
        ),
        pytest.param(
            "ag_grid",
            "cell",
            "/save/{id}",
            _ROW | {"ok": 0},
            [["edit", "ok", ["Enter"]]],
            {"posts": [], "cell": "—", "names": ["O"], "toasts": 0},
            id="cell-checkbox-open-zero",
        ),
        pytest.param(
            "ag_grid",
            "cell",
            "/save/{id}",
            _ROW | {"ok": None},
            [["edit", "ok", ["Enter"]]],
            {"posts": [], "cell": "—", "names": ["O"], "toasts": 0},
            id="cell-checkbox-open-null",
        ),
        pytest.param(
            "ag_grid",
            "cell",
            "/save/{id}",
            _ROW | {"ok": "0"},
            [["edit", "ok", ["Enter"]]],
            {"posts": [], "cell": "—", "names": ["O"], "toasts": 0},
            id="cell-checkbox-open-text-zero",
        ),
        pytest.param(
            "ag_grid",
            "cell",
            "/save/{id}",
            _ROW | {"ok": "false"},
            [["edit", "ok", ["Enter"]]],
            {"posts": [], "cell": "—", "names": ["O"], "toasts": 0},
            id="cell-checkbox-open-text-false",
        ),
        pytest.param(
            "ag_grid",
            "cell",
            "/save/{id}",
            _ROW,
            [["edit", "ok", [" ", "Enter"]], ["answer", 0, 200]],
            {"posts": [["7", {"ok": False}]], "cell": "—", "toasts": 0},
            id="cell-checkbox-untick",
        ),
        pytest.param(
            "ag_grid",
            "cell",
            "/save/{id}",
            _ROW,
            [["edit", "ok", ["Escape", "Delete"]], ["answer", 0, 200]],
            {"posts": [["7", {"ok": False}]], "cell": "—", "toasts": 0},
            id="cell-checkbox-delete-key",
        ),
        pytest.param(
            "ag_grid",
            "cell",
            "/save/{id}",
            _ROW,
            [["edit", "sku", ["Escape"]]],
            {"posts": [], "cell": "A", "names": ["S"], "toasts": 0},
            id="cell-editor-name-sku",
        ),
        pytest.param(
            "ag_grid",
            "cell",
            "/save/{id}",
            _ROW,
            [["edit", "qty", ["Escape"]]],
            {"posts": [], "cell": "1", "names": ["Q"], "toasts": 0},
            id="cell-editor-name-qty",
        ),
        pytest.param(
            "ag_grid",
            "cell",
            "/save/{id}",
            _ROW,
            [["edit", "day", ["Escape"]]],
            {"posts": [], "cell": "2026-03-01", "names": ["D"], "toasts": 0},
            id="cell-editor-name-day",
        ),
        pytest.param(
            "ag_grid",
            "cell",
            "/save/{id}",
            _ROW,
            [["edit", "code", ["Escape"]]],
            {"posts": [], "cell": "ab", "names": ["C"], "toasts": 0},
            id="cell-editor-name-code",
        ),
        pytest.param(
            "ag_grid",
            "cell",
            "/save/{id}",
            _ROW,
            [["edit", "kind", ["Escape"]]],
            {"posts": [], "cell": "zz", "names": ["K"], "toasts": 0},
            id="cell-editor-name-kind",
        ),
        pytest.param(
            "ag_grid",
            "cell",
            "/save/{id}",
            _ROW,
            [["edit", "qty", "1e-400"]],
            {"posts": [], "cell": "1", "toasts": 1},
            id="cell-number-underflow",
        ),
        pytest.param(
            "html",
            "cell",
            "/save/{id}",
            _ROW,
            [["edit", "sku", "new"], ["answer", 0, 200]],
            {"posts": [["7", {"sku": "new"}]]},
            id="simple-other-cell-keeps-stored-one",
        ),
        pytest.param(
            "html",
            "cell",
            "/save/{id}",
            _BLANK,
            [["edit", "sku", "new"], ["answer", 0, 200]],
            {"posts": [["7", {"sku": "new"}]]},
            id="simple-other-cell-keeps-blank-values",
        ),
        pytest.param(
            "html",
            "cell",
            "/save/{id}",
            _OTHER_TYPES,
            [["edit", "sku", "new"], ["answer", 0, 200]],
            {"posts": [["7", {"sku": "new"}]]},
            id="simple-other-cell-keeps-other-types",
        ),
        pytest.param(
            "html",
            "cell",
            "/save/{id}",
            _ROW | {"ok": 1},
            [["edit", "ok", ["Escape"]]],
            {"posts": [], "cell": "✓", "names": ["O"]},
            id="simple-checkbox-open-one",
        ),
        pytest.param(
            "html",
            "cell",
            "/save/{id}",
            _ROW | {"ok": 0},
            [["edit", "ok", ["Escape"]]],
            {"posts": [], "cell": "—", "names": ["O"]},
            id="simple-checkbox-open-zero",
        ),
        pytest.param(
            "html",
            "cell",
            "/save/{id}",
            _ROW | {"ok": None},
            [["edit", "ok", ["Escape"]]],
            {"posts": [], "cell": "—", "names": ["O"]},
            id="simple-checkbox-open-null",
        ),
        pytest.param(
            "html",
            "cell",
            "/save/{id}",
            _ROW | {"ok": "0"},
            [["edit", "ok", ["Escape"]]],
            {"posts": [], "cell": "—", "names": ["O"]},
            id="simple-checkbox-open-text-zero",
        ),
        pytest.param(
            "html",
            "cell",
            "/save/{id}",
            _ROW | {"ok": "false"},
            [["edit", "ok", ["Escape"]]],
            {"posts": [], "cell": "—", "names": ["O"]},
            id="simple-checkbox-open-text-false",
        ),
        pytest.param(
            "html",
            "cell",
            "/save/{id}",
            _ROW,
            [["edit", "ok", [" ", "Enter"]], ["answer", 0, 200]],
            {"posts": [["7", {"ok": False}]], "cell": "—"},
            id="simple-checkbox-untick",
        ),
        pytest.param(
            "html",
            "cell",
            "/save/{id}",
            _ROW,
            [["edit", "sku", ["Escape"]]],
            {"posts": [], "cell": "A", "names": ["S"]},
            id="simple-editor-name-sku",
        ),
        pytest.param(
            "html",
            "cell",
            "/save/{id}",
            _ROW,
            [["edit", "qty", ["Escape"]]],
            {"posts": [], "cell": "1", "names": ["Q"]},
            id="simple-editor-name-qty",
        ),
        pytest.param(
            "html",
            "cell",
            "/save/{id}",
            _ROW,
            [["edit", "day", ["Escape"]]],
            {"posts": [], "cell": "2026-03-01", "names": ["D"]},
            id="simple-editor-name-day",
        ),
        pytest.param(
            "html",
            "cell",
            "/save/{id}",
            _ROW,
            [["edit", "code", ["Escape"]]],
            {"posts": [], "cell": "ab", "names": ["C"]},
            id="simple-editor-name-code",
        ),
        pytest.param(
            "html",
            "cell",
            "/save/{id}",
            _ROW,
            [["edit", "kind", ["Escape"]]],
            {"posts": [], "cell": "zz", "names": ["K"]},
            id="simple-editor-name-kind",
        ),
        pytest.param(
            "html",
            "cell",
            "/save/{id}",
            _ROW,
            [["edit", "kind", ["Escape"]]],
            {"posts": [], "loaded": ["zz", "✓"], "cell": "zz"},
            id="simple-select-unlisted-on-load",
        ),
        pytest.param(
            "html",
            "cell",
            "/save/{id}",
            _ROW,
            [["edit", "qty", "1e-400"]],
            {"posts": [], "cell": "1", "message": "Invalid value"},
            id="simple-number-underflow",
        ),
        pytest.param(
            "html",
            "cell",
            "/save/{id}",
            _ROW,
            [
                ["edit", "qty", "5"],
                ["answer", 0, 200, {"row": {"ok": "0"}}],
                ["edit", "ok", ["Escape"]],
            ],
            {"posts": [["7", {"qty": 5}]], "cell": "—"},
            id="simple-checkbox-answer-text-zero",
        ),
    ],
)
def test_table_edit_commits_settle_once(
    tmp_path: Path,
    backend: str,
    mode: str,
    endpoint: str,
    row: dict[str, JsonValue],
    steps: list[list[JsonValue]],
    expected: dict[str, object],
) -> None:
    chromium = require_chromium()
    block: dict[str, JsonValue] = {
        "id": "t",
        "type": "table",
        "backend": "ag_grid" if backend == "ag_grid" else "simple",
        "columns": _EDIT_COLUMNS,
        "edit": {"mode": mode, "commit_endpoint": endpoint},
    }
    if backend == "ag_grid":
        block["datasource"] = {"endpoint": "/rows", "row_id": "id"}
    wire = spec_from_wire(
        {
            "id": "p",
            "blocks": [block],
            "layout": {"root": {"id": "root", "blocks": ["t"]}},
        }
    )
    assert wire.spec is not None, wire.diagnostics
    body = render_grid_view_spec(
        wire.spec,
        [] if backend == "ag_grid" else [row],
        host=InMemoryHost(),
        backend="html",
    )

    static = Path(__file__).resolve().parents[1] / "src/grid_view_spec/static/grid_view_spec"
    scripts = ["vendor/ag-grid-community.min.js", "gridviewspec.js", "gridviewspec-ag-grid.js"]
    tags = "".join(f'<script src="{(static / name).as_uri()}"></script>' for name in scripts)
    names = f"const BACKEND = {json.dumps(backend)}, ROW = {json.dumps(row)};"
    page = tmp_path / "table-edit.html"
    lang = next((step[1] for step in steps if step[0] == "lang"), "en")
    page.write_text(
        f'<!doctype html><html lang="{lang}"><head><meta charset="utf-8">'
        f'<link rel="stylesheet" href="{(static / "gridviewspec.css").as_uri()}"></head>'
        f'<body>{body}{tags}<pre id="result"></pre>'
        f"<script>{names} const STEPS = {json.dumps(steps)};{_EDIT_SCRIPT}</script></body></html>",
        encoding="utf-8",
    )
    opened: list[JsonValue] = []
    with chromium_session(chromium, page, tmp_path) as browser:
        browser.evaluate("table.ready()")
        for step in (step for step in steps if step[0] != "lang"):
            if step[0] == "answer":
                browser.evaluate(f"table.answer(...{json.dumps(step[1:])})")
                continue
            is_open = browser.evaluate(f"table.open({json.dumps(step[1])})")
            opened.append(is_open)
            keys = step[2]
            if is_open:
                for key in keys if isinstance(keys, list) else [*str(keys), "Enter"]:
                    browser.press(str(key))
            browser.evaluate("new Promise(done => setTimeout(done, 300))")
        state = browser.evaluate("table.state()")
    assert isinstance(state, dict)
    state["opened"] = opened
    if backend == "ag_grid":
        assert state["markup"] == [_MARKUP, True]
    assert {key: state[key] for key in expected} == expected
