"""In-memory row querying shared by the server-side table examples.

A real host does this in its ORM. The demo keeps rows in memory, so these
helpers apply the same request contract to plain dicts, reusing the package's
search engine so the browser, the server, and the exports agree on matches.
"""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Mapping, Sequence

from django.http import QueryDict
from grid_view_spec.search.contract import SearchProfile
from grid_view_spec.search.engine import (
    match_column_filter,
    match_set_filter,
    match_toolbar_query,
)
from grid_view_spec.types.table_v2 import GridViewColumn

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


def search_rows(rows: Sequence[Row], query: str, columns: Sequence[GridViewColumn]) -> list[Row]:
    """Toolbar smart search over the given columns, including ``label:term`` scoping."""
    query = query.strip()
    if not query:
        return list(rows)
    meta = [{"key": column.field or column.id, "label": str(column.label)} for column in columns if column.searchable]
    matched = []
    for row in rows:
        cells = {item["key"]: str(row.get(item["key"], "")) for item in meta}
        if match_toolbar_query(
            " ".join(cells.values()), query, cells=tuple(cells.values()), cells_by_key=cells, columns=meta
        ):
            matched.append(row)
    return matched


def _json_param(params: QueryDict, name: str, default: object) -> object:
    try:
        return json.loads(params.get(name, "") or "null") or default
    except json.JSONDecodeError:
        return default


def _matches_column_filter(value: object, model: object, *, numeric: bool) -> bool:
    """Apply one AG Grid column filter model: a set filter or a smart expression."""
    if not isinstance(model, dict):
        return True
    text = "" if value is None else str(value)
    if model.get("filterType") == "cm-expr":
        mode = model.get("mode")
        if mode in ("empty", "non_empty"):
            return (text == "") == (mode == "empty")
        expr = model.get("expr")
        if not isinstance(expr, str) or not expr.strip():
            return True
        profile = SearchProfile.NUMERIC if numeric else SearchProfile.TEXT
        return match_column_filter(text, expr, profile=profile)
    return match_set_filter(text, model)


def filter_grid_rows(
    rows: Sequence[Row],
    params: QueryDict,
    *,
    columns: Sequence[GridViewColumn],
    toolbar_params: Mapping[str, str],
    skip_column: str = "",
) -> list[Row]:
    """Filter rows the way an AG Grid infinite datasource request asks for.

    Order: toolbar filter params, column filter models (``filters``), then the
    smart search query (``q``). ``skip_column`` leaves that column's own filter
    out, which is what a set-filter dictionary needs to count reachable values.
    """
    result = list(rows)
    for param, field in toolbar_params.items():
        selected = {item for item in params.get(param, "").split(",") if item}
        if selected:
            result = [row for row in result if str(row[field]) in selected]
    by_id = {column.id: column for column in columns}
    models = _json_param(params, "filters", {})
    if isinstance(models, dict):
        for column_id, model in models.items():
            column = by_id.get(column_id)
            if column is None or column_id == skip_column:
                continue
            field = column.field or column.id
            numeric = column.type in ("number", "currency")
            result = [row for row in result if _matches_column_filter(row.get(field), model, numeric=numeric)]
    return search_rows(result, params.get("q", ""), columns)


def sort_grid_rows(rows: list[Row], params: QueryDict, *, columns: Sequence[GridViewColumn]) -> list[Row]:
    """Apply the first entry of AG Grid's sort model."""
    sort_model = _json_param(params, "sort", [])
    if isinstance(sort_model, list) and sort_model and isinstance(sort_model[0], dict):
        column = next((item for item in columns if item.id == sort_model[0].get("colId") and item.sortable), None)
        if column is not None:
            field = column.field or column.id
            return sorted(rows, key=lambda row: row[field], reverse=sort_model[0].get("sort") == "desc")
    return rows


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
