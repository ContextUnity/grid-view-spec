---
id: GV-307
title: One owner for search, sorting, totals, and cell texts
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
- CHANGELOG.md
- .agents/skills/
- .acdd/lint/allow.yaml
invariants:
- 'INV-SERVER-OWNS-DATA-LOGIC: Only Python decides which rows match, how they are sorted, what a total is, and how a value is formatted. The browser sends the state of the controls and shows the answer.'
- 'INV-ONE-QUERY-PLAN: One parser turns a query and the column types of the spec into one plan. The row filter and the Django filter only execute that plan; neither reads query text.'
- 'INV-NO-MIRROR: No rule, constant, or type is written by hand in Python and in TypeScript. The browser gets it from the server or from generated types. This milestone removes the mirrors of search, sorting, totals, and cell formats; GV-308 removes the others.'
acceptance_criteria:
- 'AC-1: GIVEN a simple or AG Grid table on a Django or an ASGI host, WHEN a user searches, filters, or sorts, THEN rows, totals, and an export of that state agree.'
- 'AC-2: GIVEN negative numbers and numbers with thousands separators, WHEN a comparison or a range is used, THEN the sign and the full value count.'
- 'AC-3: GIVEN a filter over a to-many relation, WHEN rows or facet counts are read, THEN each row appears and counts once.'
- 'AC-4: GIVEN a table that is read page by page, WHEN no sort or an equal sort value is used, THEN no row is missing or repeated.'
- 'AC-5: GIVEN fast typing, WHEN answers arrive in another order than the requests, THEN the page shows the answer to the last query and the input keeps its focus and text.'
- 'AC-6: GIVEN the public browser interface, WHEN a project looks for a query parser, a row matcher, or a cell formatter, THEN there is none, and a review finds none in the source.'
- 'AC-8: GIVEN one cell text, WHEN it is shown, sorted, summed, searched, and exported, THEN each of them reads the same number.'
- 'AC-9: GIVEN a value of the wrong type for a column, such as the text x in a set filter of a number column, WHEN a client sends it, THEN the answer is 400 and no query runs.'
- 'AC-10: GIVEN a page function with an access check, WHEN a client without access asks for the data of its table, THEN it gets the refusal of the page and no row.'
- 'AC-11: GIVEN output that no page function answers, such as a saved file, a chat message, or a view without the call, WHEN it is shown, THEN it has its rows and no search, filter, or sort control that does nothing.'
depends_on:
- GV-301
- GV-305
- GV-306
---

# One owner for search, sorting, totals, and cell texts

## Outcome and purpose

The same decisions are made in several places: in Python and again in TypeScript, in the core and again in
the Django backend. Six example files in `tests/fixtures/` were made to compare the copies, but only two of
them, `column_scope` and `kpi`, run in both languages. The copies differ. After this milestone each decision
about rows and cells has one owner, and the others use its interface. GV-308 does the same for KPIs, charts,
filter lists, and the smaller copies. Both milestones go into release 2.3.

Estimated net lines: Python about -200, TypeScript about -2050, without generated files.

## Proof that the copies differ

The same cell text, read by the present functions:

| Text | Shown | KPI | Chart | Sort and totals in the browser | Search in Python | Search in the browser |
|---|---|---|---|---|---|---|
| `1 234,56` | 1234.56 | 1234.56 | 1234.56 | 123456 | 1234.56 | 1234.56 |
| `1,234.56` | 1234.56 | none | none | 1234.56 | none | 1.234 |
| `-50` | -50 | -50 | -50 | -50 | 50 | 50 |

## Copies that go away

| Logic | Owner | What goes away |
|---|---|---|
| Query syntax, profiles, column scope | the query plan in `search/` | `search/contract.ts`, `smart-query.ts`, `column-scope.ts`, `query-commit.ts` |
| Matching of rows and cells | `search/` | `search/term-match.ts`, `match.ts`, `filter-engine.ts`, `row-haystack.ts` |
| Sorting of rows | new in `search/`: Python has no row sort today | the sort in `simple-table.ts` |
| Section and footer totals, counters | new in `render/`: Python has no such sums today | the sums in `simple-table.ts`, with their fixed `₴` |
| Reading a number from text | `types/numbers.py` | the reader in `types/formatters.py` moves there; those in `render/bind.py` and `search/term_match.py` go, and those of the browser search, sort, and formatters |
| Dates, numbers, currency, badges in cells | `types/formatters.py`, `types/date_time_formatter.py` | `renderers/date-time.ts` and the format code in `renderers/builtins.ts` |
| Query text to database conditions | the query plan and one Django compiler | `build_expr_q`, `apply_simple_queryset_search`, the parser in `queryset_search.py` |
| Empty cell | `search/` | `empty_field_q`, which does not know `—`, `–`, and `[]` |
| Order of several sort columns | one helper in the browser | the copy in `grid-view/ag-grid.ts` |

