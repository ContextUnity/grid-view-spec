"""Starlette routes for GridViewSpec pages."""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Sequence
from functools import partial

from grid_view_spec.backends.jinja2.renderer import render_html
from grid_view_spec.backends.starlette.host import StarletteGridViewHost
from grid_view_spec.types.json import RowDict
from grid_view_spec.types.spec import GridViewSpec


async def render_page_html(
    request: object,
    spec: GridViewSpec,
    rows: Sequence[RowDict] | Callable[[], Sequence[RowDict]],
) -> str:
    """Render ``spec`` for one request off the event loop."""
    host = StarletteGridViewHost(request)
    data = rows() if callable(rows) else rows
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(
        None,
        partial(render_html, spec, data, host=host),
    )


def page_route(
    spec: GridViewSpec,
    rows: Sequence[RowDict] | Callable[[], Sequence[RowDict]],
) -> Callable[[object], object]:
    async def handler(request: object) -> object:
        from starlette.responses import HTMLResponse

        return HTMLResponse(await render_page_html(request, spec, rows))

    return handler
