"""Branded PDF letterhead and multi-sheet XLSX export registration for demo pages.

Follows the pattern from grid-view-spec ``docs/export/pdf.md`` and ``docs/export/xlsx.md``:
each showcase reuses its page loader, renders custom Jinja letterhead templates for PDF,
and builds a matching multi-sheet ``XlsxReport`` (data + executive summary) for Excel.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path

from grid_view_spec.export.html import register_export_template_dir
from grid_view_spec.export.payload import GridViewExportPayload
from grid_view_spec.export.pipeline import build_export_job_payload
from grid_view_spec.export.print import print_table_row_cells
from grid_view_spec.export.registry import (
    GridViewExportJob,
    register_pdf_export,
    register_xlsx_export,
)
from grid_view_spec.export.xlsx import (
    XlsxCell,
    XlsxColWidth,
    XlsxMergeRange,
    XlsxReport,
    XlsxRow,
    XlsxSheet,
)

from demo.showcases.ag_grid import load_ag_grid_export_page
from demo.showcases.element_specs import EXPORT_BUILDER, build_toolbar
from demo.showcases.example_dashboard import load_example_dashboard
from demo.showcases.shared import USD, USD_WHOLE
from demo.showcases.simple_table import load_simple_table_page

EXPORT_TEMPLATES_DIR = Path(__file__).resolve().parent / "export_templates"

COMPANY_NAME = "Ridgeline Outdoor Supply"
COMPANY_TAGLINE = "Wholesale Outdoor Gear · Operations & Commercial Reporting"
COMPANY_CONTACT = "gridviewspec-demo.contextunity.com · ops@ridgeline-outdoor.example · Denver, CO"


def _stamp() -> str:
    return datetime.now(tz=UTC).strftime("%Y-%m-%d %H:%M UTC")


def _money(value: float, whole: bool = False) -> str:
    return (USD_WHOLE if whole else USD).format(value)


def _orders_metrics(rows: Sequence[Mapping[str, object]]) -> dict[str, object]:
    count = len(rows)
    revenue = sum(float(row.get("amount") or 0.0) for row in rows)
    units = sum(int(row.get("qty") or 0) for row in rows)
    avg = revenue / count if count else 0.0

    group_key = "category" if rows and "category" in rows[0] else "region"
    group_label = "Category" if group_key == "category" else "Region"
    buckets: dict[str, list[float]] = defaultdict(lambda: [0.0, 0.0, 0.0])
    for row in rows:
        label = str(row.get(group_key) or "Other")
        buckets[label][0] += 1
        buckets[label][1] += int(row.get("qty") or 0)
        buckets[label][2] += float(row.get("amount") or 0.0)

    ranked = sorted(buckets.items(), key=lambda item: (-item[1][2], item[0]))
    breakdown_pdf = [
        (
            label,
            f"{int(vals[0]):,}",
            f"{int(vals[1]):,}",
            _money(vals[2]),
            f"{(vals[2] / revenue * 100):.1f}%" if revenue else "0.0%",
        )
        for label, vals in ranked
    ]
    breakdown_xlsx: list[XlsxRow] = [
        (
            label,
            int(vals[0]),
            int(vals[1]),
            round(vals[2], 2),
            f"{(vals[2] / revenue * 100):.1f}%" if revenue else "0.0%",
        )
        for label, vals in ranked
    ]
    return {
        "kpis": [
            {
                "label": "Total Revenue",
                "value": _money(revenue, whole=revenue >= 10000),
                "hint": "Filtered order slice",
            },
            {"label": "Orders", "value": f"{count:,}", "hint": "Included in this document"},
            {"label": "Avg Order Value", "value": _money(avg), "hint": "Revenue per order"},
            {"label": "Total Units", "value": f"{units:,}", "hint": "Combined line quantity"},
        ],
        "breakdown_title": f"Summary by {group_label}",
        "breakdown_headers": [
            {"label": group_label, "num": False},
            {"label": "Orders", "num": True},
            {"label": "Units", "num": True},
            {"label": "Revenue", "num": True},
            {"label": "Share", "num": True},
        ],
        "breakdown": breakdown_pdf,
        "breakdown_xlsx": breakdown_xlsx,
        "totals_by_col": {
            "qty": units,
            "amount": _money(revenue),
        },
    }


def _products_metrics(rows: Sequence[Mapping[str, object]]) -> dict[str, object]:
    count = len(rows)
    total_stock = sum(int(row.get("stock") or 0) for row in rows)
    low_or_out = sum(
        1
        for row in rows
        if str(row.get("availability") or "").strip().lower()
        in {"low_stock", "out_of_stock", "low stock", "out of stock"}
        or int(row.get("stock") or 0) <= int(row.get("reorder_level") or -1)
    )
    stock_value = sum(float(row.get("price") or 0.0) * int(row.get("stock") or 0) for row in rows)

    buckets: dict[str, list[float]] = defaultdict(lambda: [0.0, 0.0, 0.0])
    for row in rows:
        label = str(row.get("category") or "Other")
        stock = int(row.get("stock") or 0)
        price = float(row.get("price") or 0.0)
        buckets[label][0] += 1
        buckets[label][1] += stock
        buckets[label][2] += stock * price

    ranked = sorted(buckets.items(), key=lambda item: (-item[1][2], item[0]))
    breakdown_pdf = [
        (label, f"{int(vals[0]):,}", f"{int(vals[1]):,}", _money(vals[2], whole=True)) for label, vals in ranked
    ]
    breakdown_xlsx: list[XlsxRow] = [(label, int(vals[0]), int(vals[1]), round(vals[2], 2)) for label, vals in ranked]
    return {
        "kpis": [
            {"label": "Catalog SKUs", "value": f"{count:,}", "hint": "Matching products"},
            {"label": "Units in Stock", "value": f"{total_stock:,}", "hint": "Available warehouse stock"},
            {
                "label": "Low / Out of Stock",
                "value": f"{low_or_out:,}",
                "hint": "Needs replenishment review",
                "tone": "warn" if low_or_out else "",
            },
            {
                "label": "Inventory Retail Value",
                "value": _money(stock_value, whole=True),
                "hint": "Price × on-hand stock",
            },
        ],
        "breakdown_title": "Inventory by Category",
        "breakdown_headers": [
            {"label": "Category", "num": False},
            {"label": "SKUs", "num": True},
            {"label": "Units", "num": True},
            {"label": "Retail Value", "num": True},
        ],
        "breakdown": breakdown_pdf,
        "breakdown_xlsx": breakdown_xlsx,
        "totals_by_col": {
            "stock": total_stock,
        },
    }


def _auto_col_widths(rows: Sequence[XlsxRow], col_count: int) -> list[XlsxColWidth]:
    widths = [12.0] * col_count
    for row in rows[:250]:
        for idx, value in enumerate(row[:col_count]):
            text = "" if value is None else str(value)
            widths[idx] = max(widths[idx], min(36.0, float(len(text)) + 3.0))
    return [XlsxColWidth(col=idx, width=width) for idx, width in enumerate(widths)]


def _build_branded_xlsx(
    payload: GridViewExportPayload,
    *,
    sheet_name: str,
    report_title: str,
    doc_ref: str,
    generated_at: str,
    metrics: Mapping[str, object],
) -> XlsxReport:
    assert payload.table is not None and payload.resolved is not None
    header_rows: list[XlsxRow] = [
        tuple(str(cell["label"]) for cell in header_row) for header_row in payload.table["header_rows"]
    ]
    data_rows: list[XlsxRow] = [tuple(print_table_row_cells(row)) for row in payload.table["rows"]]
    col_count = max(1, len(payload.resolved.columns))

    # Sheet 1: Branded data sheet with merged letterhead banner, auto widths, totals footer, and frozen headers.
    title_rows: list[XlsxRow] = [
        (f"{COMPANY_NAME} — {report_title}",),
        (f"Ref: {doc_ref}  |  Prepared: {generated_at}  |  Records: {len(payload.rows):,}",),
    ]
    for line in payload.meta_lines:
        title_rows.append((line,))

    merges = [XlsxMergeRange(r, 0, r, col_count - 1) for r in range(len(title_rows))] if col_count > 1 else []

    totals_by_col = metrics["totals_by_col"]
    assert isinstance(totals_by_col, Mapping)
    footer_cells: list[XlsxCell] = []
    has_totals = False
    for idx, col in enumerate(payload.resolved.columns):
        if col.id in totals_by_col:
            footer_cells.append(totals_by_col[col.id])
            has_totals = True
        elif idx == 0:
            footer_cells.append(f"Total ({len(payload.rows):,})")
        else:
            footer_cells.append("")
    footer_rows: tuple[XlsxRow, ...] = (tuple(footer_cells),) if has_totals and payload.rows else ()

    data_sheet = XlsxSheet(
        name=sheet_name,
        title_rows=tuple(title_rows),
        header_rows=tuple(header_rows),
        data_rows=tuple(data_rows),
        footer_rows=footer_rows,
        merges=merges,
        col_widths=_auto_col_widths([*header_rows, *data_rows, *footer_rows], col_count),
        freeze_panes=(len(title_rows) + 1 + len(header_rows), 0),
    )

    # Sheet 2: Executive Summary sheet matching the PDF letterhead KPIs & category/region breakdown.
    kpis = metrics["kpis"]
    breakdown_headers = metrics["breakdown_headers"]
    breakdown_xlsx = metrics["breakdown_xlsx"]
    assert isinstance(kpis, list) and isinstance(breakdown_headers, list) and isinstance(breakdown_xlsx, list)

    summary_title_rows: list[XlsxRow] = [
        (f"{COMPANY_NAME} — Executive Summary",),
        (f"{report_title}  |  Ref: {doc_ref}  |  Prepared: {generated_at}",),
    ]
    for line in payload.meta_lines:
        summary_title_rows.append((line,))

    summary_rows: list[XlsxRow] = [(str(item["label"]), str(item["value"]), str(item.get("hint", ""))) for item in kpis]
    if breakdown_xlsx:
        summary_rows.append(("",))
        summary_rows.append((str(metrics["breakdown_title"]),))
        summary_rows.append(tuple(str(h["label"]) for h in breakdown_headers))
        summary_rows.extend(breakdown_xlsx)

    summary_cols = max(3, len(breakdown_headers))
    summary_merges = [XlsxMergeRange(r, 0, r, summary_cols - 1) for r in range(len(summary_title_rows))]
    summary_sheet = XlsxSheet(
        name="Summary",
        title_rows=tuple(summary_title_rows),
        header_rows=(("Metric", "Value", "Notes"),),
        data_rows=tuple(summary_rows),
        merges=summary_merges,
        col_widths=_auto_col_widths([("Metric", "Value", "Notes"), *summary_rows], summary_cols),
        freeze_panes=(len(summary_title_rows) + 2, 0),
    )
    return XlsxReport(sheets=[data_sheet, summary_sheet])


_BADGE_TONES: dict[str, str] = {
    "badge-green": "green",
    "badge-amber": "amber",
    "badge-red": "red",
    "badge-blue": "blue",
    "badge-purple": "purple",
    "in stock": "green",
    "low stock": "amber",
    "out of stock": "red",
    "delivered": "green",
    "pending": "amber",
    "processing": "blue",
    "shipped": "purple",
    "returned": "red",
}


def _format_pdf_table(
    payload: GridViewExportPayload,
    totals_by_col: Mapping[str, XlsxCell],
) -> tuple[list[list[dict[str, str]]], list[dict[str, str]]]:
    if payload.resolved is None:
        return [], []
    columns = payload.resolved.columns
    formatted_rows: list[list[dict[str, str]]] = []
    for row in payload.resolved.rows:
        cells: list[dict[str, str]] = []
        for col in columns:
            raw = row.get(col.field or col.id)
            align = col.align or ("right" if col.type in {"number", "currency"} else "left")
            badge = ""
            if raw is None or raw == "":
                text = "—"
            elif col.currency_formatter is not None and isinstance(raw, (int, float)):
                text = col.currency_formatter.format(raw)
            elif col.renderer == "badge":
                raw_str = str(raw)
                labels = col.extra.get("badge_labels") if isinstance(col.extra, Mapping) else None
                badges = col.extra.get("badges") if isinstance(col.extra, Mapping) else None
                text = str(labels.get(raw_str, raw_str)) if isinstance(labels, Mapping) else raw_str
                badge_cls = str(badges.get(raw_str, "")) if isinstance(badges, Mapping) else ""
                badge = _BADGE_TONES.get(badge_cls) or _BADGE_TONES.get(text.lower(), "slate")
            elif col.type == "number" and isinstance(raw, int):
                text = f"{raw:,}"
            else:
                text = str(raw)
            cells.append({"text": text, "align": align, "badge": badge})
        formatted_rows.append(cells)

    footer: list[dict[str, str]] = []
    has_totals = any(col.id in totals_by_col for col in columns)
    if has_totals and payload.resolved.rows:
        for idx, col in enumerate(columns):
            align = col.align or ("right" if col.type in {"number", "currency"} else "left")
            if col.id in totals_by_col:
                val = totals_by_col[col.id]
                text = f"{val:,}" if isinstance(val, int) else str(val)
            elif idx == 0:
                text = f"Total ({len(payload.resolved.rows):,})"
            else:
                text = ""
            footer.append({"text": text, "align": align})
    return formatted_rows, footer


def _branded_pdf_builder(
    loader: Callable[[object, object], GridViewExportJob],
    *,
    doc_ref: str,
    doc_category: str,
    report_title: str,
    report_subtitle: str,
    table_heading: str,
    metrics_fn: Callable[[Sequence[Mapping[str, object]]], dict[str, object]],
):
    def _build(host, ctx) -> GridViewExportJob:
        base_job = loader(host, ctx)
        payload = build_export_job_payload(host, ctx, base_job)
        metrics = metrics_fn(payload.rows)
        totals_by_col = metrics["totals_by_col"]
        assert isinstance(totals_by_col, Mapping)
        pdf_rows, pdf_footer = _format_pdf_table(payload, totals_by_col)
        return GridViewExportJob(
            spec=base_job.spec,
            rows=base_job.rows,
            table_id=base_job.table_id,
            extra={
                "company_name": COMPANY_NAME,
                "company_tagline": COMPANY_TAGLINE,
                "company_contact": COMPANY_CONTACT,
                "doc_ref": doc_ref,
                "doc_category": doc_category,
                "generated_at": _stamp(),
                "report_title": report_title,
                "report_subtitle": report_subtitle,
                "table_heading": table_heading,
                "row_count": f"{len(payload.rows):,}",
                "footer_note": "Confidential commercial extract · GridViewSpec",
                "signoff_note": "Prepared from the active filtered view via GridViewSpec.",
                "pdf_rows": pdf_rows,
                "pdf_footer": pdf_footer,
                **metrics,
            },
        )

    return _build


def _branded_xlsx_builder(
    loader: Callable[[object, object], GridViewExportJob],
    *,
    sheet_name: str,
    doc_ref: str,
    report_title: str,
    metrics_fn: Callable[[Sequence[Mapping[str, object]]], dict[str, object]],
):
    def _build(host, ctx) -> GridViewExportJob:
        base_job = loader(host, ctx)
        payload = build_export_job_payload(host, ctx, base_job)
        metrics = metrics_fn(payload.rows)
        report = _build_branded_xlsx(
            payload,
            sheet_name=sheet_name,
            report_title=report_title,
            doc_ref=doc_ref,
            generated_at=_stamp(),
            metrics=metrics,
        )
        return GridViewExportJob(
            spec=base_job.spec,
            rows=base_job.rows,
            table_id=base_job.table_id,
            prebuilt_xlsx=report,
        )

    return _build


def _simple_table_job(host, ctx) -> GridViewExportJob:
    # Same loader as the page, without paging: the export holds every matching row.
    page = load_simple_table_page(ctx.request, all_rows=True)
    return GridViewExportJob(
        spec=page.spec,
        rows=page.rows,
        table_id="products_table",
    )


def _example_dashboard_job(host, ctx) -> GridViewExportJob:
    page = load_example_dashboard(ctx.request)
    return GridViewExportJob(spec=page.spec, rows=page.rows, table_id="example_worklist")


def _ag_grid_job(host, ctx) -> GridViewExportJob:
    spec, rows = load_ag_grid_export_page(ctx.request)
    return GridViewExportJob(spec=spec, rows=rows, table_id="sales_grid_table")


def _catalog_orders_job(host, ctx) -> GridViewExportJob:
    spec, rows = build_toolbar(ctx.request)
    return GridViewExportJob(spec=spec, rows=tuple(rows), table_id="orders")


def register_demo_exports() -> None:
    register_export_template_dir(str(EXPORT_TEMPLATES_DIR))

    register_pdf_export(
        "example_dashboard",
        _branded_pdf_builder(
            _example_dashboard_job,
            doc_ref="RPT-SALES-2026",
            doc_category="Executive Sales Report",
            report_title="Sales Performance Report",
            report_subtitle="Wholesale order ledger, KPI summary, and category breakdown for the selected period.",
            table_heading="Filtered Orders Ledger",
            metrics_fn=_orders_metrics,
        ),
        template="sales_report.html",
    )
    register_xlsx_export(
        "example_dashboard",
        _branded_xlsx_builder(
            _example_dashboard_job,
            sheet_name="Sales Orders",
            doc_ref="RPT-SALES-2026",
            report_title="Sales Performance Report",
            metrics_fn=_orders_metrics,
        ),
    )

    register_pdf_export(
        "products_simple",
        _branded_pdf_builder(
            _simple_table_job,
            doc_ref="RPT-INV-2026",
            doc_category="Inventory & Price Sheet",
            report_title="Product Catalog & Stock Sheet",
            report_subtitle="Active SKU pricing, warehouse availability, and category inventory valuation.",
            table_heading="Product Catalog",
            metrics_fn=_products_metrics,
        ),
        template="product_catalog_report.html",
    )
    register_xlsx_export(
        "products_simple",
        _branded_xlsx_builder(
            _simple_table_job,
            sheet_name="Products",
            doc_ref="RPT-INV-2026",
            report_title="Product Catalog & Stock Sheet",
            metrics_fn=_products_metrics,
        ),
    )

    register_pdf_export(
        "sales_grid",
        _branded_pdf_builder(
            _ag_grid_job,
            doc_ref="RPT-ORD-2026",
            doc_category="Orders Grid Extract",
            report_title="Orders Register",
            report_subtitle="Exported from the AG Grid infinite-scroll view with active sort, column, and search filters.",
            table_heading="Orders",
            metrics_fn=_orders_metrics,
        ),
        template="sales_report.html",
    )
    register_xlsx_export(
        "sales_grid",
        _branded_xlsx_builder(
            _ag_grid_job,
            sheet_name="Orders",
            doc_ref="RPT-ORD-2026",
            report_title="Orders Register",
            metrics_fn=_orders_metrics,
        ),
    )

    register_pdf_export(
        EXPORT_BUILDER,
        _branded_pdf_builder(
            _catalog_orders_job,
            doc_ref="RPT-CAT-2026",
            doc_category="Sample Orders Extract",
            report_title="Recent Orders Sample",
            report_subtitle="Component catalog preview showing smart search and toolbar export wiring.",
            table_heading="Sample Orders",
            metrics_fn=_orders_metrics,
        ),
        template="sales_report.html",
    )
    register_xlsx_export(
        EXPORT_BUILDER,
        _branded_xlsx_builder(
            _catalog_orders_job,
            sheet_name="Sample Orders",
            doc_ref="RPT-CAT-2026",
            report_title="Recent Orders Sample",
            metrics_fn=_orders_metrics,
        ),
    )
