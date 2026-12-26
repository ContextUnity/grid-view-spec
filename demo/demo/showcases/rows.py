"""In-memory row querying shared by the server-side table examples.

A real host does this in its ORM. The demo keeps rows in memory, so these
helpers read the request with the package's parser and apply it to plain dicts,
so the browser, the server, and the exports agree on matches.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence

from django.conf import settings
from django.core.exceptions import BadRequest
from django.http import QueryDict
from grid_view_spec.search import InvalidQueryError, parse_query, select_rows
from grid_view_spec.types.table_v2 import GridViewColumn, GridViewTable

from demo.data import get_products

Row = Mapping[str, object]

AVAILABILITY_LABELS = {"in_stock": "In stock", "low_stock": "Low stock", "out_of_stock": "Out of stock"}
AVAILABILITY_BADGES = {"In stock": "badge-green", "Low stock": "badge-amber", "Out of stock": "badge-red"}
AVAILABILITY_BADGE_EXTRA = {"badges": AVAILABILITY_BADGES}


def product_rows() -> tuple[dict[str, object], ...]:
    """Shared products with a row ``id`` and a readable availability value."""
    return tuple(
        {**product, "id": product["sku"], "availability": AVAILABILITY_LABELS[product["availability"]]}
        for product in get_products()
    )


def filter_grid_rows(
    rows: Sequence[Row],
    params: QueryDict,
    *,
    columns: Sequence[GridViewColumn],
    toolbar_params: Mapping[str, str],
    skip_column: str = "",
) -> list[Row]:
    """Rows of an AG Grid datasource request, filtered and sorted.

    ``skip_column`` leaves that column's own filter out, which is what a
    set-filter dictionary needs to count reachable values.
    """
    result = list(rows)
    for param, field in toolbar_params.items():
        selected = {item for item in params.get(param, "").split(",") if item}
        if selected:
            result = [row for row in result if str(row[field]) in selected]
    table = GridViewTable(id="rows", backend="ag_grid", columns=tuple(columns))
    try:
        plan = parse_query(table, params.dict(), locale=settings.LANGUAGE_CODE)
    except InvalidQueryError as exc:
        raise BadRequest(str(exc)) from exc
    return list(select_rows(result, plan.without(skip_column) if skip_column else plan))


def grid_block(rows: Sequence[Row], params: QueryDict, *, default_size: int = 100) -> dict[str, object]:
    """Slice one block; ``lastRow`` is the filtered total, as the row model expects."""
    try:
        start = max(0, int(params.get("startRow", "0")))
        end = max(start, int(params.get("endRow", str(start + default_size))))
    except ValueError:
        start, end = 0, default_size
    return {"data": list(rows[start:end]), "lastRow": len(rows)}


def grid_dictionary(rows: Sequence[Row], field: str, order: Sequence[str] = ()) -> dict[str, object]:
    """Values and counts for one set filter, in ``order`` when the host has one."""
    counts = Counter(str(row[field]) for row in rows)
    values = [value for value in order if value in counts] or sorted(counts)
    return {"values": [{"value": value, "count": counts[value]} for value in values]}
