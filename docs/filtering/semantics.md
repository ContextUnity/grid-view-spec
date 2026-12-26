# Filter semantics

Toolbar search and column filters share one expression syntax. The browser engine
(`frontend/src/grid-view/search/`) and the Python engine (`grid_view_spec.search`) implement it. A Django queryset
gives the same rows, with [a few differences](server.md#differences-from-rows-in-memory).

## Search profiles

`GridViewColumn.filter` selects the profile of the column filter:

| Profile | `GridViewColumn.filter` | Syntax |
|---------|-------------------------|--------|
| `default` | `None`, or a type not listed below | text, phrases, smart combiners, numeric expressions, wildcards |
| `text` | `type="text"` | text, phrases, smart combiners, wildcards |
| `numeric` | `type="number"` | combiners, comparisons, ranges, wildcards |
| `list` | `type="set"` | value checklist |
| `nosearch` | `None` with `searchable=False` | no filter control |

The toolbar uses the `toolbar` profile: everything in `default` plus `label:term` scoping. A query with syntax
outside the profile is not applied and hides no row. On the server a column of type `number` or `currency` without
a `text` filter has the `numeric` profile too, and a plain `20` means `=20`; the browser takes only `=20`.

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
table do the same with one plan:

```python
from grid_view_spec.search import parse_query, select_rows

plan = parse_query(table, {"q": "beds:>10", "col_q": '{"city": {"values": ["Lviv"]}}'}, locale="uk")
rows = select_rows(rows, plan)
```

`parse_query` reads `q`, the column filters, and `sort` once; `select_rows` filters and sorts rows of dictionaries.
`plan.without("city")` leaves out the filter of one column, for the list of its values.

| `plan.state` | Meaning |
|--------------|---------|
| `ready` | Every part of the query applies |
| `incomplete` | A part is still being typed (`>`, `10..`, `"abc`, `beds:`) and is left out |
| `not_allowed` | A column filter does not fit the type of its column, such as text on a number, and is left out |

A value that no user can type, such as broken JSON or a list in place of text, raises `InvalidQueryError`. The package answers it with status 400.

## Sorting

`sort` is a JSON list as AG Grid sends it: `[{"colId": "price", "sort": "desc"}]`. `select_rows` applies every
column in the list, so rows that are equal in the first one follow the second one. Unknown columns and columns with
`sortable=False` are ignored, and so is a `sort` parameter that is not a JSON list. Numbers come before texts, equal rows keep their order, and empty cells are last in both directions.
In a number or currency column a cell with one number sorts by it, as the search reads it: `900 грн` stands before
`1 200 грн`. In every other column groups of digits compare one after another as whole numbers: `3.9` stands before
`3.10`, and `A-2` before `A-10`.
Letters follow the default order of the Unicode Collation Algorithm for every language, without regard to case.
Only the first 200 characters of a text are compared.
Rows of a section stay in it.

A date sorts right as a `date` value or as ISO text. A text such as `03.05.2024` sorts by its day, so give the
row the ISO date in `<field>__sort_val`. For an amount, `<field>__sort_val` is a number, not a text.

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

## Numbers in cells

Server tables, KPIs, charts, and the Python search read the number in a cell by one rule:

- Spaces between groups of three digits separate thousands: `1 234,56`.
- When a comma and a point are both present, the last one is the decimal separator.
- One separator alone is decimal. Only when the locale of the number groups with it and exactly three digits
  follow does it separate thousands: `1.234` is 1234 for `de-DE`. The locale is the column's
  `CurrencyFormatter.locale`, else `GridViewHostConfig.data_locale`. That is `LANGUAGE_CODE` on Django and
  `default_locale` elsewhere, never the language of the visitor.
- A leading `-` or `−` is a minus sign, and a currency symbol or code is allowed.
- Text with another unit, such as `50%`, is not a number. The search still finds the numbers inside a
  text; a hyphen after a digit is not a minus sign there, so `2024-05-03` holds no negative number.

An empty cell is `None`, blank text, `-`, `–`, `—`, or an empty list.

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
```

| Model | Matches |
|-------|---------|
| `null` / missing | Filter inactive |
| `{"mode": "empty"}` | Blank, dash, or null cells |
| `{"mode": "non_empty"}` | Non-empty cells |
| `{"values": [...]}` | Cells with one of the values; an empty list matches nothing |

A cell whose value is a list holds several values: one of them is enough for a match, and an empty list is an
empty cell. The items of a `chip` column count by their shown text. The checklist compares the texts of the
cells as `str()` writes them, also in a number column: `45.0`, `True`, `2024-05-03`. `45` and `true`, the texts of
a browser that reads these cells from JSON, choose the same cells. There zero counts as empty.

`GridViewFilterState` values of a `set` filter in Python always name both keys, for example
`{"values": ["Open"], "match": "exact"}`.

## Export parity

Export links carry the same GET parameters as the page: FilterBar params, `q`, `col_q`, and
`export_cols` for column visibility. For a simple table the export pipeline applies `col_q`, `q`, and `sort` to
the builder's rows, also when the spec has no search block, and leaves out a footer row while a search or a column
filter is active. `q` searches the exported columns.

## Related

- [Server filtering](server.md) — host queryset integration  
- [Faceted filtering](facets.md) — option counts that stay in sync with every active filter
- [Page export pattern](../export/page-pattern.md) — one loader for page and export  
- [Simple table](../tables/simple-table.md) — column filter UI on v2 tables

## Conformance

The expected results live in JSON fixtures under `tests/fixtures/`. When behaviour changes, update the
Python and TypeScript code and run `tests/test_search_operators.py` and
`npm run test:conformance` in `frontend/`.
