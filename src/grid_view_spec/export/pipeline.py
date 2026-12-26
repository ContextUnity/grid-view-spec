"""Export orchestration for PDF and XLSX responses."""

from __future__ import annotations

from collections.abc import Coroutine, Sequence
from dataclasses import replace
from typing import TYPE_CHECKING

from grid_view_spec.export.context import ExportContextLike
from grid_view_spec.export.html import spec_to_html
from grid_view_spec.export.payload import GridViewExportPayload, build_export_payload
from grid_view_spec.export.registry import (
    DEFAULT_PDF_TEMPLATE,
    ExportBuilderFn,
    ExportTableNotFoundError,
    GridViewExportJob,
    NoExportableColumnError,
    PdfExportEntry,
    XlsxExportEntry,
)
from grid_view_spec.types.export_context import ExportRequestContext
from grid_view_spec.types.host import GridViewHost, host_locale

if TYPE_CHECKING:
    from grid_view_spec.export.xlsx import XlsxReport


def build_export_job_payload(
    host: GridViewHost,
    ctx: ExportContextLike,
    job: GridViewExportJob,
) -> GridViewExportPayload:
    export_ctx = ExportRequestContext(
        query=ctx.query,
        subtitle=ctx.subtitle,
        table_id=job.table_id or ctx.table_id,
        builder=ctx.builder,
        title=ctx.title,
    )
    payload = build_export_payload(
        job.spec,
        job.rows,
        export_ctx,
        host=host,
        chart_images=job.chart_images,
    )
    if payload.resolved is None and export_ctx.table_id:
        raise ExportTableNotFoundError(f"no simple table {export_ctx.table_id!r} to export")
    if payload.resolved is not None and not payload.resolved.columns:
        raise NoExportableColumnError(
            f"table {payload.resolved.table.id!r} has no exportable column"
        )
    changes: dict[str, object] = {}
    if job.extra_meta_lines:
        merged = list(payload.meta_lines)
        for line in job.extra_meta_lines:
            if line not in merged:
                merged.append(line)
        changes["meta_lines"] = tuple(merged)
    if job.extra:
        changes["extra"] = dict(job.extra)
    if not changes:
        return payload
    return replace(payload, **changes)


def _build_job(
    builder: ExportBuilderFn, host: GridViewHost, ctx: ExportContextLike
) -> GridViewExportJob:
    job = builder(host, ctx)
    if not isinstance(job, GridViewExportJob):
        if isinstance(job, Coroutine):
            job.close()
        raise TypeError(
            f"export builder {ctx.builder_key()!r} is asynchronous or wrong: "
            "a GridViewExportJob is required here"
        )
    return job


def render_pdf_html(
    host: GridViewHost,
    ctx: ExportContextLike,
    entry: PdfExportEntry,
) -> tuple[str, GridViewExportPayload]:
    job = _build_job(entry.builder, host, ctx)
    payload = build_export_job_payload(
        host,
        ctx,
        job,
    )
    has_content = payload.table is not None or payload.chart_images or job.extra_meta_lines
    if entry.template == DEFAULT_PDF_TEMPLATE and payload.rows and not has_content:
        raise ExportTableNotFoundError(
            f"spec {payload.spec.id!r} has rows but no simple table to print them; "
            "give the builder a copy of the AG Grid table with backend='simple'. "
            "Charts need the static-charts extra"
        )
    html = spec_to_html(
        payload,
        host=host,
        template_name=entry.template,
        language_code=host_locale(host).split("-")[0],
    )
    return html, payload


def default_pdf_filename(
    host: GridViewHost,
    ctx: ExportContextLike,
    payload: GridViewExportPayload,
) -> str:
    _ = host
    builder = ctx.builder_key() or "export"
    return f"{builder}_{payload.spec.id}.pdf"


def default_xlsx_filename(
    host: GridViewHost,
    ctx: ExportContextLike,
    payload: GridViewExportPayload,
) -> str:
    _ = host
    builder = ctx.builder_key() or "export"
    sheet = payload.spec.id[:31] or "export"
    return f"{builder}_{sheet}.xlsx"


def render_xlsx_report(
    host: GridViewHost,
    ctx: ExportContextLike,
    entry: XlsxExportEntry,
) -> tuple[XlsxReport, GridViewExportPayload]:
    from grid_view_spec.export.xlsx import report_from_print_context

    job = _build_job(entry.builder, host, ctx)
    if job.prebuilt_xlsx is not None:
        payload = GridViewExportPayload(
            spec=job.spec,
            rows=tuple(job.rows) if isinstance(job.rows, Sequence) else (),
            title=ctx.subtitle or job.spec.id,
            subtitle=ctx.subtitle,
        )
        return job.prebuilt_xlsx, payload
    payload = build_export_job_payload(
        host,
        ctx,
        job,
    )
    if payload.resolved is None or payload.table is None:
        msg = "XLSX export requires a resolved simple table block"
        raise ExportTableNotFoundError(msg)
    report = report_from_print_context(
        payload.table,
        sheet_name=payload.spec.id or "Data",
        meta_lines=payload.meta_lines,
    )
    return report, payload
