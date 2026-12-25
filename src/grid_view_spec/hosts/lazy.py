"""Lazy block page loaders: one registry and one resolver for every host."""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Sequence

from grid_view_spec.hosts.base import require_sync_result
from grid_view_spec.types.host import GridViewHost
from grid_view_spec.types.json import RowDict
from grid_view_spec.types.spec import GridViewSpec
from grid_view_spec.validate.refs import build_block_index

LazyPage = tuple[GridViewSpec, Sequence[RowDict], str]
# The registry is shared by every host, so a loader receives the request as ``object``.
# Only ASGI hosts accept an asynchronous loader.
LazyPageLoaderFn = Callable[[GridViewHost, object], LazyPage | Awaitable[LazyPage]]


class LazyPageLoaderNotFoundError(LookupError):
    """Raised when a lazy page loader key is unknown."""


class LazyRequestError(ValueError):
    """Raised when a lazy request is invalid; the text is the answer for the client."""


_LOADERS: dict[str, LazyPageLoaderFn] = {}


def register_lazy_page_loader(page_id: str, loader: LazyPageLoaderFn) -> None:
    _LOADERS[page_id] = loader


def get_lazy_page_loader(page_id: str) -> LazyPageLoaderFn:
    if page_id not in _LOADERS:
        raise LazyPageLoaderNotFoundError(f"Unknown lazy page loader: {page_id!r}")
    return _LOADERS[page_id]


def clear_lazy_page_loaders() -> None:
    _LOADERS.clear()


def requested_lazy_page_loader(page_id: str) -> LazyPageLoaderFn:
    """Return the loader that a request names."""
    page_id = page_id.strip()
    if not page_id:
        raise LazyRequestError("missing page query parameter")
    return get_lazy_page_loader(page_id)


def select_lazy_block(page: LazyPage, block_id: str) -> LazyPage:
    """Check the target block id; an empty ``block_id`` takes the loader's default."""
    spec, rows, default_block_id = page
    target_block_id = block_id.strip() or default_block_id
    if not target_block_id:
        raise LazyRequestError("lazy request requires block_id query parameter")
    if target_block_id not in build_block_index(spec):
        raise LazyRequestError(f"unknown block_id: {target_block_id!r}")
    return spec, rows, target_block_id


def resolve_lazy_block(
    host: GridViewHost, request: object, *, page_id: str, block_id: str
) -> LazyPage:
    """Resolve spec, rows, and target block id with a synchronous loader."""
    loader = requested_lazy_page_loader(page_id)
    try:
        page = loader(host, request)
    except ValueError as exc:
        raise LazyRequestError(str(exc)) from exc
    page = require_sync_result(page, f"lazy page loader {page_id.strip()!r}")
    return select_lazy_block(page, block_id)
