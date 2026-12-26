"""Parse AG-Grid infinite-model request params and apply filters/sort to querysets."""

from __future__ import annotations

import json
import math
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import TypeVar

from django.core.exceptions import BadRequest
from django.db.models import F, Model, Q, QuerySet
from django.http import HttpRequest
from grid_view_spec.search.term_match import (
    NUMERIC_OPS,
    parse_range_bounds,
    parse_search_number,
)
from grid_view_spec.types.json import (
    as_str_object_dict,
    is_json_object,
    json_object_list_from,
)
from grid_view_spec.types.wire import is_object_list
from grid_view_spec.wire_decode import check_wire_depth

_QS = TypeVar("_QS", bound=QuerySet[Model])

_MAX_END_ROW = 2_147_483_647  # a larger offset overflows in some databases


@dataclass(frozen=True)
class InfiniteGridParams:
    """Normalized query parameters from an AG-Grid infinite datasource fetch."""

    start_row: int
    end_row: int
    search_query: str
    visible_cols: tuple[str, ...]
    filters: dict[str, object]
    sort_model: list[dict[str, object]]
    action: str | None = None
    action_field: str | None = None


def _int_param(request: HttpRequest, name: str, default: int) -> int:
    try:
        return int(request.GET.get(name, default))
    except ValueError as exc:
        raise BadRequest(f"{name}: not an integer") from exc


def _finite(number: str) -> float:
    value = float(number)
    if not math.isfinite(value):
        raise ValueError(f"{number} is not a finite number")
    return value


def _json_param(request: HttpRequest, name: str) -> object:
    """Return the JSON value of a parameter, or ``None`` without one."""
    text = request.GET.get(name)
    if not text:
        return None
    try:
        value: object = json.loads(text, parse_constant=_finite, parse_float=_finite)
        check_wire_depth(value)  # Django fails on less nesting than the JSON parser accepts
        return value
    except (ValueError, RecursionError) as exc:  # bad syntax, huge integer, deep nesting
        raise BadRequest(f"{name}: invalid JSON") from exc


def parse_infinite_params(
    request: HttpRequest,
    *,
    default_page_size: int = 100,
    max_page_size: int = 1000,
) -> InfiniteGridParams:
    """Read standard infinite-grid GET params from *request*.

    Bad input raises ``BadRequest``, which Django answers with 400. ``max_page_size`` limits the
    rows of one request, because a client could otherwise read a whole table at once.
    """
    start_row = _int_param(request, "startRow", 0)
    end_row = _int_param(request, "endRow", start_row + default_page_size)
    if not 0 <= start_row <= end_row <= _MAX_END_ROW or end_row - start_row > max_page_size:
        raise BadRequest(f"startRow, endRow: not a range of at most {max_page_size} rows")
    search_query = request.GET.get("q", "").strip()
    visible_cols_str = request.GET.get("cols", "")
    visible_cols = tuple(c.strip() for c in visible_cols_str.split(",") if c.strip())

    filters = _json_param(request, "filters")
    if filters is not None and not is_json_object(filters):
        raise BadRequest("filters: not an object")
    sort = _json_param(request, "sort")
    sort_model = [dict[str, object](item) for item in json_object_list_from(sort)]
    if sort is not None and (not is_object_list(sort) or len(sort_model) != len(sort)):
        raise BadRequest("sort: not a list of objects")

    action = request.GET.get("action") or None
    action_field = request.GET.get("field") or None

    return InfiniteGridParams(
        start_row=start_row,
        end_row=end_row,
        search_query=search_query,
        visible_cols=visible_cols,
        filters=as_str_object_dict(filters),
        sort_model=sort_model,
        action=action,
        action_field=action_field,
    )


FilterValueFormatter = Callable[[str, object], object]


def apply_grid_filters(
    qs: _QS,
    filters: Mapping[str, object],
    field_map: Mapping[str, str],
    *,
    format_filter_value: FilterValueFormatter | None = None,
) -> _QS:
    """Apply AG-Grid ``filterModel`` entries to *qs* using *field_map* (colId → ORM path)."""
    for col_id, rules in filters.items():
        if col_id not in field_map:
            continue
        rule_map = as_str_object_dict(rules)
        if not rule_map:
            continue
        db_field = field_map[col_id]

        mode = rule_map.get("mode")
        if mode == "empty":
            qs = qs.filter(empty_field_q(db_field, numeric=bool(rule_map.get("numeric"))))
            continue
        if mode == "non_empty":
            qs = qs.exclude(empty_field_q(db_field, numeric=bool(rule_map.get("numeric"))))
            continue

        values = rule_map.get("values")
        if is_object_list(values):
            target_vals: list[object] = []
            for val in values:
                if format_filter_value is not None:
                    target_vals.append(format_filter_value(col_id, val))
                else:
                    target_vals.append(val)
            qs = qs.filter(**{f"{db_field}__in": target_vals})
            continue

        if rule_map.get("filterType") == "cm-expr":
            expr = str(rule_map.get("expr", "")).strip()
            if expr:
                expr_q = build_expr_q(db_field, expr, numeric=bool(rule_map.get("numeric")))
                if expr_q is not None:
                    qs = qs.filter(expr_q)
            continue

        if rule_map.get("filterType") == "text":
            operator = str(rule_map.get("type", "contains"))
            f_val = rule_map.get("filter", "")
            if not f_val:
                continue
            lookup = _text_lookup(db_field, operator)
            if lookup is None:
                continue
            if operator == "notContains":
                qs = qs.exclude(**{lookup: f_val})
            elif operator == "notEqual":
                qs = qs.exclude(**{lookup: f_val})
            else:
                qs = qs.filter(**{lookup: f_val})
    return qs


