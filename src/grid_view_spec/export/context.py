"""Framework-agnostic export context contract for host adapters."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Protocol, TypeAlias

from grid_view_spec.types.export_context import EXPORT_COLS_PARAM

QueryParamScalar: TypeAlias = str | int | float | bool
QueryParamValue: TypeAlias = QueryParamScalar | Sequence[QueryParamScalar]


class ExportContextLike(Protocol):
    """Structural export context contract for host adapters."""

    @property
    def query(self) -> Mapping[str, str]: ...

    @property
    def subtitle(self) -> str: ...

    @property
    def title(self) -> str: ...

    @property
    def table_id(self) -> str: ...

    @property
    def builder(self) -> str: ...

    def builder_key(self) -> str: ...

    def search_query(self) -> str: ...

    def export_col_ids(self, *, param: str = EXPORT_COLS_PARAM) -> tuple[str, ...]: ...

    def filter_param(self, param: str) -> str: ...

    def column_filters_raw(self) -> str: ...


def _coerce_query_scalar(value: QueryParamValue) -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        return str(value)
    if isinstance(value, (list, tuple)):
        if not value:
            return ""
        return _coerce_query_scalar(value[0])
    return ""


def normalize_query_params(query: Mapping[str, QueryParamValue]) -> dict[str, str]:
    """Coerce request query mapping to ``str`` values."""
    normalized: dict[str, str] = {}
    for key, value in query.items():
        normalized[key] = _coerce_query_scalar(value)
    return normalized
