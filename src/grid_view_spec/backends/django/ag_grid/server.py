"""Read the parameters of a row request that AG Grid sends."""

from __future__ import annotations

from dataclasses import dataclass, replace

from django.conf import settings
from django.core.exceptions import BadRequest
from django.http import HttpRequest
from grid_view_spec.backends.django.search import BadQueryError
from grid_view_spec.search.plan import InvalidQueryError, QueryPlan, parse_query
from grid_view_spec.types.table_v2 import GridViewTable

_MAX_END_ROW = 2_147_483_647  # a larger offset overflows in some databases


@dataclass(frozen=True)
class InfiniteGridParams:
    """One row request: a range of rows and the plan that chooses and orders them."""

    start_row: int
    end_row: int
    visible_cols: tuple[str, ...]
    plan: QueryPlan
    action: str | None = None
    action_field: str | None = None


def _int_param(request: HttpRequest, name: str, default: int) -> int:
    try:
        return int(request.GET.get(name, default))
    except ValueError as exc:
        raise BadRequest(f"{name}: not an integer") from exc


def parse_infinite_params(
    request: HttpRequest,
    table: GridViewTable,
    *,
    default_page_size: int = 100,
    max_page_size: int = 1000,
) -> InfiniteGridParams:
    """Read a row request for ``table``; the search box searches its visible columns.

    Bad input raises ``BadRequest``, which Django answers with 400. ``max_page_size`` limits the
    rows of one request, because a client could otherwise read a whole table at once.
    """
    start_row = _int_param(request, "startRow", 0)
    end_row = _int_param(request, "endRow", start_row + default_page_size)
    if not 0 <= start_row <= end_row <= _MAX_END_ROW or end_row - start_row > max_page_size:
        raise BadRequest(f"startRow, endRow: not a range of at most {max_page_size} rows")
    names = request.GET.get("cols", "").split(",")
    visible_cols = tuple(name.strip() for name in names if name.strip())
    visible = tuple(column for column in table.columns if column.id in visible_cols)
    try:
        plan = parse_query(
            replace(table, backend="ag_grid"),  # whose filters are in ``filters``
            request.GET.dict(),
            locale=settings.LANGUAGE_CODE,
            search_columns=visible or None,
        )
    except InvalidQueryError as exc:
        raise BadQueryError(str(exc)) from exc
    action = request.GET.get("action") or None
    action_field = request.GET.get("field") or None

    return InfiniteGridParams(
        start_row=start_row,
        end_row=end_row,
        visible_cols=visible_cols,
        plan=plan,
        action=action,
        action_field=action_field,
    )
