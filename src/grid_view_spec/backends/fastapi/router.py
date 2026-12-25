"""FastAPI mount helpers."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Protocol

from starlette.requests import Request
from starlette.responses import HTMLResponse

from grid_view_spec.backends.starlette.routes import render_page_html
from grid_view_spec.types.json import RowDict
from grid_view_spec.types.spec import GridViewSpec


class _RouteCapable(Protocol):
    def add_api_route(
        self,
        path: str,
        endpoint: Callable[..., object],
        *,
        methods: list[str],
        response_class: type[HTMLResponse] = HTMLResponse,
    ) -> None: ...


def mount_page(
    router: _RouteCapable,
    path: str,
    *,
    spec: GridViewSpec,
    rows: Sequence[RowDict] | Callable[[], Sequence[RowDict]] = (),
) -> None:
    # FastAPI reads the signature: an untyped parameter would become a required query field.
    async def endpoint(request: Request) -> HTMLResponse:
        return HTMLResponse(await render_page_html(request, spec, rows))

    router.add_api_route(
        path,
        endpoint,
        methods=["GET"],
        response_class=HTMLResponse,
    )