`link_url.py` checks specs and `link-url.ts` guards data that arrives later: a security border on each side.
Both stay. The number check of an edited cell stays in the browser as input help.

## Defects that this removes

Confirmed on SQLite.

| Query or place | Result now | Correct |
|---|---|---|
| `<0` on the value `-50` | no match, and `>0` matches | match |
| `>1000` on the value `1,234.56` | no match; the browser reads 1.234 | match |
| AG Grid filter `>100` without the `numeric` flag of the client | text search, no rows | number comparison |
| AG Grid filter with `match: any_token` | exact comparison | any token |
| Set filter `{"values": ["x"]}` on a number column | 500 | 400 |
| Second sort column in AG Grid | ignored | used |
| AG Grid page without a sort | no order | stable order |
| Filter over a to-many relation | the row appears twice, the facet counts it twice | once |
| Facets of a sorted queryset | the database groups by the sort column too | one group for each value |
| `%%`, `,,`, `-""` | rows in the database that Python does not select | the same rows |
| AG Grid expression `a,b` on Django | searches the text `a,b` | `a` or `b`, as in the toolbar |
| Filter "empty" on a cell with `—` on Django | not empty | empty |
| AG Grid table with rows in the spec | shows no rows | shows them |
| Cyrillic text in quotes or with `%` on SQLite | upper and lower case differ | documented limit of SQLite, or the same rows |

## Rules that this milestone writes down

- **Numbers.** Spaces between groups of three digits separate thousands. When a comma and a point are both
  present, the last one is the decimal separator. One separator alone is a decimal separator, unless it is the
  thousands separator of the locale and exactly three digits follow. So `1.234` is 1.234 in Ukrainian and 1234
  in German. The locale is that of the column, else that of the host, and never that of the visitor. An ASCII
  or Unicode minus in front counts; a hyphen between digits does not.
- **Order of text.** Blank cells are last in both directions. Equal cells keep their order. Numbers inside a
  text compare as numbers. The letters і, ї, є, and ґ have their place in the Ukrainian alphabet; the rule is a
  short table in `search/`, without a new dependency. A database sorts text by its own rules.
- **Row limit.** The package has no limit today for rows that it reads itself. `GridViewHostConfig.max_rows` and the
  Django setting `GRID_VIEW_SPEC_MAX_ROWS` set it, 1,000,000 by default (a sheet of Excel holds 1,048,576); a project may raise it or switch it off with `None`. It holds for totals and exports that the
  package reads from a queryset, not for rows that the project has already loaded. Above it, a total says that
  there are too many rows, and an export answers 400. No partial number or file is given.

## The data answer

- **Request.** A GET to the address that rendered the table, with the query of the page and one reserved
  parameter that names the table. The server writes this address into the table, so a table in a modal window
  asks the address of that window.
- **Access.** The data request runs the same page function. A login decorator, a dependency, or a tenant check of
  the page protects it, and nothing else decides. The guard of GV-306 stays on the package routes. The host contract says this.
- **Answer.** JSON with `Cache-Control: private, no-store`. A simple table gets its body, footer, and pagination as HTML from the
  templates of the page. AG Grid gets raw values in `data`, finished cells in `cells`, and `lastRow`.
- **Data.** One value for each table id. A list means all rows: the package filters, sorts, and pages them. A queryset source
  leaves this to the Django compiler. `RowPage(rows, total)` says that the project has done it. Rows in the spec count as a list.
- **Django.** A view calls `grid_view_answer(request, spec, data)` once and returns its result if there is one. The template
  tag does not change. Without the call the table has no controls, and the log has one warning that names the view.
- **ASGI.** `GridView.page` does this itself.

The input, open panels, column widths, and the header row are never replaced.

## Public names that change

| Name | Replacement |
|---|---|
| `build_expr_q`, `empty_field_q`, `apply_grid_filters`, `apply_grid_sort` | the plan and one compiler function |
| `term_q`, `format_filter_value`, `field_map` | `ColumnSource(path, labels)`: labels map the shown word to the stored value |
| `match_toolbar_query`, `match_column_filter`, `filter_rows_for_export`, `SearchProfile` | the row executor, or a list given to the package |
| `rows` of `GridView.page` and of the template tag | `data` for each table id; `more_specs` come with their data |
| `GridView.formatCurrencyParts` in the browser | parts from the Python formatter in the finished cell |
| `GridView.parseSmartQuery`, `matchColumnFilter`, `matchToolbarQuery`, `matchAgGridQuickFilter` | none |

## Consumers

Lines are those of the present main branches. nszu has uncommitted edits in `medical_records/ag_grid/queryset.py`, so its lines can move.

