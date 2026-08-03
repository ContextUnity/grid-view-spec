"""A small, visible inline-edit workflow with a transparent host boundary."""

from __future__ import annotations

from grid_view_spec import GridViewSpec, validate_spec
from grid_view_spec.types.content import GridViewContent
from grid_view_spec.types.layout import GridViewArea, GridViewLayout
from grid_view_spec.types.table_v2 import (
    GridViewColumn,
    GridViewTable,
    GridViewTableEdit,
)

from demo.data import get_sales


def build_workflow_spec() -> GridViewSpec:
    spec = GridViewSpec(
        id="order_workflow",
        blocks=(
            GridViewContent(
                id="workflow_steps",
                role="callout",
                tone="info",
                body="Use the Edit status control in the Status header, choose new values, then click Done. The host validates the JSON request; this sample resets after refresh.",
            ),
            GridViewTable(
                id="workflow_orders",
                backend="simple",
                edit=GridViewTableEdit(
                    mode="row", commit_endpoint="/workflows/edit/{id}/", confirm=True
                ),
                columns=(
                    GridViewColumn(id="id", label="Order", field="id", type="number"),
                    GridViewColumn(id="product", label="Product", field="product"),
                    GridViewColumn(
                        id="status",
                        label="Status",
                        field="status",
                        editable=True,
                        renderer="badge",
                        extra={
                            "editor": "select",
                            "options": (
                                {"value": "pending", "label": "Pending"},
                                {"value": "shipped", "label": "Shipped"},
                            ),
                        },
                    ),
                    GridViewColumn(id="amount", label="Amount", field="amount", type="currency", align="right"),
                ),
                striped=True,
            ),
        ),
        layout=GridViewLayout(
            root=GridViewArea(id="root", blocks=("workflow_steps", "workflow_orders"))
        ),
    )
    result = validate_spec(spec)
    assert result.ok, [item.message for item in result.diagnostics]
    return spec


def load_workflow_page() -> tuple[GridViewSpec, tuple[dict, ...]]:
    return build_workflow_spec(), get_sales()
