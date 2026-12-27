# Server filtering contract

Use one server pipeline for every filtered surface: HTML tables, KPIs, charts, PDF, and XLSX.

`select_rows` works with rows in memory in every framework. The parts for querysets and `DjangoExportContext`
are for Django only.

Filter syntax: [Filter semantics](semantics.md).

## Contract

```text
request.GET → load_page_data() → PageData(spec, rows)
```

The **same loader** serves HTML and export. An export builder receives a `DjangoExportContext` and calls
`load_page_data(ctx.request)`.

## Recommended flow

1. Read URL state: filter bar params, toolbar `q`, column `col_q`, `export_cols`.
2. Build and filter the queryset (or row list).
3. Build `GridViewSpec` + `rows` tuple.
4. Export links carry the same GET params (`GridViewExportAction`).

KPI/chart values must come from filtered rows — specs describe structure only.

## Column filters (`col_q`)

JSON map on the query string:

```text
col_q={"amount": ">1000", "name": "%Alpha%", "status": {"values": ["Open"]}}
```

For rows in memory, parse the parameters of the request and apply the plan:

```python
from grid_view_spec.search import parse_query, select_rows

rows = select_rows(rows, parse_query(table, request.GET.dict()))
```

[Filter semantics](semantics.md#application-order) lists what a plan holds. Broken JSON raises
`InvalidQueryError`. AG Grid sends `filters` instead of `col_q`; see [AG Grid rows](../tables/ag-grid.md#python-rows-from-a-queryset).

## Querysets

`select_queryset` runs the same plan in the database: search, column filters, and sort.

```python
from grid_view_spec.backends.django.search import ColumnSource, select_queryset
from grid_view_spec.search import parse_query

SOURCES = {
    "name": ColumnSource("name"),
    "category": ColumnSource("category__name"),
    "price": ColumnSource("price"),
    "tags": ColumnSource("tags__name"),
    "status": ColumnSource("status", {"In stock": "in", "Sold out": ("out", "gone")}),
}

qs = select_queryset(qs, parse_query(table, request.GET.dict()), SOURCES)
page, total = qs[start:end], qs.count()  # two queries
```

`ColumnSource(path, labels)` names the ORM path or the annotation of a column id.

- **Labels.** Where the database holds a code and the cell shows a word, `labels` maps the word to the stored
  value, or to a tuple of values. Search, value lists, and the sort then read only the words, so name every
  value. A Boolean field without labels has the words `True` and `False`.
- **Relations.** A row that has several values over a relation is found by any of them and appears once. The
  query has a subquery for such a column and never a `DISTINCT`. The sort takes the first value.
- **Order.** After the sort come the order of your queryset and the primary key, so no page repeats or misses a
  row. Do not slice the queryset before this call.
- **Columns without a source.** The toolbar and the sort skip them. A filter of such a column is an error, so set
  `searchable=False` for it.

A query that the database cannot answer raises `BadQueryError` before any query runs, and Django answers 400:
the text `x` in a value list over a number, a date that is none, or a comparison on a text field, such as
`name:>5`. A comparison without a column name, such as `>5`, reads the number fields and skips the others.

### Differences from rows in memory

- Rows in memory also compare the numbers inside texts. The database compares only number fields.
- A phrase with spaces, such as `Alice Smith`, must be inside one column. Rows in memory also find it over two columns.
- The database sorts texts by its collation, without natural number order (`A-10` comes before `A-2`). SQLite puts capital letters first, and Cyrillic letters in the order
  of their codes, so `і` stands after `я`.
- Blank cells are last in both directions. A plain index does not serve this order: text is sorted by an
  expression, and a descending index does not put `NULL` last by default.
- The search reads a number, a date, or a Boolean value as the text that the database makes from it: SQLite holds
  the decimal `329.00` as `329`. Value lists compare the values and work on every database.
- A list inside one field, such as JSON or an array, counts as one text.
- In memory `strasse` also finds `Straße`. In the database only `straße` finds it.
- Only ordinary spaces are ignored, in both. At the ends of a text, the database keeps a tab or a line end.
- A computed total, such as an `annotate(n=Count(…))`, has a filter and a sort but no value list.
- SQLite refuses a query with too many parts, such as 200 words with commas over 5 columns, and the page fails.
- A text search reads every row. For letters outside ASCII, SQLite needs about 1.6 seconds for 100,000 rows with
  20 text columns, so search only the columns that people need.

### Search by field names

A page with only a search box needs no table:

```python
from grid_view_spec.backends.django.search import apply_queryset_search

qs = apply_queryset_search(qs, request.GET.get("q", ""), fields=("name", "code"))
```

It has the whole [toolbar syntax](semantics.md#toolbar-search-q) except `label:term`, and does not change the
order. `fields` can also be a mapping to `ColumnSource`, for labels. A comparison reads the number fields.

## Export parity

Export context reads the same GET keys as the HTML view:

- Filter bar params
- `q`, `col_q`
- `export_cols` (column visibility for export)

`build_export_meta_lines` in `grid_view_spec.export.meta` adds subtitle lines from active filters when rendering PDF/XLSX.

## Faceted counts

When `GridViewFilters(facets=True)`, the host recomputes each filter's options + counts on
the currently filtered table (exclude-own) and re-renders the spec via the
`fragment_endpoint`. For AG-Grid column set filters, the package route
`GET /grid/filter-dictionary/?grid=<grid_id>&field=<col_id>` returns
`{values:[{value,count}]}` from a registered `FacetSource`. Full contract and a callback
example: [Faceted filtering](facets.md).

## Checklist

- [ ] One loader for HTML + export
- [ ] Filters applied before KPI/chart aggregation
- [ ] Export URLs include current filter query params
- [ ] No separate export-only filter path
