---
id: GV-307
title: One owner for numbers, search, sorting, and exports
doc_type: contract
status: completed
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
- typings/
- .acdd/lint/allow.yaml
invariants:
- 'INV-ONE-QUERY-PLAN: One parser turns a query and the column types of the spec into one plan. The row filter and the Django filter only execute that plan; neither reads query text.'
- 'INV-ONE-NUMBER-READER: Python has one reader of numbers and the browser has one, and both pass the same example file.'
acceptance_criteria:
- 'AC-1: GIVEN a simple table that holds all its rows, WHEN a user searches, filters, or sorts, THEN the browser does it at once and sends no request.'
- 'AC-2: GIVEN negative numbers and numbers with thousands separators, WHEN a comparison or a range is used, THEN the sign and the full value count.'
- 'AC-3: GIVEN a filter over a to-many relation, WHEN rows or facet counts are read, THEN each row appears and counts once.'
- 'AC-4: GIVEN a table that is read page by page, WHEN no sort or an equal sort value is used, THEN no row is missing or repeated.'
- 'AC-8: GIVEN one cell text, WHEN it is shown, colored by its sign, sorted, searched, compared, and used in a KPI or a chart in Python, THEN each of them reads the same number, and an export holds the unchanged value.'
- 'AC-9: GIVEN a filter value that cannot be right, such as a list where a text belongs, or the text x in a value list over a number field of the database, WHEN a client sends it, THEN the answer is 400 and no query runs. In rows that Python holds, a value list compares the texts of the cells, so n/a in a number column finds its rows.'
- 'AC-10: GIVEN a text column with codes or ISO dates, WHEN a simple table is sorted, THEN A-2 stands before A-10, 3.9 before 3.10, and dates are in time order; blank cells are last in both directions.'
depends_on:
- GV-301
- GV-305
- GV-306
---

# One owner for numbers, search, sorting, and exports

## Outcome and purpose

Python had several readers of numbers, two query parsers, and no row sort, and the database answered other rows than the export.
After this milestone Python has one of each. A simple table keeps its search, filters, and sort in the browser, without requests.
The browser has its own matcher, because it must answer at once; the shared example files in `tests/fixtures/` hold both to
one behavior.

## Rules that this milestone writes down
- **Numbers.** Spaces between groups of three digits separate thousands. When a comma and a point are both
  present, the last one is the decimal separator. One separator alone is a decimal separator, unless it is the
  thousands separator of the locale and exactly three digits follow. So `1.234` is 1.234 in Ukrainian and 1234
  in German. The locale is that of the column, else that of the host, and never that of the visitor. On Django the
  locale of the host is `LANGUAGE_CODE`, unless `GridViewHostConfig.data_locale` names another one. An ASCII
  or Unicode minus in front counts; a hyphen between digits does not.
- **Order of text.** Blank cells are last in both directions. Equal cells keep their order. Numbers inside a
  text compare as numbers. In a number or currency column a cell with one number sorts by this number. In every other column
  the groups of digits compare one after another, so `1.9` stands before `1.10`, as in codes, versions, and sections. Letters follow the Unicode Collation Algorithm, which holds for every language; the package has
  no letter table of its own. A database sorts text by its own rules.
- **Row limit.** The package has no limit today for rows that it reads itself. `GridViewHostConfig.max_rows` and the
  Django setting `GRID_VIEW_SPEC_MAX_ROWS` set it, 1,000,000 by default (a sheet of Excel holds 1,048,576); a project may raise it or switch it off with `None`. It holds for exports that the
  package reads from a queryset, not for rows that the project has already loaded. Above it, an export answers 400
  before any row is read. An export of a `RowPage` with fewer rows than its total is an error that names `RowPage`. No partial file is given.
- **Cost of a request.** A search, a filter, a sort, or another page over a queryset reads the rows of one page and one count.
  A value list reads one grouped count. Only an export reads all rows, up to the limit, and holds them in memory: 200,000 rows
  with ten columns take about 220 MiB, so a small server sets a lower limit. A list is in memory already and is searched there;
  this takes about 3 seconds for 100,000 rows, so a project gives a queryset for more.
- **Totals.** The package calculates no totals in this milestone. `extra["footer_row"]` is text of the project. When the package
  filters the rows, it shows the footer row only while no toolbar search and no column filter is active, on the page and in an export. A filter bar
  that the page applies itself, such as a period, does not hide it. A sort or
  another page does not hide it. With `RowPage` the project has made the footer row for this request, so it is always shown.
- **Currency and dates without a formatter.** Both table types use one rule. A currency column takes the currency of
  `<field>_currency`, else `UAH`, with no decimals for `UAH` and two for the others. A `date` column shows the date and a
  `datetime` column date and time, both as the value has them, without a change of the time zone. Both use the `default_locale` of the host. A value that is no number or no
  date is shown as it is. An export keeps the raw value.

