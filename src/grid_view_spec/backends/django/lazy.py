"""Django request types for the lazy block loaders of :mod:`grid_view_spec.hosts.lazy`."""

from __future__ import annotations

from collections.abc import Callable

from django.http import HttpRequest
from grid_view_spec.hosts import lazy
from grid_view_spec.hosts.lazy import (
    LazyPage,
    LazyPageLoaderNotFoundError,
    clear_lazy_page_loaders,
    get_lazy_page_loader,
)
from grid_view_spec.types.host import GridViewHost

__all__ = [
    "LazyPageLoaderFn",
    "LazyPageLoaderNotFoundError",
    "clear_lazy_page_loaders",
    "get_lazy_page_loader",
    "register_lazy_page_loader",
    "resolve_lazy_block",
]

LazyPageLoaderFn = Callable[[GridViewHost, HttpRequest], LazyPage]


def register_lazy_page_loader(page_id: str, loader: LazyPageLoaderFn) -> None:
    """Register ``GET /lazy/?page=<page_id>&block_id=…`` data resolver."""

    def load(host: GridViewHost, request: object) -> LazyPage:
        if not isinstance(request, HttpRequest):
            raise TypeError(f"lazy page loader {page_id!r} requires a Django request")
        return loader(host, request)

    lazy.register_lazy_page_loader(page_id, load)


def resolve_lazy_block(host: GridViewHost, request: HttpRequest) -> LazyPage:
    """Resolve spec, rows, and target block id from request query params."""
    return lazy.resolve_lazy_block(
        host,
        request,
        page_id=request.GET.get("page") or "",
        block_id=request.GET.get("block_id") or "",
    )
