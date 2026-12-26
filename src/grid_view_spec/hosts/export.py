"""Export dispatch: from a request context and a registered builder to a downloadable file."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from importlib.util import find_spec
from typing import Generic, Self, TypeVar
from urllib.parse import quote

from grid_view_spec.export.context import ExportContextLike, normalize_query_params
from grid_view_spec.export.pdf.backends import UrlFetcher, get_pdf_backend
from grid_view_spec.export.pipeline import (
    default_pdf_filename,
    default_xlsx_filename,
    render_pdf_html,
    render_xlsx_report,
)
from grid_view_spec.export.registry import PdfExportEntry, XlsxExportEntry
from grid_view_spec.export.xlsx import XLSX_CONTENT_TYPE, get_xlsx_backend, render_xlsx_workbook
from grid_view_spec.types.export_context import EXPORT_COLS_PARAM, ExportRequestContext
from grid_view_spec.types.host import GridViewHost

RequestT = TypeVar("RequestT")

_EXTRAS = {"weasyprint": "pdf", "xlsxwriter": "xlsx", "openpyxl": "xlsx-all"}


class ExportLimitReachedError(Exception):
    """Raised when a visitor made too many exports in a short time."""


class ExportLibraryMissingError(RuntimeError):
    """Raised when the library of an export engine is not installed."""


def require_library(engine: str) -> None:
    """Check the library of a known engine before any work for the export."""
    if find_spec(engine) is None:
        raise ExportLibraryMissingError(
            f'This export needs {engine}: pip install "grid-view-spec[{_EXTRAS[engine]}]"'
        )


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


def content_disposition(kind: str, filename: str) -> str:
    """Return the header value for any file name; ``kind`` is ``inline`` or ``attachment``."""
    plain = re.sub(r'[^ -~]|["\\]', "_", filename)
    header = f'{kind}; filename="{plain}"'
    if plain == filename:
        return header
    return f"{header}; filename*=UTF-8''{quote(filename, safe='', errors='replace')}"


def render_pdf_document(
    host: GridViewHost, ctx: ExportContextLike, entry: PdfExportEntry
) -> tuple[str, str]:
    """Run a PDF builder; return the report HTML and the file name for :func:`pdf_file`."""
    html, payload = render_pdf_html(host, ctx, entry)
    return html, (entry.filename_fn or default_pdf_filename)(host, ctx, payload)


def pdf_file(
    html: str, filename: str, *, backend: str, url_fetcher: UrlFetcher | None = None
) -> ExportFile:
    """Write the PDF; only ``url_fetcher`` of the registered entry loads more than ``data:``."""
    content = get_pdf_backend(backend).render_html(html, url_fetcher=url_fetcher)
    return ExportFile(content, "application/pdf", filename)


def xlsx_file(
    host: GridViewHost, ctx: ExportContextLike, entry: XlsxExportEntry, *, engine: str
) -> ExportFile:
    """Run an XLSX builder; ``ExportTableNotFoundError`` means the spec has no simple table."""
    get_xlsx_backend(engine)  # an unknown engine fails before the builder runs
    require_library(engine)
    report, payload = render_xlsx_report(host, ctx, entry)
    filename = (entry.filename_fn or default_xlsx_filename)(host, ctx, payload)
    return ExportFile(render_xlsx_workbook(report, engine=engine), XLSX_CONTENT_TYPE, filename)
