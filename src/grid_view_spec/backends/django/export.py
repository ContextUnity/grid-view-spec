"""Django request adapter for export pipelines."""

from __future__ import annotations

from dataclasses import dataclass

from django.http import HttpRequest
from grid_view_spec.hosts.export import RequestExportContext


@dataclass(frozen=True, slots=True)
class DjangoExportContext(RequestExportContext[HttpRequest]):
    """Export context with the originating Django request."""

    @classmethod
    def from_request(
        cls,
        request: HttpRequest,
        *,
        table_id: str = "",
    ) -> DjangoExportContext:
        return cls.from_params(request, dict(request.GET.lists()), table_id=table_id)
