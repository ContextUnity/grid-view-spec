"""Small self-contained recipe examples for the documentation-style index.

Each function returns a dict with:
  title, description, spec, rows, code
Used to render live preview + the exact GridViewSpec contract.
"""

from __future__ import annotations

from grid_view_spec import GridViewSpec, validate_spec
from grid_view_spec.types.content import GridViewKpi, KpiSpec
from grid_view_spec.types.filters_v2 import GridViewFilter, GridViewFilterOption, GridViewFilters
from grid_view_spec.types.layout import GridViewArea, GridViewLayout
from grid_view_spec.types.table_v2 import GridViewColumn, GridViewTable, GridViewTableSettings
from grid_view_spec.types.actions import GridViewActions, GridViewExportAction
from grid_view_spec.types.toolbar import GridViewSearch, GridViewToolbar

from demo.data import get_products, get_sales


def basic_table():
    rows = get_products()[:4]
    spec = GridViewSpec(
        id="basic",
        blocks=(
            GridViewTable(
                id="t",
                backend="simple",
                columns=(
                    GridViewColumn(id="sku", label="SKU", field="sku"),
                    GridViewColumn(id="name", label="Name", field="name"),
                    GridViewColumn(id="price", label="Price", field="price", type="currency"),
                ),
                striped=True,
            ),
        ),
        layout=GridViewLayout(root=GridViewArea(id="root", blocks=("t",))),
    )
    validate_spec(spec)
    code = '''spec = GridViewSpec(
    id="basic",
    blocks=(
        GridViewTable(
            id="t",
            backend="simple",
            columns=(
                GridViewColumn(id="sku", label="SKU", field="sku"),
                GridViewColumn(id="name", label="Name", field="name"),
                GridViewColumn(id="price", label="Price", field="price", type="currency"),
            ),
            striped=True,
        ),
    ),
    layout=GridViewLayout(root=GridViewArea(id="root", blocks=("t",))),
)'''
    return {
        "title": "Basic Table",
        "description": "Minimal GridViewTable. All interactivity (sort, search, column visibility) comes from the JS runtime.",
        "spec": spec,
        "rows": rows,
        "code": code,
    }


def toolbar_separate():
    rows = get_products()
    spec = GridViewSpec(
        id="toolbar-separate",
        blocks=(
            GridViewToolbar(id="tb", search=GridViewSearch(bind="tbl")),
            GridViewTable(
                id="tbl",
                backend="simple",
                columns=(
                    GridViewColumn(id="name", label="Product", field="name"),
                    GridViewColumn(id="stock", label="Stock", field="stock", type="number"),
                    GridViewColumn(id="price", label="Price", field="price", type="currency"),
                ),
            ),
        ),
        layout=GridViewLayout(root=GridViewArea(id="root", blocks=("tb", "tbl"))),
    )
    validate_spec(spec)
    code = '''GridViewToolbar(id="tb", search=GridViewSearch(bind="tbl")),
GridViewTable(id="tbl", ...)

layout=GridViewLayout(root=GridViewArea(id="root", blocks=("tb", "tbl")))
# Toolbar lives above the table (separate block)'''
    return {
        "title": "Toolbar separate from table",
        "description": "Toolbar is a sibling block. Use this when you want filters/search above everything.",
        "spec": spec,
        "rows": rows,
        "code": code,
    }


