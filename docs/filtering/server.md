# Server filtering contract

Use one server pipeline for every filtered surface: HTML tables, KPIs, charts, PDF, and XLSX.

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
4. Export links carry the same GET params (`GridViewExportAction` or `export_*_href`).

KPI/chart values must come from filtered rows — specs describe structure only.

## Column filters (`col_q`)

JSON map on the query string:

```text
col_q={"amount": ">1000", "name": "%Alpha%", "status": {"values": ["Open"]}}
```

Parse server-side:

```python
from grid_view_spec.backends.django.search import parse_column_filters_from_request

col_filters = parse_column_filters_from_request(request)
```

The result maps a column id to an expression string or a set model. Invalid JSON and entries of another
shape are ignored. Apply it to the queryset in the page loader, or match in-memory rows with the
Python engine:

```python
from grid_view_spec.search.engine import match_column_filter, match_set_filter


def cell_matches(cell: str, entry: str | dict[str, object]) -> bool:
    if isinstance(entry, str):
        return match_column_filter(cell, entry)
    return match_set_filter(cell, entry)


rows = [
    row
    for row in rows
    if all(cell_matches(str(row.get(key, "")), entry) for key, entry in col_filters.items())
]
```

AG Grid sends `filters` instead; `apply_grid_filters` translates it to ORM lookups. See
[AG-Grid filter JSON](../tables/ag-grid.md#filter-json-filters-param).

## Toolbar search (`q`)

```python
from grid_view_spec.backends.django.search import apply_queryset_search

qs = apply_queryset_search(
    qs,
    request.GET.get("q", ""),
    columns=table.columns,
    field_map={"name": "name", "category": "category__name", "price": "price"},
)
```

`columns` are the `GridViewColumn` entries of the table. The helper searches the `searchable` ones and
supports the whole [toolbar syntax](semantics.md#toolbar-search-q), including `price:>300`, `10..20`,
`^prefix`, `suffix$`, and `!term`.

`field_map` maps a column id to its ORM path. Columns that it does not name are not searched, so leave out
values that Python computes. Without `field_map`, the path is the column's `field` or `id`.

The database compares stored values, which gives these rules:

- Comparisons and ranges read only columns of type `number` and `currency`, and those must be numeric in the
  database. In rows held in memory they also read numbers inside text.
- Several comparisons without a label, such as `>10+<20`, must hold for the same column.
- A phrase with spaces must be inside one column.

### Search by field names

```python
qs = apply_queryset_search(qs, request.GET.get("q", ""), fields=("name", "code"))
```

With `fields` the helper knows neither labels nor types. It applies the combiners `,` `/` `\` (OR), `+` (AND), `-term` (exclude), and `"quoted"`
phrases. A plain word ignores spaces in the stored value. It searches every other operator literally:
`>10`, `10..20`, `^prefix`, `suffix$`, `%x%`, `!term`, and `label:term`. Pass
`term_q=lambda term: Q(...)` to translate terms yourself; it then receives every term.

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
