---
id: GV-307
title: One owner for search, totals, and formats
doc_type: contract
status: planned
owners:
- src/grid_view_spec/
- frontend/
- schema/
- tests/
- demo/
- docs/
- README.md
- .agents/skills/
invariants:
- 'INV-SERVER-OWNS-DATA-LOGIC: Only Python decides which rows match, how they are sorted, what a KPI or chart value is, and how a value is formatted. The browser sends the state of the controls and shows the answer.'
- 'INV-ONE-QUERY-PLAN: One parser turns a query and the column types of the spec into one plan. The row filter and the Django filter only execute that plan; neither reads query text.'
- 'INV-NO-MIRROR: No rule, constant, or type is written by hand in Python and in TypeScript. The browser gets it from the server configuration or from generated types.'
acceptance_criteria:
- 'AC-1: GIVEN a simple or AG Grid table on a Django or an ASGI host, WHEN a user searches, filters, or sorts, THEN rows, KPIs, charts, and an export of that state agree.'
- 'AC-2: GIVEN negative numbers and numbers with thousands separators, WHEN a comparison or a range is used, THEN the sign and the full value count.'
- 'AC-3: GIVEN a filter over a to-many relation, WHEN rows or facet counts are read, THEN each row appears and counts once.'
- 'AC-4: GIVEN a table that is read page by page, WHEN no sort or an equal sort value is used, THEN no row is missing or repeated.'
- 'AC-5: GIVEN fast typing, WHEN answers arrive in another order than the requests, THEN the page shows the answer to the last query and the input keeps its focus and text.'
- 'AC-7: GIVEN several tables on one page, WHEN one is filtered, THEN only that table and the KPIs and charts bound to it change.'
- 'AC-8: GIVEN one cell text, WHEN it is shown, sorted, summed, searched, charted, and exported, THEN each of them reads the same number.'
- 'AC-6: GIVEN the source tree, WHEN it is searched for the removed browser modules, THEN no query parser, row matcher, chart or KPI calculation, or value formatter is left in TypeScript.'
depends_on:
- GV-301
- GV-305
- GV-306
---

# One owner for search, totals, and formats

## Outcome and purpose

The same decisions are made in several places: in Python and again in TypeScript, in the core and again in
the Django backend, and in more than one TypeScript module. Eight example files in `tests/fixtures/` compare
some of the copies, and the copies still differ. After this milestone each decision has one owner, and the
others use its interface.

## Proof that the copies differ

The same cell text, read by the present functions:

| Text | Shown | KPI | Chart | Sort and totals in the browser | Search in Python | Search in the browser |
|---|---|---|---|---|---|---|
| `1 234,56` | 1234.56 | 1234.56 | 1234.56 | 123456 | 1234.56 | 1234.56 |
| `1,234.56` | 1234.56 | none | none | 1234.56 | none | 1.234 |
| `-50` | -50 | -50 | -50 | -50 | 50 | 50 |

## Copies in the present code

Python and TypeScript:

| Logic | Owner | What goes away |
|---|---|---|
| Query syntax, profiles, column scope | the query plan in `search/` | `search/contract.ts`, `smart-query.ts`, `column-scope.ts`, `query-commit.ts` |
| Matching of rows and cells | `search/` | `search/term-match.ts`, `match.ts`, `filter-engine.ts`, `row-haystack.ts` |
| Sorting of rows | new in `search/`: Python has no row sort today | the sort in `simple-table.ts` |
| Section and footer totals, counters | `render/bind.py` | the sums in `simple-table.ts`, with their fixed `₴` |
| Chart values | `render/charts_bind.py` | `resolve-chart.ts`, `grid-adapter.ts` |
| KPI values, texts, and tones | `render/bind.py` | `kpi.ts` calculations |
| Reading a number from text | one function in `types/` | three more in Python, six in TypeScript; the check of an edited number stays in the browser as input help |
| Dates, numbers, currency, badges in cells | `types/formatters.py`, `date_time_formatter.py` | `renderers/date-time.ts` and the format code in `renderers/builtins.ts` |
| Syntax tips | `search/syntax_tips.py` | `syntax-tips.ts` |
| Shapes of data that Python sends | Python types, generated | hand-written `chart-bind.ts`, `kpi-bind.ts`, and the config types in `table-ag-grid.ts` |
| Lazy gallery items | `gallery.html` | the item HTML in `gallery.ts` |

Python only:

| Logic | Owner | What goes away |
|---|---|---|
| Query text to database conditions | the query plan and one Django compiler | `build_expr_q`, `apply_simple_queryset_search`, the parser in `queryset_search.py` |
| Empty cell | `search/` | `empty_field_q`, which does not know `—`, `–`, and `[]` |
| Columns of an export | `export/columns.py` | the copies in `types/ag_grid.py` and `backends/django/ag_grid/export.py` |
| Chart colors | `types/chart_server.py` | `types/chart_palette.py` and the colors in `export/static_charts.py` |
| Adding a query to an address | `hosts/` | `_append_query` in `render/action_urls.py` |
| Policy type, block names, area search | `types/`, `validate/`, `render/` | their copies in `mcp/` |

TypeScript only:

