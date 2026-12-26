---
id: GV-308
title: One owner for KPIs, charts, filter lists, and the last copies
doc_type: contract
status: planned
owners:
- src/grid_view_spec/
- frontend/
- schema/
- scripts/ci-gate.sh
- .github/workflows/ci.yml
- .pre-commit-config.yaml
- tests/
- demo/
- docs/
- website/templates/index.html
- README.md
- CHANGELOG.md
- .agents/skills/
- .acdd/lint/allow.yaml
invariants:
- 'INV-SERVER-OWNS-DATA-LOGIC: Only Python decides what a KPI or chart value is, which options a filter shows, and how often each one occurs. The browser sends the state of the controls and shows the answer.'
- 'INV-NO-MIRROR: No rule, constant, or type is written by hand in Python and in TypeScript. The browser gets it from the server or from generated types.'
- 'INV-ONE-OWNER: Inside one language, too, each rule has one function, and the others call it.'
acceptance_criteria:
- 'AC-1: GIVEN a table with bound KPIs and charts on a Django or an ASGI host, WHEN a user searches or filters, THEN their values are those of all matching rows and agree with an export of that state.'
- 'AC-2: GIVEN several tables on one page, WHEN one is filtered, THEN only that table and the KPIs and charts bound to it change.'
- 'AC-3: GIVEN more matching rows than the row limit, WHEN a bound KPI or chart is shown, THEN it says that there are too many rows and shows no partial number.'
- 'AC-4: GIVEN one cell text, WHEN a chart or a KPI uses it, THEN it is the number that the table shows, sorts, sums, and exports.'
- 'AC-5: GIVEN the public browser interface, WHEN a project looks for a chart or KPI calculation, THEN there is none, and a review finds none in the source.'
- 'AC-6: GIVEN a filter bar with counts, WHEN a filter changes, THEN the counts and options come from the data answer, and selection, open panels, scroll position, and focus stay.'
- 'AC-7: GIVEN a spec with an option that this milestone removes, WHEN the JSON schema or a Python constructor reads it, THEN it is refused; a stored spec still loads through decode_spec, and the option has no effect.'
- 'AC-8: GIVEN a column that the spec hides and the user has made visible, WHEN the table is exported, THEN the column is in the file; a column that is not exportable never is.'
- 'AC-9: GIVEN a preset with the key __proto__, WHEN it comes from storage, the server, or an import, THEN it is refused on every path.'
depends_on:
- GV-307
---

# One owner for KPIs, charts, filter lists, and the last copies

## Outcome and purpose

GV-307 moves rows, totals, and cell texts to one owner on the server. This milestone does the same for KPIs, charts, and filter
lists, removes the options that chose between browser and server, and deletes the copies that are left inside each
language. AC-1 to AC-5 are the second half of what GV-307 first promised in one milestone. Both go into release 2.3.

Estimated net lines: Python about -180, TypeScript about -1580, without generated files.

## Copies that go away

| Logic | Owner | What goes away |
|---|---|---|
| Chart values | `render/charts_bind.py` | `resolve-chart.ts`, `grid-adapter.ts` |
| KPI values, texts, and tones | `render/bind.py` | the calculations in `kpi.ts`, `format.ts` |
| Filter options and counts | the filter template and the data answer | about 560 lines in `filter-bar.ts` that compare old and new markup |
| Ways to refresh a filtered table | the data answer | page fragments, a facet address, a reload of the spec by HTMX, a filter in the browser |
| Columns of an export | `export/columns.py` | `types/ag_grid.py`, `backends/django/ag_grid/export.py` |
| Chart colors | `types/chart_server.py` | `types/chart_palette.py` and the colors in `export/static_charts.py` |
| Adding a query to an address | `append_query` in `types/host.py` | `_append_query` in `render/action_urls.py` |
| Policy type | `GridViewPolicy` in `types/result.py` | `GridViewMcpPolicy`, which repeats its eight fields |
| Names of blocks and areas, search for an area | `types/`, `validate/` | `BLOCKS` and `AREA_TYPES` in `mcp/catalog.py`, `_BLOCK_TYPE_NAMES` and `_area_blocks` in `mcp/a2ui.py` |
| Search tips | `search/syntax_tips.py` | `search/syntax-tips.ts` |
| Shapes of data that Python sends | Python types, generated | `chart-bind.ts`, `kpi-bind.ts`, the config types in `table-ag-grid.ts` |
| Lazy gallery items | `gallery.html` | the item HTML in `gallery.ts` |
| Check of presets and JSON values | `column-settings/page-state.ts`, `page-state/page-state.ts` | the copies in `install.ts`, `table-ag-grid.ts`, `column-settings/page-state.ts` |
| Column width of a simple table | `simple-table-column-resize.ts` | the copy in `dom-table-adapter.ts` |
| Clear button and filter addresses | `actions.ts` | the copies in `simple-table.ts` and `ag-grid/host.ts` |
| Moving and pinning columns | `column-settings/host.ts` | the copy in `drawer-settings.ts` |
| Column filter panel | `column-filters.ts` | its HTML in `table.html` and the old text input |
| Start of a page | `runtime/boot.ts` | `grid-view/init.ts`; `ag-grid-cdn.ts` is already gone since GV-305 |

