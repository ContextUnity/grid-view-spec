"""HTTP file responses for Django export views."""

from __future__ import annotations

from django.conf import settings
from django.http import HttpResponse
from grid_view_spec.export.pdf.backends import UrlFetcher
from grid_view_spec.hosts.export import ExportFile, content_disposition, pdf_file


def export_file_response(file: ExportFile, *, disposition: str) -> HttpResponse:
    response = HttpResponse(file.content, content_type=file.content_type)
    response["Content-Disposition"] = content_disposition(disposition, file.filename)
    return response


def pdf_engine() -> str:
    return str(getattr(settings, "GRID_VIEW_PDF_BACKEND", "weasyprint"))


def pdf_response_from_html(
    html: str, filename: str, *, url_fetcher: UrlFetcher | None = None
) -> HttpResponse:
    file = pdf_file(html, filename, backend=pdf_engine(), url_fetcher=url_fetcher)
    return export_file_response(file, disposition="inline")
