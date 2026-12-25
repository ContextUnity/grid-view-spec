"""Batch assignment: select rows in an AG Grid and drop them on host-owned targets.

The spec declares the grid (checkbox selection, a row-drag handle, a toolbar
with a batch action). The drop targets, the confirm-then-save flow, and the
assignment endpoint belong to the host. Assignments are kept per visitor in a
signed cookie.
"""

from __future__ import annotations

import inspect
import json
from collections import Counter
from collections.abc import Sequence

from django.core.signing import BadSignature
from django.http import HttpRequest, HttpResponse
from django.utils.translation import gettext as _
from grid_view_spec import GridViewSpec, validate_spec
from grid_view_spec.types import GridViewConfig
from grid_view_spec.types.actions import (
    GridViewActions,
    GridViewSelectAction,
    GridViewSelectOption,
)
from grid_view_spec.types.content import GridViewTemplate
from grid_view_spec.types.filters_v2 import (
    GridViewFilter,
    GridViewFilterOption,
    GridViewFilters,
)
from grid_view_spec.types.json import JsonObject
from grid_view_spec.types.layout import GridViewArea, GridViewLayout
from grid_view_spec.types.table_v2 import (
    GridViewColumn,
    GridViewDataSource,
    GridViewTable,
)
from grid_view_spec.types.toolbar import GridViewSearch, GridViewToolbar

from demo.data import get_products
from demo.nav import DOCS_URL
from demo.showcases.rows import Row, filter_grid_rows, grid_block, sort_grid_rows
from demo.showcases.shared import USD

ROWS_ENDPOINT = "/collections/products/rows/"
ASSIGN_ACTION = "demo.collections.assign"
UNASSIGNED = "none"

# Seasonal assortments of the sample wholesaler: id -> (label, description, badge class).
COLLECTIONS: dict[str, tuple[str, str, str]] = {
    "spring": ("Spring trekking", "Light shelters and packs", "badge-green"),
    "summer": ("Summer basecamp", "Family camping and kitchen", "badge-amber"),
    "alpine": ("Alpine & climbing", "Ropes, harnesses, four-season", "badge-blue"),
    UNASSIGNED: ("Unassigned", "Not in any assortment", "badge-slate"),
}
_CATEGORY_DEFAULT = {"Climbing": "alpine", "Camp kitchen": "summer", "Packs": "spring"}
_SKU_DEFAULT = {"TNT-130": "alpine", "TNT-110": "summer", "TNT-121": "spring", "PCK-320": "alpine"}

_STATE_COOKIE = "demo_collections"
_STATE_SALT = "demo.collections"


class AssignmentError(ValueError):
    """The assignment request is not valid; the message is safe to show."""


def _default_assignment() -> dict[str, str]:
    return {
        product["sku"]: _SKU_DEFAULT.get(product["sku"], _CATEGORY_DEFAULT.get(product["category"], UNASSIGNED))
        for product in get_products()
    }


def _assignment(request: HttpRequest | None) -> dict[str, str]:
    """Default assortments overlaid with this visitor's changes from the signed cookie."""
    assignment = _default_assignment()
    if request is None:
        return assignment
    try:
        saved = json.loads(request.get_signed_cookie(_STATE_COOKIE, salt=_STATE_SALT))
    except (BadSignature, KeyError, ValueError, TypeError):
        return assignment
    if isinstance(saved, dict):
        for sku, collection_id in saved.items():
            if sku in assignment and collection_id in COLLECTIONS:
                assignment[sku] = collection_id
    return assignment


def save_assignment(response: HttpResponse, request: HttpRequest, assignment: dict[str, str]) -> None:
    default = _default_assignment()
    changed = {sku: value for sku, value in assignment.items() if default[sku] != value}
    response.set_signed_cookie(
        _STATE_COOKIE,
        json.dumps(changed, separators=(",", ":")),
        salt=_STATE_SALT,
        httponly=True,
        secure=request.is_secure(),
        samesite="Lax",
    )


def reset_assignment(response: HttpResponse) -> None:
    response.delete_cookie(_STATE_COOKIE)


def collection_columns() -> tuple[GridViewColumn, ...]:
    return (
        # One narrow column carries the drag handle and the row checkbox.
        GridViewColumn(
            id="pick",
            label="",
            field="id",
            width="72",
            sortable=False,
            searchable=False,
            exportable=False,
            extra={
                "checkbox_selection": True,
                "header_checkbox_selection": False,
                "row_drag": True,
                "ag_filter": "none",
                "resizable": False,
                "tooltips": False,
                "cell_class": "collections-pick",
            },
        ),
        GridViewColumn(id="sku", label=_("SKU"), field="sku", width="110"),
        GridViewColumn(id="name", label=_("Product"), field="name", min_width="220", extra={"flex": 1}),
        GridViewColumn(id="category", label=_("Category"), field="category", width="150"),
        GridViewColumn(
            id="price",
            label=_("Price"),
            field="price",
            type="currency",
            align="right",
            width="115",
            currency_formatter=USD,
        ),
        GridViewColumn(
            id="collection",
            label=_("Collection"),
            field="collection",
            renderer="badge",
            width="180",
            extra={"badges": {label: badge for label, _blurb, badge in COLLECTIONS.values()}},
        ),
    )


