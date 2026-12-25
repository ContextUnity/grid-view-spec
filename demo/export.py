"""Export registration for demo pages.

Follows the exact pattern from grid-view-spec docs/export/page-pattern.md
"""

from __future__ import annotations

from grid_view_spec.export.registry import (
    GridViewExportJob,
    register_pdf_export,
    register_xlsx_export,
)

from demo.showcases.ag_grid import load_ag_grid_export_page
from demo.showcases.example_dashboard import load_example_dashboard
from demo.showcases.simple_table import load_simple_table_page


def _simple_table_job(host, ctx):
    # Same loader as the page, without paging: the export holds every matching row.
    page = load_simple_table_page(ctx.request, all_rows=True)
    return GridViewExportJob(
        spec=page.spec,
        rows=page.rows,
        table_id="products_table",
    )


def _example_dashboard_job(host, ctx):
    page = load_example_dashboard(ctx.request)
    return GridViewExportJob(spec=page.spec, rows=page.rows, table_id="example_worklist")


def _ag_grid_job(host, ctx):
    spec, rows = load_ag_grid_export_page(ctx.request)
    return GridViewExportJob(spec=spec, rows=rows, table_id="sales_grid_table")


def register_demo_exports() -> None:
    register_pdf_export("example_dashboard", _example_dashboard_job)
    register_xlsx_export("example_dashboard", _example_dashboard_job)
    register_pdf_export("products_simple", _simple_table_job)
    register_xlsx_export("products_simple", _simple_table_job)
    register_pdf_export("sales_grid", _ag_grid_job)
    register_xlsx_export("sales_grid", _ag_grid_job)