## Lint rules

`.acdd/lint/owners.yaml` names the owner of each data rule. A second number reader, query parser, address builder, or browser
store fails `acdd lint`, which runs in the commit hook. Each rule has examples that `acdd lint eval` checks.

## Landing

The three tasks and the number reader of the browser land in one step, together with the changes of nszu and commerce,
which install the package from this checkout.

## Tasks in this milestone

### task: one-number-reader

Edge cases:

- `2024-05-03` and `10-20` -> the hyphen between digits is no minus sign
- `1.234,56`, `1 234,56`, `1,234.56` -> 1234.56 in every locale; `1.234` -> by the locale
- a value with the Unicode minus sign -> negative
- `12,34,56` or `1 23` -> not a number
- `-1 234,56` in a currency column without a formatter -> shown as a rounded amount, with the tone of a negative number
- a text such as `free` in a currency column, or a finished text in a date column, both without a formatter -> shown as it is
- a Boolean value -> 0 or 1 in KPIs and charts; a KPI skips it today

```yaml
task_ref: one-number-reader
target: |
  Read a number from a cell and decide that a cell is empty in one place each, and use them in table cells, formats, KPIs, charts, and search.
scope:
- src/grid_view_spec/types/**
- src/grid_view_spec/search/**
- src/grid_view_spec/render/**
- src/grid_view_spec/export/**
- src/grid_view_spec/templates/**
- src/grid_view_spec/backends/django/ag_grid/**
- src/grid_view_spec/backends/fragment/**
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
- a list where a text belongs -> 400, not 500; `{"values": ["n/a"]}` on a number column -> the rows with this cell text
- amounts with a unit, such as `1 200 грн` and `-5 грн`, in a number or currency column -> sorted by the number that the search reads
- codes such as `3.9`, `3.10`, and `A-2`, `A-10` in a text column -> in this order
- `[""]` and `["-"]` -> empty for the filter and for the sort
- an unknown sort column -> the stable order still applies; two sort columns -> both apply
- Ukrainian names -> `і` stands between `и` and `й`
- `<field>__sort_val` -> sorting and comparisons use it, and a value list shows the cell
- a cell that is a list -> one of its items is enough for a match
- an export with `q` in its address whose spec has no search block, as in nszu `departments/department_detail.py:425-436` -> `q` still filters the rows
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
- src/grid_view_spec/templates/**
- src/grid_view_spec/hosts/responses.py
- typings/pyuca/**
- src/grid_view_spec/backends/starlette/grid_view.py
- src/grid_view_spec/backends/django/**
- tests/**
- demo/**
- docs/filtering/**
- docs/tables/**
- docs/export/**
- docs/reference/**
- docs/llm/**
- docs/maintainers/gridviewspec-architecture.md
- src/grid_view_spec/backends/fragment/**
depends_on:
- one-number-reader
```

### task: one-django-compiler

Edge cases:

- a filter without a to-many relation -> no extra DISTINCT
- a word that the database stores as a code, such as «Так» -> found in the toolbar, a set filter, and an expression
- a comparison on a text field of the database -> refused with the name of the column when the source is declared
- the text x in a value list or a comparison over a number field -> 400 before a query runs
- an export of a queryset with more rows than the limit -> 400 before a row is read; `None` -> no limit
- an export of a filtered list with a footer row -> no footer row
- an export of a `RowPage` with fewer rows than its total -> an error, no partial file

```yaml
task_ref: one-django-compiler
target: |
  Execute the plan on a queryset in one compiler with a stable order and without repeated rows, let an export read the same source up to a row limit, and delete the second parsers.
scope:
- src/grid_view_spec/backends/django/**
- src/grid_view_spec/search/**
- src/grid_view_spec/types/**
- src/grid_view_spec/render/**
- src/grid_view_spec/export/**
- src/grid_view_spec/hosts/**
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

### task: browser-numbers

Edge cases:

- `1 234,56`, `1,234.56`, `-50`, and the Unicode minus -> the same number as in Python
- `2024-05-03`, `A-10`, `3.10` in a column that is not numeric -> sorted as text with numbers, never read as a number
- blank cells and dashes -> last in both directions, also in a table with sections

```yaml
task_ref: browser-numbers
target: |
  Read numbers in the browser in one function, and sort a simple table by the type of its column.
scope:
- frontend/src/**
- frontend/scripts/**
- src/grid_view_spec/static/**
- src/grid_view_spec/templates/**
- tests/**
- docs/**
- .acdd/lint/**
- .pre-commit-config.yaml
- AGENTS.md
depends_on:
- one-django-compiler
```
