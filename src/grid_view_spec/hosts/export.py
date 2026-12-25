"""Export dispatch: from a request context and a registered builder to a downloadable file."""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import Generic, Self, TypeVar

from grid_view_spec.export.context import ExportContextLike, normalize_query_params
from grid_view_spec.export.pdf.backends import get_pdf_backend
from grid_view_spec.export.pipeline import (
    default_pdf_filename,
    default_xlsx_filename,
    render_pdf_html,
    render_xlsx_report,
)
from grid_view_spec.export.registry import GridViewExportJob, PdfExportEntry, XlsxExportEntry
from grid_view_spec.export.xlsx import XLSX_CONTENT_TYPE, render_xlsx_workbook
from grid_view_spec.hosts.base import require_sync_result
from grid_view_spec.types.export_context import EXPORT_COLS_PARAM, ExportRequestContext
from grid_view_spec.types.host import GridViewHost

RequestT = TypeVar("RequestT")


@dataclass(frozen=True, slots=True)
class RequestExportContext(Generic[RequestT]):
    """Export context that carries the originating framework request."""

    request: RequestT
    _base: ExportRequestContext = field(repr=False)

    @classmethod
    def from_params(
        cls, request: RequestT, params: Mapping[str, Sequence[str]], *, table_id: str = ""
    ) -> Self:
        """Build from multi-value parameters: ``query`` keeps the first value of a repeated key,
        ``subtitle``, ``title``, and ``builder`` the last one."""

        def last(name: str) -> str:
            return (params.get(name) or ("",))[-1].strip()

        return cls(
            request=request,
            _base=ExportRequestContext(
                query=normalize_query_params({k: values for k, values in params.items() if values}),
                subtitle=last("subtitle"),
                title=last("title"),
                table_id=table_id,
                builder=last("builder"),
            ),
        )

    @property
    def query(self) -> Mapping[str, str]:
        return self._base.query

    @property
    def subtitle(self) -> str:
        return self._base.subtitle

    @property
    def title(self) -> str:
        return self._base.title

    @property
    def table_id(self) -> str:
        return self._base.table_id

    @property
    def builder(self) -> str:
        return self._base.builder

    def builder_key(self) -> str:
        return self._base.builder_key()

    def search_query(self) -> str:
        return self._base.search_query()

    def export_col_ids(self, *, param: str = EXPORT_COLS_PARAM) -> tuple[str, ...]:
        return self._base.export_col_ids(param=param)

    def filter_param(self, param: str) -> str:
        return self._base.filter_param(param)

    def column_filters_raw(self) -> str:
        return self._base.column_filters_raw()


@dataclass(frozen=True, slots=True)
class ExportFile:
    content: bytes
    content_type: str
    filename: str


def _sync_builder(
    builder: Callable[
        [GridViewHost, ExportContextLike], GridViewExportJob | Awaitable[GridViewExportJob]
    ],
) -> Callable[[GridViewHost, ExportContextLike], GridViewExportJob]:
    def build(host: GridViewHost, ctx: ExportContextLike) -> GridViewExportJob:
        return require_sync_result(builder(host, ctx), f"export builder {ctx.builder_key()!r}")

    return build


def render_pdf_document(
    host: GridViewHost, ctx: ExportContextLike, entry: PdfExportEntry
) -> tuple[str, str]:
    """Run a PDF builder; return the report HTML and the file name for :func:`pdf_file`."""
    html, payload = render_pdf_html(host, ctx, replace(entry, builder=_sync_builder(entry.builder)))
    return html, (entry.filename_fn or default_pdf_filename)(host, ctx, payload)


def pdf_file(html: str, filename: str, *, backend: str) -> ExportFile:
    return ExportFile(get_pdf_backend(backend).render_html(html), "application/pdf", filename)


def xlsx_file(
    host: GridViewHost, ctx: ExportContextLike, entry: XlsxExportEntry, *, engine: str
) -> ExportFile:
    """Run an XLSX builder; ``ExportTableNotFoundError`` means the spec has no simple table."""
    report, payload = render_xlsx_report(
        host, ctx, replace(entry, builder=_sync_builder(entry.builder))
    )
    filename = (entry.filename_fn or default_xlsx_filename)(host, ctx, payload)
    return ExportFile(render_xlsx_workbook(report, engine=engine), XLSX_CONTENT_TYPE, filename)