These look alike and stay as they are:

- The colors of the light and dark chart themes in `charts.ts` are presentation.
- The three `page-state.ts` modules are layers: storage, column settings, AG Grid.
- Editing in a simple table and in AG Grid shares one commit function already.
- `XlsxWriter` and `openpyxl` are two engines behind one interface.

## What changes for users and projects

- `GridViewKpi.table` and `GridViewCharts.table` name the table. Without a name they use the only table of the page; with several
  tables the name is required. A KPI with its own value and a chart with its own data are not bound.
- Bound values are read over all matching rows, up to the row limit of GV-307, and only for the first block of an AG Grid table.
- The data answer has, for each filter with counts, its option list as HTML from the filter template. Only this list is replaced.
- A gallery address returns HTML of the gallery template instead of JSON.

These spec fields go away, without a replacement in the spec:

| Type | Fields |
|---|---|
| `GridViewSearch` | `backend` |
| `GridViewFilter` | `scope` |
| `GridViewFilters` | `fragment_endpoint`, `facets_endpoint`, `facets_refresh_mode`, `facet_params` |
| `GridViewTablePagination` | `mode`, `fragment_endpoint`, `fragment_target`, `fragment_swap`, `page_endpoint` |

These public names go away:

- Python: `render_filter_bar_oob`, `AgGridPageSpec`, `AgGridColumnSpec`, `resolve_export_columns`, `parse_active_col_ids`,
  `CHART_PALETTE`, `chart_palette_color`, `GridViewMcpPolicy`. `render_block_fragment` stays for lazy blocks.
- Browser: `GridView.Kpi`, `GridAdapter`, `staticRowsAdapter`, `createAgGridAdapter`, `resolveKpis`, `bindGridKpis`, `bindGridFilteredCharts`.
  `refreshChartWrap` takes a finished chart, not raw rows. `init` stays as a name for `boot`.

## Consumers

Lines are those of the present main branches.

| Consumer | Place | What changes |
|---|---|---|
| nszu, paths under `src/dashboard/` | `departments/departments_list.py:208`, `departments/department_detail.py:482`, `analytics/packages/packages_page.py:311`, `ai/chat_spec.py:235, 312` | name the table where a page has several |
| nszu | `src/static/js/cm-interactive-charts.js:51, 96` | filters and sorts raw rows itself. Its panel becomes a table that is bound to the chart, and the file goes away. This is the largest change outside the package |
| nszu | the ten pages with `backend="server"` in the table of GV-307, `supply/supply_page.py:100`, `medical_records/medical_records_page.py:58` | remove the argument |
| nszu | `shared/column_filters.py:21`, `departments/department_detail.py:230` | remove `scope`; the package applies the filter to a list, and the page applies it when it gives a `RowPage` |
| nszu | `departments/doctor_modal.py:455`, `alarms/alarms_page.py:621`, `alarms/views.py:27`, `departments/views.py:90, 96` | the fragment address and the fragment views go away |
| nszu | `facets=True` in `medical_records_page.py:81`, `departments_ref_page.py:134`, `doctor_detail.py:475`, `packages_page.py:265` | nothing |
| nszu | `src/static/js/chat.js:232-233`, `dashboard.js:33-34` | nothing: `init` and `boot` stay |
| commerce, paths under `src/contextunity/commerce/pim/` | `grid/toolbar.py:31`, `grid/brand_products_table.py:54`, `views/matcher_page_data.py:54`, `views/stock_page_data.py:222`, `views/products/page_data.py:216` | remove `backend`; the table keeps its own |
| commerce | `grid/filters.py:259-263, 438-439` | the facet options go away |
| commerce | `views/products/page_data.py:238, 314` | the drawer fragment and `/products/filters-fragment/` go away; the products page answers and must stay cheap without its grid. The search box in the page header stays a render of one block |
| commerce | `pim-assistant-navigation.js:348-349, 442`, `stock-cart-island.js:21-23, 411`, `matcher-grid.js:681`, `pim-browser-state.js:135` | nothing: these functions and the event stay |
| Forge, `services/forge/src/contextunity/forge/dashboard/` | `pages/specs.py:535` | remove `backend` |
| demo | `backend`: `simple_table.py:112`, `example_dashboard.py:200`, `product_catalog.py:103`, `element_specs.py:367, 553, 651`, `ag_grid.py:139`, `collections.py:161`; `scope`: `product_catalog.py:122, 130`, `element_specs.py:265, 664, 672, 680`; fragments: `filter_lab.py:128`, `simple_table.py:153`, `example_dashboard.py:383` | removed, with their fragment views |
| demo | KPIs and charts in `element_specs.py`, `home.py`, `composition.py`, `example_dashboard.py`; the gallery at `element_specs.py:522` | name the table where a page has several; HTML for a lazy gallery |
| MCP server | `mcp/fixtures.py:192, 505, 523`, `mcp/catalog.py`, `mcp/a2ui.py` | the new fields and none of the old |
| Website | `website/templates/index.html` | the code example with `backend` |
| traverse-pim, pegasus, contextunity-erp | none | call nothing that changes |

