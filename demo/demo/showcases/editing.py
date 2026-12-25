"""Editor types: every inline editor on both table backends, saved through one endpoint.

The tables post ``{"row_id", "values", "old_values"}`` to the commit endpoint.
The host validates the values, stores the visitor's changes in a signed cookie,
and answers with the saved row, which the table uses to refresh the cells.
"""

from __future__ import annotations

import inspect
import json
from datetime import date
from functools import lru_cache

from django.core.signing import BadSignature
from django.http import HttpRequest, HttpResponse
from django.utils.translation import gettext as _
from grid_view_spec import GridViewSpec, format_datetime_value, validate_spec
from grid_view_spec.types.actions import GridViewSelectOption
from grid_view_spec.types.content import GridViewContent
from grid_view_spec.types.form import GridViewValidator
from grid_view_spec.types.layout import GridViewArea, GridViewLayout
from grid_view_spec.types.table_v2 import (
    GridViewColumn,
    GridViewDataSource,
    GridViewEditor,
    GridViewTable,
    GridViewTableEdit,
)

from demo.data import CATEGORIES, get_products
from demo.nav import DOCS_URL
from demo.showcases.shared import DATE, USD

COMMIT_ENDPOINT = "/editing/save/{id}/"
ROWS_ENDPOINT = "/editing/rows/"
ROWS_PER_TABLE = 5
MAX_STOCK = 999

_STATE_COOKIE = "demo_editing"
_STATE_SALT = "demo.editing"
_TABLES = ("editing_cells", "editing_rows", "editing_grid")

Row = dict[str, object]


class EditError(ValueError):
    """The submitted values are not acceptable; the message is safe to show."""


@lru_cache(maxsize=1)
def _base_rows() -> dict[str, tuple[Row, ...]]:
    """A separate slice of the product catalogue for each table."""
    products = get_products()
    tables: dict[str, tuple[Row, ...]] = {}
    for index, table_id in enumerate(_TABLES):
        chunk = products[index * ROWS_PER_TABLE : (index + 1) * ROWS_PER_TABLE]
        tables[table_id] = tuple(
            {
                "id": product["sku"],
                "name": product["name"],
                "category": product["category"],
                "stock": product["stock"],
                "price": product["price"],
                "active": product["stock"] > 0,
                "restock": product["updated"],
            }
            for product in chunk
        )
    return tables


def _known_rows() -> dict[str, Row]:
    return {str(row["id"]): row for rows in _base_rows().values() for row in rows}


def _clean(field: str, value: object) -> object:
    """Validate one submitted value; the browser's checks are a convenience only."""
    if field == "name":
        name = " ".join(value.split()) if isinstance(value, str) else ""
        if not 2 <= len(name) <= 40:
            raise EditError(_("Name must be 2 to 40 characters long"))
        return name
    if field == "category":
        if value not in CATEGORIES:
            raise EditError(_("Unknown category"))
        return value
    if field == "stock":
        if isinstance(value, float) and value.is_integer():
            value = int(value)
        if isinstance(value, bool) or not isinstance(value, int):
            raise EditError(_("Stock must be a whole number"))
        if not 0 <= value <= MAX_STOCK:
            raise EditError(_("Stock must be between 0 and %(limit)d") % {"limit": MAX_STOCK})
        return value
    if field == "active":
        if not isinstance(value, bool):
            raise EditError(_("Active must be true or false"))
        return value
    if field == "restock":
        try:
            return date.fromisoformat(value if isinstance(value, str) else "").isoformat()
        except ValueError:
            raise EditError(_("Restock date must be a calendar date")) from None
    raise EditError(f"Column {field} is not editable")


def _saved_changes(request: HttpRequest | None) -> dict[str, Row]:
    """Edits this visitor has made, read from the signed cookie and re-validated."""
    if request is None:
        return {}
    try:
        raw = json.loads(request.get_signed_cookie(_STATE_COOKIE, salt=_STATE_SALT))
    except (BadSignature, KeyError, ValueError, TypeError):
        return {}
    if not isinstance(raw, dict):
        return {}
    known = _known_rows()
    saved: dict[str, Row] = {}
    for row_id, values in raw.items():
        if row_id not in known or not isinstance(values, dict):
            continue
        try:
            saved[row_id] = {field: _clean(field, value) for field, value in values.items()}
        except EditError:
            continue
    return saved


