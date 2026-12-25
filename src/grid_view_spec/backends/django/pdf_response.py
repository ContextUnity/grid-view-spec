"""HTTP file responses for Django export views."""

from __future__ import annotations

from django.conf import settings
from django.http import HttpResponse
from grid_view_spec.hosts.export import ExportFile, pdf_file


def export_file_response(file: ExportFile, *, disposition: str) -> HttpResponse:
    response = HttpResponse(file.content, content_type=file.content_type)
    response["Content-Disposition"] = f'{disposition}; filename="{file.filename}"'
    return response


def pdf_response_from_html(html: str, filename: str) -> HttpResponse:
    backend_name = getattr(settings, "GRID_VIEW_PDF_BACKEND", "weasyprint")
    return export_file_response(
        pdf_file(html, filename, backend=backend_name), disposition="inline"
    )