## Protected files

`bound-values` needs the approval of the owner for `frontend/package.json`. It deletes the scripts in lines 20 and 21,
`build:chart-conformance` and `test:chart-conformance`, and the comma at the end of line 19. Nothing else in the file changes, and
`package-lock.json` stays. In the same task go `scripts/ci-gate.sh:18`, `.github/workflows/ci.yml:80`, and the hook
`frontend-chart-conformance` in `.pre-commit-config.yaml:67`. The names in `asset-manifest.json` and the `exports` do not change.

`.acdd/lint/allow.yaml` is written only after the owner approves it: entries of deleted code go, and line numbers of changed files move.

## Scope boundaries

- No aggregate in the database: a KPI, a chart, and a total use the same Python code as the table.
- The behavior of the filter drawer, of saved searches, and of stored presets does not change.
- `buildFilterUrl`, `FilterBar.applyFilterValues`, `FilterBar.selectedFilterValues`, and the event `cm-filter-change` stay.
- The tasks run one after another. All change `tests/`, the documentation, and `docs/llm/`, and the last two would both change
  `render/` and the maintainer document.

## Tasks in this milestone

### task: bound-values

Edge cases:

- several tables, and a KPI without a table name -> validation names the missing field; an unknown name -> the known ids
- a `RowPage` with fewer rows than its total and a bound block -> an error that names the table, never a sum over one page
- no matching rows -> a count of 0, a dash for other values, and an empty chart
- a chart on a hidden tab -> it is drawn with the new values when it is shown
- the examples in `chart_resolve` -> Python reads them for the first time, and then the file belongs to Python only

```yaml
task_ref: bound-values
target: |
  Bind KPIs and charts to a named table, send their finished values in the data answer, and delete the calculations of the browser.
scope:
- src/grid_view_spec/**
- schema/**
- frontend/src/**
- frontend/scripts/**
- frontend/styles/**
- frontend/package.json
- scripts/ci-gate.sh
- .github/workflows/ci.yml
- .pre-commit-config.yaml
- tests/**
- demo/**
- docs/**
- README.md
- CHANGELOG.md
- .agents/skills/**
- .acdd/lint/allow.yaml
depends_on: []
```

### task: filter-bar-answer

Edge cases:

- a selected option without rows -> it stays in the list with the count 0
- text typed into the search box of an option list while an answer arrives -> text and focus stay
- a filter that is no column of a list -> an error that names the filter
- a page without HTMX -> the same behavior
- a removed field in stored JSON -> the spec still loads, and the field has no effect

```yaml
task_ref: filter-bar-answer
target: |
  Refresh filter options by the data answer, and remove the other ways to refresh together with the options that chose them.
scope:
- src/grid_view_spec/**
- schema/**
- frontend/src/**
- frontend/scripts/**
- frontend/styles/**
- tests/**
- demo/**
- docs/**
- website/templates/index.html
- README.md
- CHANGELOG.md
- .agents/skills/**
- .acdd/lint/allow.yaml
depends_on:
- bound-values
```

### task: python-copies

Edge cases:

- a hidden column that the user made visible -> it is in the export, in the order of the browser
- `exportable=False` named in the address -> not in the export
- more series than colors -> the colors repeat, the same in the browser and in a PDF
- an address with a fragment part -> the query stands before it

```yaml
task_ref: python-copies
target: |
  Keep one owner for export columns, chart colors, query addresses, and the names that the MCP server repeats.
scope:
- src/grid_view_spec/types/**
- src/grid_view_spec/export/**
- src/grid_view_spec/render/**
- src/grid_view_spec/validate/**
- src/grid_view_spec/backends/django/**
- src/grid_view_spec/mcp/**
- tests/**
- demo/**
- docs/**
- CHANGELOG.md
- .agents/skills/**
- .acdd/lint/allow.yaml
depends_on:
- filter-bar-answer
```

### task: typescript-copies

Edge cases:

- a preset with the key `__proto__` -> refused on every path
- a table with a column width in percent -> read and saved the same way everywhere
- the clear button -> search, column filters, and address are empty after one request
- a stored preset of an older release -> still read
- a gallery address that answers with an error -> an empty gallery and a reported error

```yaml
task_ref: typescript-copies
target: |
  Keep one owner for each rule of the browser, generate the shapes that Python sends, and take tips and gallery items from the server.
scope:
- src/grid_view_spec/**
- schema/**
- frontend/src/**
- frontend/scripts/**
- frontend/styles/**
- tests/**
- demo/**
- docs/**
- README.md
- CHANGELOG.md
- .agents/skills/**
- .acdd/lint/allow.yaml
depends_on:
- python-copies
```