def build_collections_grid_spec(*, targets: Sequence[JsonObject] = ()) -> GridViewSpec:
    spec = GridViewSpec(
        id="collections_grid",
        config=GridViewConfig(page_state_scope="collections-showcase"),
        blocks=(
            GridViewToolbar(
                id="collections_grid_toolbar",
                search=GridViewSearch(
                    bind="collections_grid_table",
                    backend="ag_grid",
                    saved=False,
                    placeholder=_("Search products"),
                ),
                filters="collections_grid_filters",
                actions="collections_grid_actions",
                target="collections_grid_table",
            ),
            GridViewFilters(
                id="collections_grid_filters",
                schema=(
                    GridViewFilter(
                        id="collection",
                        label=_("Collection"),
                        param="collection",
                        type="select",
                        scope="server",
                        options=tuple(
                            GridViewFilterOption(value=key, label=label) for key, (label, *_rest) in COLLECTIONS.items()
                        ),
                    ),
                ),
                target="collections_grid_table",
                navigate_on_change=False,
            ),
            GridViewActions(
                id="collections_grid_actions",
                items=(
                    # A select plus a button: the host handler receives the chosen value.
                    GridViewSelectAction(
                        id="assign_selected",
                        label=_("Target collection"),
                        button_label=_("Assign selected"),
                        action=ASSIGN_ACTION,
                        options=tuple(
                            GridViewSelectOption(value=key, label=label) for key, (label, *_rest) in COLLECTIONS.items()
                        ),
                    ),
                ),
            ),
            # Host-owned drop targets: a Django template placed by the layout.
            GridViewTemplate(
                id="collection_targets",
                mode="file",
                template="demo/_collection_targets.html",
                context={"targets": list(targets)},
            ),
            GridViewTable(
                id="collections_grid_table",
                backend="ag_grid",
                datasource=GridViewDataSource(endpoint=ROWS_ENDPOINT, row_id="id"),
                extra={
                    "cache_block_size": 50,
                    "row_height": 40,
                    "row_selection": "multiple",
                    "row_drag_multi_row": True,
                    "filters_selector": "#block-collections_grid_toolbar",
                },
                columns=collection_columns(),
            ),
        ),
        layout=GridViewLayout(
            root=GridViewArea(
                id="collections_root",
                type="split",
                areas=(
                    GridViewArea(id="collections_targets_area", blocks=("collection_targets",)),
                    GridViewArea(
                        id="collections_grid_area",
                        type="table-card",
                        blocks=("collections_grid_toolbar", "collections_grid_table"),
                    ),
                ),
            )
        ),
    )
    result = validate_spec(spec)
    assert result.ok, [item.message for item in result.diagnostics]
    return spec


def _rows(request: HttpRequest | None) -> list[Row]:
    assignment = _assignment(request)
    return [
        {
            "id": product["sku"],
            "sku": product["sku"],
            "name": product["name"],
            "category": product["category"],
            "price": product["price"],
            "collection_id": assignment[product["sku"]],
            "collection": COLLECTIONS[assignment[product["sku"]]][0],
        }
        for product in get_products()
    ]


def collection_targets(request: HttpRequest | None = None) -> list[JsonObject]:
    """Drop targets with their current product counts."""
    counts = Counter(_assignment(request).values())
    return [
        {"id": key, "label": label, "blurb": blurb, "badge": badge, "count": counts[key]}
        for key, (label, blurb, badge) in COLLECTIONS.items()
    ]


def load_collections_page(request: HttpRequest) -> GridViewSpec:
    return build_collections_grid_spec(targets=collection_targets(request))


def load_collection_rows(request: HttpRequest) -> dict[str, object]:
    """One block for the grid's infinite datasource."""
    columns = collection_columns()
    rows = filter_grid_rows(
        _rows(request), request.GET, columns=columns, toolbar_params={"collection": "collection_id"}
    )
    return grid_block(sort_grid_rows(rows, request.GET, columns=columns), request.GET, default_size=50)


def assign_products(request: HttpRequest, product_ids: object, collection_id: object) -> dict[str, str]:
    """Validate a batch assignment and return the visitor's updated assignment."""
    assignment = _assignment(request)
    if not isinstance(collection_id, str) or collection_id not in COLLECTIONS:
        raise AssignmentError("Unknown collection")
    if not isinstance(product_ids, list) or not product_ids:
        raise AssignmentError("Select at least one product")
    if any(not isinstance(sku, str) or sku not in assignment for sku in product_ids):
        raise AssignmentError("Unknown product")
    for sku in product_ids:
        assignment[sku] = collection_id
    return assignment


def collections_page_copy() -> dict[str, object]:
    """Texts for the page around the grid."""
    return {
        "badge": _("AG Grid selection and row drag"),
        "page_title": _("Batch assignment"),
        "page_subtitle": _(
            "Sort 36 products into seasonal collections: select rows, then drop them on a collection "
            "or use the toolbar action."
        ),
        "docs_url": DOCS_URL + "blocks/dialogs-notifications/",
        "highlights": [
            {
                "title": _("Drag one row"),
                "desc": _(
                    "Grab the handle at the start of a row and drop it on a collection. Confirm, and a toast reports the result."
                ),
            },
            {
                "title": _("Drag a batch"),
                "desc": _(
                    "Tick several checkboxes, or the header checkbox for all rows, then drag any ticked row: the whole selection moves."
                ),
            },
            {
                "title": _("Use the toolbar"),
                "desc": _(
                    "Tick rows, choose a collection in the toolbar, and click Assign selected. The same confirm and toast follow."
                ),
            },
        ],
        "host_boundary": _(
            "Owns the drop targets, the confirm-then-POST flow, and /collections/products/assign/, which "
            "validates product and collection ids and stores the result in a signed cookie."
        ),
        "spec_boundary": _(
            "Declares the grid with checkbox selection and a row-drag handle, the toolbar actions, and the "
            "server-side collection filter; provides GridView.confirm and GridView.notify."
        ),
        "assign_action": ASSIGN_ACTION,
        "contract": inspect.getsource(collection_columns) + "\n\n" + inspect.getsource(build_collections_grid_spec),
    }