| Logic | Owner | What goes away |
|---|---|---|
| Check of presets and JSON values | `column-settings/page-state.ts`, `page-state/page-state.ts` | the copies in `install.ts`, `table-ag-grid.ts`, `column-settings/page-state.ts` |
| Column width of a simple table | `simple-table-column-resize.ts` | the copy in `dom-table-adapter.ts` |
| Order of several sort columns | one helper | the copy in `grid-view/ag-grid.ts` |
| Clear button and filter addresses | `actions.ts` | the copies in `simple-table.ts` and `ag-grid/host.ts` |
| Moving and pinning columns | `column-settings/host.ts` | the copy in `drawer-settings.ts` |
| Column filter panel | `column-filters.ts` | its HTML in `table.html` and the old text input |
| Start of a page | `runtime/boot.ts` | `grid-view/init.ts` and `ag-grid-cdn.ts` |

These look alike and stay as they are:

- `link_url.py` checks specs, and `link-url.ts` guards data that arrives later: a security border on each side.
- The colors of the light and dark chart themes in `charts.ts` are presentation.
- The three `page-state.ts` modules are layers: storage, column settings, AG Grid.
- Editing in a simple table and in AG Grid shares one commit function already.
- `XlsxWriter` and `openpyxl` are two engines behind one interface.

## Defects that this removes

Confirmed on SQLite.

| Query or place | Result now | Correct |
|---|---|---|
| `<0` on the value `-50` | no match, and `>0` matches | match |
| `>1000` on the value `1,234.56` | no match; the browser reads 1.234 | match |
| AG Grid filter `>100` without the `numeric` flag of the client | text search, no rows | number comparison |
| AG Grid filter with `match: any_token` | exact comparison | any token |
| Second sort column in AG Grid | ignored | used |
| AG Grid page without a sort | no order | stable order |
| Filter over a to-many relation | the row appears twice, the facet counts it twice | once |
| Facets of a sorted queryset | the database groups by the sort column too | one group for each value |
| `%%`, `,,`, `-""` | rows in the database that Python does not select | the same rows |
| AG Grid expression `a,b` on Django | searches the text `a,b` | `a` or `b`, as in the toolbar |
| Filter "empty" on a cell with `—` on Django | not empty | empty |
| Cyrillic text in quotes or with `%` on SQLite | upper and lower case differ | documented limit of SQLite, or the same rows |

## What changes for users and projects

- A search waits for the server. One data address answers for one grid: the state of the query, the rows, the
  totals, and the bound KPIs and charts. AG Grid gets rows as JSON with finished texts; a simple table gets
  its body, footer, and pagination as HTML from the same templates as the page.
- The page route answers this data request itself, so a project needs no second route. The input, column
  widths, and panels are not replaced.
- A saved HTML file without a server shows its rows, and has no search, filter, or sort controls.
- KPIs and charts name their table. Without a name they use the only table of the page; with several tables
  the name is required.
- `GridViewSearch.backend`, the filter scope, and other choices between browser and server go away when
  only one value is left.

## Scope boundaries

- The query syntax does not change.
- The browser keeps what is only presentation: open and closed panels, drag and drop, column widths and
  visibility, focus, and the drawing of charts from finished values.

## Tasks in this milestone

### task: one-query-plan

Edge cases:

- `2024-05-03` and `10-20` -> the hyphen between digits is no minus sign
- `1.234,56`, `1 234,56`, `1,234.56`, `1.234` -> one written rule for separators
- a value with the Unicode minus sign -> negative
- an unfinished query such as `>` -> the plan says that it is incomplete
- an unknown sort column -> the stable order still applies
- a filter without a to-many relation -> no extra DISTINCT

```yaml
task_ref: one-query-plan
target: |
  Parse a query once into a typed plan with filters and sort, read numbers and empty cells in one place, and make the row filter and the Django compiler only execute the plan.
scope:
- src/grid_view_spec/search/**
- src/grid_view_spec/types/**
- src/grid_view_spec/export/**
- src/grid_view_spec/render/**
- src/grid_view_spec/backends/django/**
- tests/**
- docs/filtering/**
- docs/export/**
depends_on: []
```

### task: one-data-answer

Edge cases:

- the page needs a guard -> the data request passes the same guard and the same page function
- several tables, and a KPI without a table name -> validation names the missing field
- a page without HTMX -> the data request still works
- AG Grid with rows in the spec instead of a data address -> the package answers from these rows

```yaml
task_ref: one-data-answer
target: |
  Answer rows, totals, KPIs, charts, facets, and finished cell texts for one grid from one Python function on every host.
scope:
- src/grid_view_spec/**
- schema/**
- tests/**
- docs/integration/**
- docs/tables/**
- docs/visualization/**
depends_on:
- one-query-plan
```

### task: browser-shows-server-results

Edge cases:

- an answer arrives after a newer one -> it is dropped
- the server does not answer -> the old rows stay, an error is shown, and the input keeps its text
- an incomplete query -> the rows stay
- an edited cell -> its text and the totals come from the server answer
- a saved preset with a sort and a filter -> one request, not three

```yaml
task_ref: browser-shows-server-results
target: |
  Make both table types send their state and show the answer, and delete the TypeScript copies with their fixtures and options.
scope:
- src/grid_view_spec/**
- frontend/src/**
- frontend/scripts/**
- frontend/styles/**
- tests/**
- demo/**
- docs/**
- README.md
- .agents/skills/**
depends_on:
- one-data-answer
```

### task: one-owner-inside-each-language

Edge cases:

- a preset with the key `__proto__` -> refused on every path
- a table with a column width in percent -> read and saved the same way everywhere
- a hidden column that the user made visible -> it is in the export

```yaml
task_ref: one-owner-inside-each-language
target: |
  Remove the remaining Python-only and TypeScript-only copies from the tables above.
scope:
- src/grid_view_spec/**
- frontend/src/**
- frontend/scripts/**
- tests/**
- docs/**
depends_on:
- browser-shows-server-results
```
