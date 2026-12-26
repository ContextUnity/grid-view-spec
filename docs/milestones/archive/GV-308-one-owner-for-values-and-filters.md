---
id: GV-308
title: Remaining AG Grid defects and copies inside one language
doc_type: contract
status: completed
owners:
- src/grid_view_spec/
- frontend/
- tests/
- demo/
- docs/
- CHANGELOG.md
- .acdd/lint/
invariants:
- 'INV-ONE-OWNER: Inside one language each rule has one function, and the others call it.'
acceptance_criteria:
- 'AC-1: GIVEN two AG Grid tables on one page, WHEN one is searched and the page is loaded again, THEN only that table is searched.'
- 'AC-2: GIVEN an AG Grid table with rows in the spec and no data address, WHEN the page is shown, THEN the table shows these rows.'
- 'AC-3: GIVEN an AG Grid column without a dictionary address, WHEN the user chooses a value of a whole number or a Boolean, THEN the server finds its rows.'
- 'AC-4: GIVEN a column that the spec hides and the user has made visible, WHEN the table is exported, THEN the column is in the file; a column that is not exportable never is.'
- 'AC-5: GIVEN a preset with the key __proto__, WHEN it comes from storage, the server, or an import, THEN it is refused on every path.'
depends_on:
- GV-307
---

# Remaining AG Grid defects and copies inside one language

## Outcome and purpose

Repair the AG Grid defects in their present files, and delete the copies that are left inside Python and inside TypeScript.
Tables, KPIs, charts, and filter lists work as they do now. Nothing moves between the browser and the server.

## Tasks in this milestone

### task: ag-grid-defects

Edge cases:

- one table on the page -> its address keeps `q`, `filters`, and `col_q`, so old links work
- several tables -> `<id>.q` and so on, in the page address, the clear button, exports, and the dictionary request
- rows in the spec and a data address -> the data address wins
- `45` and `45.0`, `true` and `True` -> one text for one value

```yaml
task_ref: ag-grid-defects
target: |
  Give each AG Grid table its own state in the address, show the rows of the spec, and use one text for a value in filters.
scope:
- src/grid_view_spec/**
- frontend/src/**
- tests/**
- demo/**
- docs/**
- .acdd/lint/**
depends_on: []
```

### task: python-copies

| Logic | Owner | What goes away |
|---|---|---|
| Columns of an export | `export/columns.py` | `types/ag_grid.py`, `backends/django/ag_grid/export.py` |
| Chart colors in PDF | `types/chart_server.py` | the constants in `export/static_charts.py` |
| Adding a query to an address | `append_query` in `types/host.py` | `_append_query` and `urlencode` in `render/action_urls.py` |
| Policy | `GridViewPolicy` in `types/result.py` | `GridViewMcpPolicy` |
| Names of blocks and areas | `types/` | `BLOCKS` and `AREA_TYPES` in `mcp/catalog.py`, `_BLOCK_TYPE_NAMES` in `mcp/a2ui.py` |

```yaml
task_ref: python-copies
target: |
  Keep one owner for export columns, chart colors, query addresses, and the names that the MCP server repeats.
scope:
- src/grid_view_spec/**
- tests/**
- demo/**
- docs/**
- .acdd/lint/**
depends_on:
- ag-grid-defects
```

### task: typescript-copies

| Logic | Owner | What goes away |
|---|---|---|
| Check of stored column presets | `column-settings/page-state.ts` | the checks in `install.ts` and `table-ag-grid.ts` |
| Column width of a simple table | `simple-table-column-resize.ts` | the copy in `dom-table-adapter.ts` |
| Clear button | `actions.ts` | the copies in `simple-table.ts` and `ag-grid/host.ts` |

```yaml
task_ref: typescript-copies
target: |
  Keep one owner for stored presets, column widths, and the clear button in the browser.
scope:
- frontend/src/**
- src/grid_view_spec/static/**
- tests/**
- docs/**
- .acdd/lint/**
depends_on:
- python-copies
```
