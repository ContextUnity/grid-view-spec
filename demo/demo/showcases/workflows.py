"""Inline editing: the spec declares an editable column, the host validates each change.

The table posts the changed ``status`` to the commit endpoint. The host
checks the order and the transition, then stores the visitor's changes in a
signed cookie, so one visitor's edits never reach another.
"""

from __future__ import annotations

import inspect
import json
from functools import lru_cache

from django.core.signing import BadSignature
from django.http import HttpRequest, HttpResponse
from django.utils.translation import gettext as _
from grid_view_spec import GridViewSpec, validate_spec
from grid_view_spec.types.actions import GridViewSelectOption
from grid_view_spec.types.content import GridViewContent
from grid_view_spec.types.layout import GridViewArea, GridViewLayout
from grid_view_spec.types.table_v2 import (
    GridViewColumn,
    GridViewEditor,
    GridViewTable,
    GridViewTableEdit,
)

from demo.data import ORDER_STATUSES, Order, get_orders
from demo.nav import DOCS_URL
from demo.showcases.shared import DATE, STATUS_BADGES, STATUS_LABELS, USD

COMMIT_ENDPOINT = "/workflows/edit/{id}/"
ROWS_PER_STATUS = 3

# The host's rule: an order moves forward one step; shipped or delivered goods can come back.
TRANSITIONS: dict[str, tuple[str, ...]] = {
    "pending": ("processing",),
    "processing": ("shipped",),
    "shipped": ("delivered", "returned"),
    "delivered": ("returned",),
    "returned": (),
}

_STATE_COOKIE = "demo_workflow"
_STATE_SALT = "demo.workflow"


class StatusChangeError(ValueError):
    """The requested status change is not allowed; the message is safe to show."""


@lru_cache(maxsize=1)
def _sample_orders() -> tuple[Order, ...]:
    """The newest few orders of every status, newest first."""
    picked: dict[str, list[Order]] = {status: [] for status in ORDER_STATUSES}
    for order in reversed(get_orders()):
        bucket = picked[order["status"]]
        if len(bucket) < ROWS_PER_STATUS:
            bucket.append(order)
        if all(len(items) == ROWS_PER_STATUS for items in picked.values()):
            break
    return tuple(sorted((order for items in picked.values() for order in items), key=lambda order: -order["id"]))


def _saved_statuses(request: HttpRequest | None) -> dict[int, str]:
    """Status changes this visitor has made, read from the signed cookie."""
    if request is None:
        return {}
    try:
        raw = json.loads(request.get_signed_cookie(_STATE_COOKIE, salt=_STATE_SALT))
    except (BadSignature, KeyError, ValueError, TypeError):
        return {}
    if not isinstance(raw, dict):
        return {}
    known = {order["id"] for order in _sample_orders()}
    saved: dict[int, str] = {}
    for key, status in raw.items():
        if str(key).isdigit() and int(key) in known and status in TRANSITIONS:
            saved[int(key)] = status
    return saved


def save_workflow_state(response: HttpResponse, request: HttpRequest, statuses: dict[int, str]) -> None:
    response.set_signed_cookie(
        _STATE_COOKIE,
        json.dumps({str(key): value for key, value in statuses.items()}, separators=(",", ":")),
        salt=_STATE_SALT,
        httponly=True,
        secure=request.is_secure(),
        samesite="Lax",
    )


def reset_workflow_state(response: HttpResponse) -> None:
    response.delete_cookie(_STATE_COOKIE)


def change_order_status(request: HttpRequest, order_id: int, status: object) -> dict[int, str]:
    """Validate one status change and return the visitor's updated changes."""
    order = next((item for item in _sample_orders() if item["id"] == order_id), None)
    if order is None:
        raise StatusChangeError("Unknown order")
    if not isinstance(status, str) or status not in TRANSITIONS:
        raise StatusChangeError("Unknown status")
    saved = _saved_statuses(request)
    current = saved.get(order_id, order["status"])
    if status not in TRANSITIONS[current]:
        raise StatusChangeError(
            _("%(order)s cannot go from %(current)s to %(status)s")
            % {"order": order["number"], "current": STATUS_LABELS[current], "status": STATUS_LABELS[status]}
        )
    saved[order_id] = status
    return saved