def toolbar_inside_card():
    rows = get_sales()[:6]
    spec = GridViewSpec(
        id="preview-toolbar-exports",
        blocks=(
            GridViewToolbar(
                id="preview_tb",
                search=GridViewSearch(bind="preview_tbl"),
                target="preview_tbl",
                actions="preview_exports",
            ),
            GridViewTable(
                id="preview_tbl",
                backend="simple",
                columns=(
                    GridViewColumn(id="region", label="Region", field="region"),
                    GridViewColumn(id="amount", label="Amount", field="amount", type="currency"),
                ),
                striped=True,
                settings=GridViewTableSettings(columns=True, order=True),
            ),
            GridViewActions(
                id="preview_exports",
                items=(
                    GridViewExportAction(id="pdf", label="PDF", format="pdf", target="preview_tbl"),
                    GridViewExportAction(id="xlsx", label="XLSX", format="xlsx", target="preview_tbl"),
                ),
            ),
        ),
        layout=GridViewLayout(
            root=GridViewArea(
                id="root",
                blocks=("preview_tb", "preview_tbl"),
            )
        ),
    )
    validate_spec(spec)
    code = '''GridViewToolbar(
    id="preview_tb",
    search=GridViewSearch(bind="preview_tbl"),
    target="preview_tbl",
    actions="preview_exports",
),
GridViewActions(
    id="preview_exports",
    items=(
        GridViewExportAction(id="pdf", label="PDF", format="pdf", target="preview_tbl"),
        GridViewExportAction(id="xlsx", label="XLSX", format="xlsx", target="preview_tbl"),
    ),
)'''
    return {
        "title": "Toolbar + Export buttons (PDF/XLSX) inside toolbar",
        "description": "Exports (PDF + XLSX) declared in GridViewActions and wired into the toolbar via actions=... . The gear icon for column settings comes from the table header runtime.",
        "spec": spec,
        "rows": rows,
        "code": code,
    }


def with_filters():
    rows = get_sales()
    spec = GridViewSpec(
        id="with-filters",
        blocks=(
            GridViewFilters(
                id="f",
                schema=(
                    GridViewFilter(
                        id="region",
                        label="Region",
                        param="region",
                        type="multiselect",
                        scope="client",
                        options=(
                            GridViewFilterOption(value="West", label="West"),
                            GridViewFilterOption(value="East", label="East"),
                        ),
                    ),
                ),
                target="tbl",
            ),
            GridViewTable(
                id="tbl",
                backend="simple",
                columns=(
                    GridViewColumn(id="region", label="Region", field="region"),
                    GridViewColumn(id="product", label="Product", field="product"),
                    GridViewColumn(id="amount", label="Amount", field="amount", type="currency"),
                ),
            ),
        ),
        layout=GridViewLayout(root=GridViewArea(id="root", blocks=("f", "tbl"))),
    )
    validate_spec(spec)
    code = '''GridViewFilters(
    id="f",
    schema=( GridViewFilter(id="region", ..., type="multiselect", scope="client", options=...) ),
    target="tbl",
),
GridViewTable(id="tbl", ... )'''
    return {
        "title": "Filters + Table",
        "description": "Page-level or table-bound filters. scope='client' means the JS runtime filters the rows without roundtrip.",
        "spec": spec,
        "rows": rows,
        "code": code,
    }


def kpi_and_table():
    rows = get_sales()
    spec = GridViewSpec(
        id="kpi-table",
        blocks=(
            GridViewKpi(
                id="kpi",
                items=(
                    KpiSpec(label="Revenue", column_key="amount", aggregate="sum", format="currency"),
                    KpiSpec(label="Orders", column_key="id", aggregate="count", format="number"),
                ),
                presentation="strip",
            ),
            GridViewTable(
                id="tbl",
                backend="simple",
                columns=(
                    GridViewColumn(id="date", label="Date", field="date"),
                    GridViewColumn(id="amount", label="Amount", field="amount", type="currency"),
                ),
            ),
        ),
        layout=GridViewLayout(root=GridViewArea(id="root", blocks=("kpi", "tbl"))),
    )
    validate_spec(spec)
    code = '''GridViewKpi(
    id="kpi",
    items=(KpiSpec(label=..., column_key=..., aggregate="sum", format="currency"), ...),
    presentation="strip",
)'''
    return {
        "title": "KPI strip + Table",
        "description": "KPI values can be dynamically aggregated from rows or passed as explicit precalculated values (e.g. from SQL stats).",
        "spec": spec,
        "rows": rows,
        "code": code,
    }
