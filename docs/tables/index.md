# Tables overview

`GridViewTable` is the tabular data block. Choose a **table backend** by scale and cell complexity.

| Backend | When |
|---------|------|
| [`simple`](simple-table.md) | Server HTML, up to a few thousand rows, declarative renderers |
| [`ag_grid`](ag-grid.md) | Large or infinite datasets, custom `columnDefs`, custom JavaScript renderers |

```python
from grid_view_spec.types import GridViewColumn, GridViewDataSource, GridViewTable

GridViewTable(
    id="records",
    backend="ag_grid",  # default: "simple"
    columns=(GridViewColumn(id="name", label="Name", field="name"),),
    datasource=GridViewDataSource(endpoint="/api/records/"),  # ag_grid only
    settings=("drawer", "modal"),
)
```

`id` is required and every table argument is keyword-only.

## Table features

| Feature | Spec surface | Backends |
|---------|--------------|----------|
| Column definition | `GridViewColumn` | both |
| Search scope | `GridViewTable.search_mode` + toolbar `GridViewSearch` | both |
| Column settings | `GridViewTable.settings` | both |
| Inline edit | `GridViewTable.edit` + `editable` columns | both |
| Rows in the spec | `GridViewTable.rows`; they replace the rows passed at render time | simple |
| Remote rows | `GridViewTable.datasource` | ag_grid |
| Dynamic columns | `GridViewTable.column_source` | ag_grid |
| Column groups in settings | `GridViewTable.header` / `GridViewColumnGroup` | simple |
| Row action | `GridViewTable.row_action` | simple |
| Section rows | `__section__` row key; see [Section rows](simple-table.md#section-rows) | simple |
| Pagination | `GridViewTable.pagination`; see [Pagination](simple-table.md#pagination) | simple |
| Footer | `GridViewTable.footer`; see [Footer row](simple-table.md#footer-row) | simple |
| Striping, empty text | `striped`, `empty_message` | simple |
| Extra scripts and styles | `GridViewTable.assets` | both |

`GridViewTable.sort`, `per_page`, and `title` are part of the wire shape; the renderer does not
apply them. Sort the rows in the host before rendering.

## Row action

A `GridViewLinkAction` turns each row into a link. A `GridViewButtonAction` calls the handler
registered with `GridView.registerAction(name, fn)`. `href` and `params` values may hold `{field}`
placeholders, resolved per row; the handler receives the params as `ctx.params`. A resolved URL
outside the [link URL rule](../spec/validation.md#link-urls) gives no link. An action with
`confirm` asks before it runs. Without a `row_action`, a row that carries `__row_url__` links to
that URL.

## Three chrome layers (do not mix)

1. `GridViewHeader` — page identity
2. `GridViewToolbar` — search, export, counters (layout block)
3. `GridViewTable.header` — column groups of the table

## Related

- [Columns and renderers](columns.md)
- [Inline editing](editing.md)
- [Column settings](settings.md)
- [Filtering](../filtering/semantics.md)
- [Faceted filtering](../filtering/facets.md)
- [Theming with CSS tokens](../integration/theming.md)
