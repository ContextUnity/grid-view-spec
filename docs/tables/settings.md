# Column settings

```python
from grid_view_spec.types import GridViewColumn, GridViewTable

GridViewTable(
    id="orders",
    columns=(GridViewColumn(id="sku", label="SKU"),),
    settings=("drawer", "modal"),  # None, ("drawer",), ("modal",), or both
)
```

`settings` selects column-settings surfaces explicitly: `("drawer",)` adds the
Settings tab to a target filter drawer; `("modal",)` renders the modal and
toolbar gear; `("drawer", "modal")` does both. `None` disables column settings.
An empty tuple, an unknown surface, or a repeated surface is reported by `validate_spec` as
`INVALID_TABLE_SETTINGS`, and the renderer ignores it.

## Features

| Feature | Behavior |
|---------|----------|
| Drag reorder | Native drag handle; no extra library |
| Show/hide | Per column or column group |
| Pin L/R | Standalone columns |
| Named presets | Saved layouts; see [Persistence layers](#persistence-layers) |
| Reset | Returns to the column order and visibility of the spec |

The simple table and AG Grid share one column-settings host (`GridView.createColumnSettings`)
for both surfaces.

The renderer owns gear placement. `GridViewButtonAction` has no built-in
`action="table_settings"` handler; use `GridViewTable.settings` and the rendered
control rather than declaring a non-functional action.

## Persistence layers

| Layer | Storage |
|-------|---------|
| Current layout | [Page state](../persistence/page-state.md) in `localStorage`, namespace `grid.<block-id>.columns` |
| Named presets, browser copy | Page state, namespace `grid.<block-id>.presets` |
| Named presets, account | `GridPreference.col_presets` via `POST` to `grid_view_spec:grid_prefs` |

Both table types load the presets of the signed-in user with the page and post changes to the same
endpoint. An anonymous visitor has only the browser copy.

See [Saved preferences](../persistence/preferences.md).
