# Inline editing

The package owns the editors and the edit lifecycle on both table backends; the host only
validates and persists, through an endpoint or a registered callback.

```python
from grid_view_spec.types import (
    GridViewColumn,
    GridViewEditor,
    GridViewSelectOption,
    GridViewTable,
    GridViewTableEdit,
    GridViewValidator,
)

GridViewTable(
    id="products",
    edit=GridViewTableEdit(mode="cell", commit_endpoint="/api/products/{id}/"),
    columns=(
        GridViewColumn(id="name", label="Name", field="name", editable=True),
        GridViewColumn(
            id="stock", label="Stock", field="stock", type="number", editable=True,
            editor=GridViewEditor(
                type="number",
                validators=(
                    GridViewValidator(kind="required"),
                    GridViewValidator(kind="min", value=0),
                    GridViewValidator(kind="max", value=999),
                ),
            ),
        ),
        GridViewColumn(
            id="category", label="Category", field="category_id", editable=True,
            editor=GridViewEditor(
                type="select",
                display_field="category",
                options=(GridViewSelectOption(value=1, label="Tents"),),
            ),
        ),
    ),
)
```

## Editors

`GridViewColumn.editable=True` makes a column editable. `GridViewColumn.editor` picks the editor;
without it the editor follows the column `type`. Rows need an `id` key: it identifies the row in every
commit.

| Editor `type` | Default for column `type` | Simple table | AG Grid |
|---------------|---------------------------|--------------|---------|
| `text` | `text`, `link`, `datetime` | `<input type="text">` | text editor |
| `number` | `number`, `currency` | text input with a decimal keypad | text editor |
| `select` | — | `<select>` | select editor |
| `checkbox` | `boolean` | `<input type="checkbox">` | checkbox editor |
| `date` | `date` | `<input type="date">`; a typed date is saved on focus loss or `Enter` | native date input |

| `GridViewEditor` field | Meaning |
|------------------------|---------|
| `options` | `GridViewSelectOption` choices of a `select` editor (required for `select`) |
| `display_field` | Row field shown while the cell is not edited, for a stored id with a label |
| `empty_label` | Text shown for an empty value |
| `placeholder` | Input placeholder; simple table |
| `validators` | `required`, `min`, `max`, `min_length`, `max_length`, `pattern` |

Validators stop an invalid value in the browser before any request. They are a convenience: the
host validates every commit again. Other validator kinds have no effect in an editor.

A value is saved as entered or refused with a message, and the stored value stays:

- a `number` is digits with an optional sign, decimal point and exponent, with at most 15
  significant digits; a page whose `<html lang>` writes a decimal comma (such as `uk`) also takes
  one comma, and the number is saved with a point; spaces and group separators are refused;
- `min` and `max` apply to `number` and `date` editors; a date limit is written `YYYY-MM-DD`;
- a `number` too small to be held, which would read as zero, is refused;
- an incomplete or impossible date is refused;
- text longer than `max_length` is refused, not cut;
- a `select` cell whose value is not among `options` shows and lists that value until another
  option is picked.

Clearing a cell that is not `required` saves an empty value.

A `checkbox` cell is ticked unless its value is empty, `false`, `0` or the string `"0"` or
`"false"`, in either letter case. Only a change of the tick is saved; an untouched cell keeps its
stored value.

A `select` column with `renderer="badge"` keeps its badge tone and label while it is editable.

## Modes

| `mode` | Simple table | AG Grid |
|--------|--------------|---------|
| `cell` | Click a cell to edit it; the cell is saved when its value changes | Double-click a cell; saved when the edit ends |
| `row` | With `confirm=True`: Edit opens every editor and Done closes them; a row is saved as one commit when focus leaves it or on Done. Without `confirm` it behaves like `cell` | Double-click a row to edit all its cells; saved as one commit on Enter |

`confirm` applies to the simple table only. `Escape` cancels the open cell. A rejected commit restores the previous values and shows the
host's message.

## Commit contract

Set exactly one of `commit_endpoint` and `commit_callback`; `validate_spec` reports `EDIT_COMMIT_XOR`
otherwise. An editable column without `edit` is `EDITABLE_WITHOUT_EDIT`, and a `select` editor without
`options` is `EDITOR_SELECT_WITHOUT_OPTIONS`.

One commit covers one row: a single column in `cell` mode, every changed column in `row` mode.

`commit_endpoint` receives a JSON `POST`; `{id}` in the URL is replaced with the row id, and the
page's CSRF token is sent as `X-CSRFToken` when the URL is on the page's own origin. A request with
the token fails on a redirect to another origin.
A row without an `id` cannot be saved to a URL that contains `{id}`: nothing is posted and the save
is reported as failed. A URL on another origin, which only a Python-built
spec or `allow_external_endpoints` can carry, is sent without the token. The preferences `POST`
follows the same rule.

```json
{"row_id": "42", "values": {"stock": 7}, "old_values": {"stock": 3}, "stock": 7}
```

Changed fields are also present at the top level. The host answers:

```json
{"status": "ok", "row": {"id": 42, "stock": 7, "stock_value": 630.0}}
```

or a non-2xx status with `{"status": "error", "message": "…"}` (`detail` is read when `message` is absent). `row` is optional. When present,
AG Grid redraws the whole row from it; the simple table refreshes the row's editable cells and
uses `display_field` values from it.

While a commit is in flight, the cells it saves (in the AG Grid `row` mode, the whole row) do not
open for editing. A returned `row` leaves cells that are still being edited or saved as they are.

An empty 2xx answer (such as 204) also accepts the edit. A followed redirect, for example to a login
page after the session expires, or a non-empty body that is not JSON is a failed commit: the user
sees an error, the cell returns to its previous value, and `cm:row-saved` is not dispatched. Answer
the commit URL directly; a trailing-slash redirect also counts as a failure.

`commit_callback` names a handler registered with `GridView.registerCommit(name, fn)`. The handler
receives `{rowId, gridId, changes: [{columnId, field, oldValue, newValue}]}` with the first change
also spread on the context (`columnId`, `field`, `oldValue`, `newValue`). It returns `false` to
reject, or an object shaped like the endpoint answer.

The simple table dispatches `cm:row-saved` on the table shell after each accepted commit, with
`detail = {rowId, changes, row}`; hosts use it to refresh read-only cells they own.

Runtime: `GridView.bootScope()` runs `initTableEdit` with `initAllSimpleTables`.