def build_workflow_spec() -> GridViewSpec:
    spec = GridViewSpec(
        id="order_workflow",
        blocks=(
            GridViewContent(
                id="workflow_steps",
                role="callout",
                tone="info",
                body=_(
                    "Allowed moves: Pending to Processing to Shipped to Delivered; Shipped or Delivered "
                    "can also become Returned. Anything else is rejected by the host."
                ),
            ),
            GridViewTable(
                id="workflow_orders",
                backend="simple",
                edit=GridViewTableEdit(mode="row", commit_endpoint=COMMIT_ENDPOINT, confirm=True),
                columns=(
                    GridViewColumn(id="number", label=_("Order"), field="number", width="110px"),
                    GridViewColumn(id="date", label=_("Date"), field="date", type="date", date_time_formatter=DATE),
                    GridViewColumn(id="customer", label=_("Customer"), field="customer"),
                    GridViewColumn(id="product", label=_("Product"), field="product"),
                    GridViewColumn(
                        id="amount",
                        label=_("Amount"),
                        field="amount",
                        type="currency",
                        align="right",
                        currency_formatter=USD,
                    ),
                    GridViewColumn(
                        id="status",
                        label=_("Status"),
                        field="status",
                        editable=True,
                        renderer="badge",
                        width="160px",
                        editor=GridViewEditor(
                            type="select",
                            options=tuple(
                                GridViewSelectOption(value=status, label=STATUS_LABELS[status])
                                for status in ORDER_STATUSES
                            ),
                        ),
                        extra={"badges": STATUS_BADGES, "badge_labels": STATUS_LABELS},
                    ),
                ),
            ),
        ),
        layout=GridViewLayout(root=GridViewArea(id="root", blocks=("workflow_steps", "workflow_orders"))),
    )
    result = validate_spec(spec)
    assert result.ok, [item.message for item in result.diagnostics]
    return spec


def load_workflow_page(request: HttpRequest | None = None) -> tuple[GridViewSpec, tuple[dict, ...]]:
    saved = _saved_statuses(request)
    rows = []
    for order in _sample_orders():
        status = saved.get(order["id"], order["status"])
        rows.append({**order, "status": status, "status_label": STATUS_LABELS[status]})
    return build_workflow_spec(), tuple(rows)


def workflows_page_copy() -> dict[str, object]:
    """Texts for the page around the table."""
    return {
        "badge": _("Editable column, host-validated"),
        "page_title": _("Inline editing"),
        "page_subtitle": _(
            "Change order statuses in the table. Each change is posted to a Django endpoint that accepts or rejects it."
        ),
        "docs_url": DOCS_URL + "tables/editing/",
        "highlights": [
            {
                "title": _("Edit, then Done"),
                "desc": _(
                    "Click Edit above the table, pick new statuses in the Status column, then click Done to save them."
                ),
            },
            {
                "title": _("Make a valid move"),
                "desc": _(
                    "Move a Pending order to Processing: the badge changes, and the change is still there after a reload."
                ),
            },
            {
                "title": _("Try an invalid one"),
                "desc": _(
                    "Move a Pending order straight to Delivered: the host answers 400, the cell goes back, and an error toast appears."
                ),
            },
        ],
        "host_boundary": _(
            "Owns the transition rules. /workflows/edit/<id>/ checks the order and the move, answers 400 "
            "when it is not allowed, and keeps accepted changes in a signed cookie."
        ),
        "spec_boundary": _(
            "Declares the editable column and its options, renders the select editor and the Edit/Done "
            "controls, posts each changed cell as JSON, and reverts the cells the host rejects."
        ),
        "contract": inspect.getsource(build_workflow_spec) + "\n\n" + inspect.getsource(change_order_status),
    }