| Consumer | Place | What changes |
|---|---|---|
| nszu, paths under `src/dashboard/` | `medical_records/ag_grid/queryset.py:14-15, 41, 106, 146, 153-162, 187-188, 226` | plan, compiler, and labels; the two hooks are deleted |
| nszu | `medical_records/ag_grid/api.py:26`, `ag_grid/spec.py:186` | the endpoint returns the package answer |
| nszu | `medical_records/page_data.py:14-19` | an export of up to 500,000 rows fits the default, so no setting is needed |
| nszu | `shared/filters.py:62, 79`, `index/data.py:35, 41`, `doctors/doctor_detail.py:559` | the short search call keeps its form |
| nszu | `alarms/alarms_page.py:456`, `departments/departments_list.py:273`, `departments/department_detail.py:432`, `departments/doctor_modal.py:432`, `doctors/doctors_list.py:319`, `doctors/doctor_detail.py:445`, `analytics/drg_lookup_page.py:85, 129`, `analytics/drg_groups_page.py:109`, `analytics/report_summary_page.py:147`, `analytics/packages/packages_page.py:243` | the page has searched already: `RowPage`, and one call in the view |
| nszu | `supply/supply_page.py:100`; tables without a search in `analytics/tariff_page.py:80, 89`, `uploads_page.py:42`, `exclusions_grid.py:21`, `doctors_ref_page.py:23`, `departments_ref_page.py:138, 149`, `search_results_page.py:45`, `records/record_detail.py:92`, `shared/reference_spec.py:30`, `medical_records_page.py:135` | a list, and one call in the view if the columns can be sorted |
| nszu | `ai/chat_spec.py:296`, `src/static/js/chat.js:191, 230-233` | the message shows rows without controls; the script finds no search box to bind |
| nszu | `alarms/views.py:27`, `departments/views.py:90, 96` | the view answers the data request; the fragment views go away in GV-308 |
| commerce, paths under `src/contextunity/commerce/pim/` | `views/stock_query.py:11, 83, 88`, `grid/api_params.py` | plan and compiler |
| commerce | `grid_infinite_response` in `grid/api_params.py:65` and its users: `views/brands.py:145`, `brands_products_api.py:96`, `categories.py:247`, `dealers.py:248`, `prices.py:211`, `size_charts.py:142`, `stock.py:320`, `technologies.py:130`, `products/canonical_catalog.py:296, 391`, `matcher/grid_api.py:242, 418` | the answer gets finished cells |
| commerce | own answers for AG Grid: `views/matcher/catalogue_api.py:586`, `sync.py:408`, `sync_run_views.py:125`, `taxonomy_review.py:234` | the same, where the grid is a package table |
| commerce | `grid/column_payload.py:37`, `views/prices.py:233`, `views/stock.py:390` | formatter settings for the browser go away |
| commerce | `templates/pim/products/_stock_grid_hooks.html:7, 71-72`, `_after_grid_hooks.html:228-240, 294-304` | `formatCurrencyParts` goes away: the row carries finished parts. Line 7 registers no renderer at all without the function, so commerce changes in the same release |
| commerce | `static/pim/js/pim-characteristics-editor.js:401-402` | keeps its own simple text comparison |
| commerce | `views/product_statuses.py:176` | a simple table: one call in the view |
| Forge, `services/forge/src/contextunity/forge/dashboard/` | `pages/specs.py:299, 331-338, 535`, `routes.py:43, 88` | gives the list; its own filter stays only for the facet counts |
| demo | `showcases/rows.py:15-19, 40-119`, `example_dashboard.py:22, 95-110` | own search, filter, and sort code goes away |
| demo | `showcases/simple_table.py:112`, `example_dashboard.py:200`, `element_specs.py:367, 553, 651`, `product_catalog.py:103`, `ag_grid.py:139`, `collections.py:161, 210`, `editing.py:292` | lists or package answers |
| traverse-pim, pegasus, contextunity-erp | none | call nothing that changes; they get it through commerce |

## Scope boundaries

- The query syntax does not change.
- KPIs, charts, filter lists, the choice options in the spec, and the smaller copies belong to GV-308. Until then KPIs and charts
  work as today: on a simple table they read its new rows, and on AG Grid the loaded rows.
- `GridViewSearch.backend` and the filter scope stay in the schema, without effect on tables, until GV-308.
- The browser keeps what is only presentation: open and closed panels, drag and drop, column widths and visibility, and focus.
- No new case goes into a shared example file while a browser copy reads it. Python tests get their own cases.
- The tasks run one after another. Each changes `tests/`, the documentation, and `docs/llm/`, so two of them never run at the same time.
- `frontend/package.json` and the other protected files do not change in this milestone. `test:conformance` stays, because it also
  checks link addresses and page state. `.acdd/lint/allow.yaml` is written only after the owner approves it: the entries of
  `search/contract.ts` and `search/filter-engine.ts` go, and line numbers of changed files move.