def _present(row: Row, changes: Row) -> Row:
    """A stored row with the visitor's changes and the values the host derives."""
    merged = {**row, **changes}
    return {
        **merged,
        "stock_value": round(float(merged["stock"]) * float(merged["price"]), 2),
        "restock_label": format_datetime_value(merged["restock"], DATE),
    }


def save_row(request: HttpRequest, row_id: str, values: object) -> tuple[Row, dict[str, Row]]:
    """Validate one row's changes; return the saved row and the visitor's changes."""
    row = _known_rows().get(row_id)
    if row is None:
        raise EditError(_("Unknown product"))
    if not isinstance(values, dict) or not values:
        raise EditError("No values to save")
    saved = _saved_changes(request)
    changes = {**saved.get(row_id, {}), **{str(field): _clean(str(field), value) for field, value in values.items()}}
    merged = {**row, **changes}
    # A rule the browser cannot know: only stocked products can be sold.
    if merged["active"] and merged["stock"] == 0:
        raise EditError(_("%(name)s has no stock, so it cannot be active") % {"name": merged["name"]})
    saved[row_id] = changes
    return _present(row, changes), saved


def save_editing_state(response: HttpResponse, request: HttpRequest, changes: dict[str, Row]) -> None:
    response.set_signed_cookie(
        _STATE_COOKIE,
        json.dumps(changes, separators=(",", ":")),
        salt=_STATE_SALT,
        httponly=True,
        secure=request.is_secure(),
        samesite="Lax",
    )


def reset_editing_state(response: HttpResponse) -> None:
    response.delete_cookie(_STATE_COOKIE)


def editable_columns() -> tuple[GridViewColumn, ...]:
    """One column per editor type; the same columns serve both backends."""
    return (
        GridViewColumn(id="id", label=_("SKU"), field="id", width="110px", min_width="110px"),
        GridViewColumn(
            id="name",
            label=_("Name"),
            field="name",
            editable=True,
            editor=GridViewEditor(
                type="text",
                validators=(
                    GridViewValidator(kind="required"),
                    GridViewValidator(kind="min_length", value=2),
                    GridViewValidator(kind="max_length", value=40),
                ),
            ),
        ),
        GridViewColumn(
            id="category",
            label=_("Category"),
            field="category",
            editable=True,
            editor=GridViewEditor(
                type="select",
                options=tuple(GridViewSelectOption(value=name, label=name) for name in CATEGORIES),
            ),
        ),
        GridViewColumn(
            id="stock",
            label=_("Stock"),
            field="stock",
            type="number",
            align="right",
            editable=True,
            editor=GridViewEditor(
                type="number",
                validators=(
                    GridViewValidator(kind="required"),
                    GridViewValidator(kind="min", value=0),
                    GridViewValidator(kind="max", value=MAX_STOCK),
                ),
            ),
        ),
        GridViewColumn(
            id="active",
            label=_("Active"),
            field="active",
            type="boolean",
            align="center",
            editable=True,
            editor=GridViewEditor(type="checkbox", empty_label="—"),
        ),
        GridViewColumn(
            id="restock",
            label=_("Restock date"),
            field="restock",
            type="date",
            date_time_formatter=DATE,
            editable=True,
            editor=GridViewEditor(type="date", display_field="restock_label"),
        ),
        GridViewColumn(
            id="stock_value",
            label=_("Stock value"),
            field="stock_value",
            type="currency",
            align="right",
            currency_formatter=USD,
        ),
    )


