# Simple table (`backend="simple"`)

Server-rendered HTML table with client-side sort, search, column filters, and column settings.

```python
from grid_view_spec.types import GridViewColumn, GridViewTable

GridViewTable(
    id="orders_table",
    backend="simple",
    columns=(
        GridViewColumn(id="sku", label="SKU", field="sku", width="120px"),
        GridViewColumn(id="name", label="Name", field="name"),
        GridViewColumn(id="price", label="Price", field="price", type="currency", hidden=True),
    ),
    search_mode="global",  # global | toolbar | column | disabled
    settings=("drawer", "modal"),
    striped=True,
    empty_message="No orders found",
)
```

`search_mode` selects the search surfaces of the table:

| Value | Toolbar search bound to the table | Column filter controls |
|---|---|---|
| `global` (default) | yes | yes |
| `toolbar` | yes | no |
| `column` | no | yes |
| `disabled` | no | no |

Pass rows at render time. `GridViewTable.rows` holds rows inside the spec for small static tables;
when set, they replace the rows passed at render time.

### Updating and removing rows in place

- `table.removeRows(predicateOrIds)` removes matching `.cm-row` elements (by predicate `(row) => boolean`
  or by `data-cm-row-id` / `data-row-id` array), returns the number of removed rows, and calls
  `refreshRows()`.
- `table.refreshRows()` re-syncs section headers, `tr[data-cm-table-empty]`, record counters,
  footer visibility, and any bound charts without reloading the page.
- `tr[data-cm-table-empty]` stays hidden when no `.cm-row` elements exist yet, so empty-state text
  does not flash while rows are still loading.

## When to use

| Use `simple` | Use `ag_grid` |
|--------------|---------------|
| &lt; ~2–3k rows, server render OK | 10k+ rows, infinite model |
| Built-in renderers suffice | Custom renderer in JavaScript |
| Dashboard / report pages | Catalog, inventory, record grids |

Column options, renderers, and row companion keys: [Columns and renderers](columns.md).

## Layout

```text
.cm-table-shell
  .cm-table-viewport
    table.cm-table
  .cm-col-filter-portal
```

Wide tables scroll inside the viewport. Toolbar lives in a `table-card` area — [Layout](../spec/layout.md).

## Browser-local layout

The simple table shares the page-state column namespace
`grid.<block-id>.columns`. It does not use the AG-Grid-specific
`grid.<block-id>.ag_grid` namespace. See [Page state](../persistence/page-state.md).

## Section rows

Rows with `__section__: True` render as full-width group headers inside the table body.

```python
rows = [
    {"__section__": True, "section_label": "Surgical"},
    {"name": "General surgery", "beds": 40},
    {"name": "Traumatology",    "beds": 28},
    {"__section__": True, "section_label": "Therapeutic"},
    {"name": "Cardiology",      "beds": 35},
]
```

### Filtering behaviour

When a filter is active the table hides section headers for sections that have no matching rows.

**`hide_sole_section_header`** (default `True`) — when only one section still has visible rows its header is also hidden (it is redundant: the search term already identifies the group). Set to `False` to always show the header of every section that has visible rows.

```python
GridViewTable(
    id="departments",
    backend="simple",
    hide_sole_section_header=False,  # keep section header even when it's the only one
    columns=(GridViewColumn(id="name", label="Name"), GridViewColumn(id="beds", label="Beds")),
)
```

## Footer row

`footer` enables the footer and `extra["footer_row"]` supplies its values, keyed by column `field`.
Both are needed. `label` spans the first `label_span` columns. Its values are for all rows, so an export that a
search or a column filter has narrowed leaves the footer out. A sort or a filter of your own page does not.

```python
from grid_view_spec.types import GridViewColumn, GridViewTable, GridViewTableFooter

GridViewTable(
    id="orders_table",
    columns=(
        GridViewColumn(id="sku", label="SKU"),
        GridViewColumn(id="name", label="Name"),
        GridViewColumn(id="qty", label="Quantity", type="number"),
    ),
    footer=GridViewTableFooter(row=True, label="Total", label_span=2),
    extra={"footer_row": {"qty": 128}},
)
```

## Pagination

`pagination` renders page links under the table. The host slices the rows and reports `total`.

```python
from grid_view_spec.types import GridViewColumn, GridViewTable
from grid_view_spec.types.table_v2 import GridViewTablePagination

GridViewTable(
    id="orders_table",
    columns=(GridViewColumn(id="sku", label="SKU"),),
    pagination=GridViewTablePagination(
        page=2,
        page_size=50,
        total=430,
        page_size_options=(25, 50, 100),
    ),
)
```

| Field | Default | Meaning |
|-------|---------|---------|
| `page`, `page_size`, `total` | `1`, `25`, `0` | Current page (from 1), rows per page, rows after filters |
| `mode` | `server` | `server` and `client` render plain links; `fragment` adds HTMX attributes |
| `page_param`, `page_size_param` | `page`, `page_size` | Query parameter names |
| `fragment_endpoint` | `""` | URL of the page links; empty keeps the current page URL. In `fragment` mode it is the HTMX URL |
| `fragment_target`, `fragment_swap` | `""`, `outerHTML` | HTMX target and swap of the `fragment` mode |
| `page_endpoint` | `""` | Full-page URL pushed to the browser history in `fragment` mode |
| `page_size_options` | `()` | Choices of the page-size switch |

## Export

Links with `data-cm-export-sync` and `data-cm-grid-id` receive `export_cols` from visible columns.

[Export overview](../export/page-pattern.md) · [XLSX](../export/xlsx.md)
