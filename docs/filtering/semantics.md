# Filter semantics

Toolbar search and column filters share one expression syntax. The browser engine
(`frontend/src/grid-view/search/`) and the Python engine (`grid_view_spec.search`) implement it. A Django queryset
supports the toolbar syntax when the search receives the table columns; see
[Server filtering](server.md#toolbar-search-q).

## Search profiles

`GridViewColumn.filter` selects the profile of the column filter:

| Profile | `GridViewColumn.filter` | Syntax |
|---------|-------------------------|--------|
| `default` | `None`, or a type not listed below | text, phrases, smart combiners, numeric expressions, wildcards |
| `text` | `type="text"` | text, phrases, smart combiners, wildcards |
| `numeric` | `type="number"` | combiners, comparisons, ranges, wildcards |
| `list` | `type="set"` | value checklist |
| `nosearch` | `None` with `searchable=False` | no filter control |

The toolbar uses the `toolbar` profile: everything in `default` plus `label:term` scoping. A query
with syntax outside the profile is not applied: a `numeric` column takes `=20`, not a plain `20`.

## Filter channels

| Channel | Request param | UI | Scope |
|---------|---------------|-----|-------|
| Toolbar search | `GridViewSearch.param` (default `q`) | Toolbar search input | Visible columns of a simple-table row; the server searches `searchable` columns |
| Column expression | `col_q` (string per key) | Header popover | One column |
| Column list | `col_q` (set/list model) | Header checklist | One column |
| AG Grid column filters | `filters` | Header popover or checklist | One column |

FilterBar parameters such as `period` or `department` are **page-level** filters. Apply them in the
host loader before rows, KPIs, charts, and exports are built.

## Application order

1. Page-level FilterBar / queryset parameters, in the host loader
2. Column filters: `col_q` for the simple table, `filters` for AG Grid (AND across columns)
3. Toolbar `q` on the row

The simple table applies `col_q` and then `q` in the browser. Server rendering and export of a simple
table do the same through `grid_view_spec.search.row_filter.filter_rows_for_export`.

## Toolbar search (`q`)

| Syntax | Meaning |
|--------|---------|
| `alpha` | Contains, ignoring case and spaces |
| `alpha beta` | Contains the phrase, ignoring case |
| `alpha,beta` | OR groups (`/` and `\` also accepted outside quotes) |
| `alpha+beta` | AND inside one group |
| `-term` | Exclude term |
| `!term` | Negate one term; the term may be an expression, for example `!>10` |
| `"literal phrase"` | Quoted literal; operators and `label:` inside it are plain text |
| `>10`, `>=10`, `<20`, `<=20`, `=20` | Numeric comparison |
| `10..20` | Inclusive numeric range |
| `^fin`, `fin%` | Starts with |
| `ions$`, `%ions` | Ends with |
| `%fin%` | Contains |

`-term` and `!term` differ in scope: `-` belongs to the query syntax and excludes rows from its AND
group; `!` belongs to the term and also works where a single expression is expected, such as the AG
Grid column filter.

Column scope is toolbar-only: `beds:10..20` limits that term to columns whose label matches.
Column popovers do not use `:` scoping because they are already bound to one column.

## Column filters (`col_q`)

`col_q` is a JSON object keyed by column id. Values are expression strings or set/list models:

```text
col_q={"amount": ">1000", "name": "%Alpha%", "status": {"values": ["Open"]}}
```

Expression strings use the same parser as toolbar search, but match one cell. AG Grid sends its column filters
in `filters`; see [Filter JSON](../tables/ag-grid.md#filter-json-filters-param).

## Set/list model

Shared by simple-table and AG Grid checklists:

```json
null
{"mode": "empty"}
{"mode": "non_empty"}
{"values": ["Alpha", "Beta"]}
{"values": ["Alpha"], "match": "any_token"}
```

| Model | Matches |
|-------|---------|
| `null` / missing | Filter inactive |
| `{"mode": "empty"}` | Blank, dash, or null cells |
| `{"mode": "non_empty"}` | Non-empty cells |
| `{"values": [...]}` | Selected values (`exact` or `any_token`); an empty list matches nothing |

In the simple table, `GridViewColumn.extra={"filter_match": "any_token"}` compares a cell that holds
several values; the row lists them as a JSON array in `<field>__filter_tokens`.

`GridViewFilterState` values of a `set` filter in Python always name both keys, for example
`{"values": ["Open"], "match": "exact"}`.

## Export parity

Export links carry the same GET parameters as the page: FilterBar params, `q`, `col_q`, and
`export_cols` for column visibility. For a simple table the export pipeline applies `col_q` and `q` to
the builder's rows. It reads a `col_q` expression as plain contained text and does not apply value
lists, so a page that depends on column expressions or checklists filters its rows in the loader.

## Related

- [Server filtering](server.md) — host queryset integration  
- [Faceted filtering](facets.md) — option counts that stay in sync with every active filter
- [Page export pattern](../export/page-pattern.md) — one loader for page and export  
- [Simple table](../tables/simple-table.md) — column filter UI on v2 tables

## Conformance

The expected results live in JSON fixtures under `tests/fixtures/`. When behaviour changes, update the
Python and TypeScript engines and run `tests/test_search_operators.py` and
`npm run test:conformance` in `frontend/`.