def build_editing_spec(cell_rows: tuple[Row, ...] = (), row_rows: tuple[Row, ...] = ()) -> GridViewSpec:
    spec = GridViewSpec(
        id="editor_types",
        blocks=(
            GridViewContent(
                id="editing_cells_intro",
                role="callout",
                tone="info",
                title=_("Cell mode"),
                body=_("Click a cell to edit it. Each change is saved on its own as soon as the value changes."),
            ),
            GridViewTable(
                id="editing_cells",
                backend="simple",
                edit=GridViewTableEdit(mode="cell", commit_endpoint=COMMIT_ENDPOINT),
                rows=cell_rows,
                columns=editable_columns(),
            ),
            GridViewContent(
                id="editing_rows_intro",
                role="callout",
                tone="info",
                title=_("Row mode with Edit and Done"),
                body=_(
                    "Click Edit to open every editor at once. A row is saved in one request when you leave "
                    "it or click Done."
                ),
            ),
            GridViewTable(
                id="editing_rows",
                backend="simple",
                edit=GridViewTableEdit(mode="row", commit_endpoint=COMMIT_ENDPOINT, confirm=True),
                rows=row_rows,
                columns=editable_columns(),
            ),
            GridViewContent(
                id="editing_grid_intro",
                role="callout",
                tone="info",
                title=_("AG Grid, row mode"),
                body=_(
                    "Double-click a row to edit all of its cells, then press Enter. The same endpoint "
                    "saves the row, and the grid redraws it from the answer."
                ),
            ),
            GridViewTable(
                id="editing_grid",
                backend="ag_grid",
                datasource=GridViewDataSource(endpoint=ROWS_ENDPOINT, row_id="id"),
                edit=GridViewTableEdit(mode="row", commit_endpoint=COMMIT_ENDPOINT),
                search_mode="disabled",
                extra={"row_height": 40, "fit_columns": True},
                columns=editable_columns(),
            ),
        ),
        layout=GridViewLayout(
            root=GridViewArea(
                id="root",
                blocks=(
                    "editing_cells_intro",
                    "editing_cells",
                    "editing_rows_intro",
                    "editing_rows",
                    "editing_grid_intro",
                    "editing_grid",
                ),
            )
        ),
    )
    result = validate_spec(spec)
    assert result.ok, [item.message for item in result.diagnostics]
    return spec


def editing_rows(request: HttpRequest | None, table_id: str) -> tuple[Row, ...]:
    saved = _saved_changes(request)
    return tuple(_present(row, saved.get(str(row["id"]), {})) for row in _base_rows()[table_id])


def load_editing_page(request: HttpRequest | None = None) -> GridViewSpec:
    """The spec with the rows of the two server-rendered tables; the grid loads its own."""
    return build_editing_spec(editing_rows(request, "editing_cells"), editing_rows(request, "editing_rows"))


def editing_page_copy() -> dict[str, object]:
    """Texts for the page around the tables."""
    return {
        "badge": _("Five editors, two backends"),
        "page_title": _("Editor types"),
        "page_subtitle": _(
            "Text, number, select, checkbox, and date editors on the HTML table and on AG Grid, all "
            "saved through one Django endpoint."
        ),
        "docs_url": DOCS_URL + "tables/editing/",
        "highlights": [
            {
                "title": _("Break a rule in the browser"),
                "desc": _(
                    "Clear a name or type 5000 into Stock: the editor's own limits stop the value before any request is sent."
                ),
            },
            {
                "title": _("Break a rule on the host"),
                "desc": _(
                    "Set Stock to 0 on an active product: the host answers 400 with a message, and the cell goes back."
                ),
            },
            {
                "title": _("Let the host answer"),
                "desc": _(
                    "Type a name with extra spaces, or change Stock in the grid: the saved row comes back, so the name is tidied and Stock value is recalculated."
                ),
            },
        ],
        "host_boundary": _(
            "Owns the data rules. /editing/save/<id>/ validates every value again, rejects an active "
            "product without stock, keeps accepted changes in a signed cookie, and returns the saved row."
        ),
        "spec_boundary": _(
            "Declares one editor per column with its limits, renders the editors on both backends, "
            "sends one request per cell or per row, applies the returned row, and reverts rejected edits."
        ),
        "contract": inspect.getsource(editable_columns) + "\n\n" + inspect.getsource(save_row),
    }