## Tasks in this milestone

### task: one-number-reader

Edge cases:

- `2024-05-03` and `10-20` -> the hyphen between digits is no minus sign
- `1.234,56`, `1 234,56`, `1,234.56` -> 1234.56 in every locale; `1.234` -> by the locale
- a value with the Unicode minus sign -> negative
- `12,34,56` or `1 23` -> not a number
- a Boolean value -> 0 or 1 in sums and charts, as today

```yaml
task_ref: one-number-reader
target: |
  Read a number from a cell and decide that a cell is empty in one place each, and use them in formats, KPIs, charts, search, and export.
scope:
- src/grid_view_spec/types/**
- src/grid_view_spec/search/**
- src/grid_view_spec/render/**
- src/grid_view_spec/export/**
- src/grid_view_spec/backends/django/ag_grid/**
- tests/**
- docs/filtering/**
- docs/tables/**
- docs/reference/**
- docs/llm/**
- docs/maintainers/gridviewspec-architecture.md
depends_on: []
```

### task: one-query-plan

Edge cases:

- an unfinished query such as `>` -> the plan says that it is incomplete
- typed text on a number column -> the plan says that it is not allowed
- `{"values": ["x"]}` on a number column, or a list where a text belongs -> 400, not 500
- an unknown sort column -> the stable order still applies; two sort columns -> both apply
- Ukrainian names -> `і` stands between `и` and `й`
- the examples in `filter`, `smart_search`, and `set_filter` -> Python reads them for the first time; a difference is a defect of Python or of the example, and the task says which

```yaml
task_ref: one-query-plan
target: |
  Parse the state of one grid once into a typed plan with filters and sort, and let one function filter and sort rows by it.
scope:
- src/grid_view_spec/search/**
- src/grid_view_spec/types/**
- src/grid_view_spec/render/**
- src/grid_view_spec/export/**
- src/grid_view_spec/hosts/responses.py
- src/grid_view_spec/backends/django/**
- tests/**
- demo/**
- docs/filtering/**
- docs/export/**
- docs/reference/**
- docs/llm/**
- docs/maintainers/gridviewspec-architecture.md
depends_on:
- one-number-reader
```

### task: one-django-compiler

Edge cases:

- a filter without a to-many relation -> no extra DISTINCT
- a word that the database stores as a code, such as «Так» -> found in the toolbar, a set filter, and an expression
- a comparison on a text field of the database -> refused with the name of the column when the source is declared
- a wrong value type -> still 400

```yaml
task_ref: one-django-compiler
target: |
  Execute the plan on a queryset in one compiler with a stable order and without repeated rows, and delete the second parsers.
scope:
- src/grid_view_spec/backends/django/**
- src/grid_view_spec/search/**
- src/grid_view_spec/mcp/catalog.py
- tests/**
- demo/**
- docs/filtering/**
- docs/export/**
- docs/tables/**
- docs/integration/**
- docs/reference/**
- docs/llm/**
- docs/maintainers/gridviewspec-architecture.md
depends_on:
- one-query-plan
```

### task: simple-table-answer

Edge cases:

- the page needs a login -> the data request gets the same refusal
- an answer arrives after a newer one -> it is dropped
- the server does not answer, or a login page arrives -> the old rows stay, an error is shown, and the input keeps its text
- an incomplete query -> the rows stay
- an edited cell -> its text and the totals come from the server answer
- a page without HTMX -> the data request still works
- a plain list with fewer rows than its pagination names -> an error that names `RowPage`
- a search box in another spec than its table, as in commerce -> it stays, because its table answers

```yaml
task_ref: simple-table-answer
target: |
  Answer rows, totals, and pages of a simple table from one Python function on every host, and make the browser only ask and show.
scope:
- src/grid_view_spec/**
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
- one-django-compiler
```

### task: ag-grid-answer

Edge cases:

- rows in the spec instead of a data address -> the page answers from these rows
- a project endpoint without finished cells -> raw values and one error in the console that names the table
- a saved preset with a sort and a filter -> one request for the first block
- an error answer -> the old rows stay
- a saved file with an AG Grid table -> a plain table with the rows of the spec

```yaml
task_ref: ag-grid-answer
target: |
  Give AG Grid rows with finished cells from the same function, and delete the query, matching, and format code of the browser.
scope:
- src/grid_view_spec/**
- frontend/src/**
- frontend/scripts/**
- frontend/styles/**
- tests/**
- demo/**
- docs/**
- README.md
- CHANGELOG.md
- .agents/skills/**
- .pre-commit-config.yaml
- .acdd/lint/allow.yaml
depends_on:
- simple-table-answer
```