def apply_grid_sort(
    qs: _QS,
    sort_model: Sequence[Mapping[str, object]],
    field_map: Mapping[str, str],
    *,
    tie_breaker: str = "-id",
) -> _QS:
    """Apply the first AG-Grid sort model entry to *qs*."""
    if not sort_model:
        return qs
    first = sort_model[0]
    ui_col = str(first.get("colId", ""))
    direction = str(first.get("sort", "asc"))
    db_field = field_map.get(ui_col)
    if not db_field:
        return qs
    f_obj = F(db_field)
    if direction == "desc":
        f_obj = f_obj.desc(nulls_last=True)
    else:
        f_obj = f_obj.asc(nulls_last=True)
    return qs.order_by(f_obj, tie_breaker)


def empty_field_q(db_field: str, *, numeric: bool = False) -> Q:
    """Values treated as empty: null always; 0 for numeric columns, else blank/dash.

    Comparing a numeric column against ``""``/``"-"`` raises a DB type error, so
    numeric columns use ``isnull`` + ``= 0`` instead.
    """
    if numeric:
        return Q(**{f"{db_field}__isnull": True}) | Q(**{db_field: 0})
    return Q(**{f"{db_field}__isnull": True}) | Q(**{db_field: ""}) | Q(**{db_field: "-"})


def _text_lookup(db_field: str, operator: str) -> str | None:
    mapping = {
        "contains": f"{db_field}__icontains",
        "notContains": f"{db_field}__icontains",
        "equals": f"{db_field}__iexact",
        "notEqual": f"{db_field}__iexact",
        "startsWith": f"{db_field}__istartswith",
        "endsWith": f"{db_field}__iendswith",
    }
    return mapping.get(operator)


_NUMERIC_OP_LOOKUPS = {">": "__gt", ">=": "__gte", "<": "__lt", "<=": "__lte", "=": ""}


def build_expr_q(db_field: str, expr: str, *, numeric: bool = False) -> Q | None:
    """Translate a smart-search expression into an ORM ``Q`` for *db_field*.

    Mirrors the client matcher (``grid_view_spec.search.term_match``). Numeric
    comparison/range lookups are emitted only for ``numeric`` columns to avoid
    type-mismatch errors when comparing a text column against a number.
    """
    q = str(expr or "").strip()
    if not q:
        return None
    # Negation: !<expr>
    if len(q) > 1 and q[0] == "!":
        inner = build_expr_q(db_field, q[1:].strip(), numeric=numeric)
        return ~inner if inner is not None else None
    if numeric:
        bounds = parse_range_bounds(q)
        if bounds is not None:
            if not all(math.isfinite(bound) for bound in bounds):
                return None
            return Q(**{f"{db_field}__gte": bounds[0], f"{db_field}__lte": bounds[1]})
        for op in NUMERIC_OPS:
            if q.startswith(op):
                num = parse_search_number(q[len(op) :].strip())
                if num is None or not math.isfinite(num):
                    return None
                suffix = _NUMERIC_OP_LOOKUPS[op]
                return Q(**{db_field if suffix == "" else f"{db_field}{suffix}": num})
        num = parse_search_number(q)
        return Q(**{db_field: num}) if num is not None and math.isfinite(num) else None
    # Text operators (safe on text columns).
    if len(q) > 1 and q[0] == "^":
        return Q(**{f"{db_field}__istartswith": q[1:].strip()})
    if len(q) > 1 and q[-1] == "$":
        return Q(**{f"{db_field}__iendswith": q[:-1].strip()})
    if "%" in q:
        if q.startswith("%") and q.endswith("%") and len(q) >= 2:
            return Q(**{f"{db_field}__icontains": q[1:-1]})
        if q.startswith("%"):
            return Q(**{f"{db_field}__iendswith": q[1:]})
        if q.endswith("%"):
            return Q(**{f"{db_field}__istartswith": q[:-1]})
    return Q(**{f"{db_field}__icontains": q})
