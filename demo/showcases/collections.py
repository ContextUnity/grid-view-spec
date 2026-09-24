"""Collections management showcase: AG Grid with row selection and DND."""

from __future__ import annotations

from grid_view_spec import GridViewSpec
from grid_view_spec.types import GridViewConfig
from grid_view_spec.types.actions import GridViewActions, GridViewButtonAction
from grid_view_spec.types.filters_v2 import (
    GridViewFilter,
    GridViewFilterOption,
    GridViewFilters,
    GridViewFilterState,
)
from grid_view_spec.types.layout import GridViewArea, GridViewLayout
from grid_view_spec.types.table_v2 import (
    GridViewColumn,
    GridViewDataSource,
    GridViewTable,
)
from grid_view_spec.types.toolbar import GridViewSearch, GridViewToolbar

COLLECTION_OPTIONS = (
    GridViewFilterOption(value="all", label="All Collections"),
    GridViewFilterOption(value="none", label="Without Collection"),
    GridViewFilterOption(value="climb", label="Climbing & Mountaineering"),
    GridViewFilterOption(value="headlamps", label="Headlamps Series"),
    GridViewFilterOption(value="harnesses", label="Harnesses & Belts"),
)


def build_collections_grid_spec() -> GridViewSpec:
    """Declare a table with multi-select checkboxes, dndSource, and batch assignment actions."""
    return GridViewSpec(
        id="collections_grid",
        config=GridViewConfig(page_state_scope="collections-showcase"),
        blocks=(
            GridViewToolbar(
                id="collections_grid_toolbar",
                search=GridViewSearch(bind="collections_grid_table", backend="ag_grid"),
                filters="collections_grid_filters",
                actions="collections_grid_actions",
                target="collections_grid_table",
            ),
            GridViewFilters(
                id="collections_grid_filters",
                schema=(
                    GridViewFilter(
                        id="collection",
                        label="Collection",
                        param="collection",
                        type="select",
                        scope="server",
                        options=COLLECTION_OPTIONS,
                    ),
                ),
                state=GridViewFilterState(values={"collection": "all"}),
                target="collections_grid_table",
                navigate_on_change=False,
            ),
            GridViewActions(
                id="collections_grid_actions",
                items=(
                    GridViewButtonAction(
                        id="batch_assign_action",
                        label="Assign Selected to Collection...",
                        action="open_batch_assign",
                    ),
                ),
            ),
            GridViewTable(
                id="collections_grid_table",
                backend="ag_grid",
                datasource=GridViewDataSource(endpoint="/collections/products/rows/", row_id="id"),
                extra={
                    "cache_block_size": 50,
                    "row_selection": "multiple",
                    "row_drag_multi_row": True,
                    "filters_selector": "#block-collections_grid_toolbar",
                    "row_height": 52,
                },
        settings=("modal",),
                columns=(
                    GridViewColumn(
                        id="drag",
                        label="",
                        width="44",
                        extra={"checkbox_selection": True, "dnd_source": True},
                    ),
                    GridViewColumn(
                        id="image_url",
                        label="Photo",
                        field="image_url",
                        renderer="image",
                        width="60",
                        sortable=False,
                    ),
                    GridViewColumn(
                        id="upc",
                        label="SKU / UPC",
                        field="upc",
                        width="140",
                    ),
                    GridViewColumn(
                        id="title",
                        label="Product Name",
                        field="title",
                        min_width="260",
                    ),
                    GridViewColumn(
                        id="collection_name",
                        label="Assigned Collection",
                        field="collection_name",
                        renderer="badge",
                        extra={
                            "badges": {
                                "Without collection": "badge-amber",
                                "Climbing & Mountaineering": "badge-indigo",
                                "Headlamps Series": "badge-blue",
                                "Harnesses & Belts": "badge-emerald",
                            }
                        },
                        width="200",
                    ),
                ),
            ),
        ),
        layout=GridViewLayout(
            root=GridViewArea(
                id="collections_grid_root",
                type="table-card",
                blocks=(
                    "collections_grid_toolbar",
                    "collections_grid_filters",
                    "collections_grid_table",
                ),
            )
        ),
    )
