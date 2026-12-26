"""One typed plan of the search, the column filters, and the sort of one grid."""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Literal

from grid_view_spec.search.cells import column_locale, is_empty_cell_value, is_number_column
from grid_view_spec.search.syntax import (
    COMPARISONS,
    NumberRange,
    SmartAndTerm,
    read_range,
    split_scope,
    tokenize_smart_query,
)
from grid_view_spec.types.export_context import COL_FILTERS_PARAM, Q_PARAM
from grid_view_spec.types.numbers import read_float
from grid_view_spec.types.table_v2 import GridViewColumn, GridViewTable
from grid_view_spec.types.wire import is_object_dict, is_object_list

# ``word`` ignores spaces; the other text kinds compare them.
TermKind = Literal["word", "phrase", "exact", "starts", "ends", "number", "values", "empty"]
PlanState = Literal["ready", "incomplete", "not_allowed"]


class InvalidQueryError(ValueError):
    """The request holds a value of the wrong type, which no user can type."""


@dataclass(frozen=True, slots=True)
class Term:
    """One condition on the cells of ``columns``; ``exclude`` turns it around.

    ``text`` is as the user typed it. ``named`` means that the query chose the columns; else they
    are all of the search.
    """

    kind: TermKind
    columns: tuple[GridViewColumn, ...]
    exclude: bool = False
    text: str = ""
    numbers: NumberRange = NumberRange()
    values: frozenset[str] = frozenset()
    named: bool = False


@dataclass(frozen=True, slots=True)
class Filter:
    """A row must meet every term of one alternative. The toolbar search has no ``column_id``."""

    alternatives: tuple[tuple[Term, ...], ...]
    column_id: str = ""


@dataclass(frozen=True, slots=True)
class Sort:
    column: GridViewColumn
    descending: bool = False


@dataclass(frozen=True, slots=True)
class QueryPlan:
    """What a grid asks for. A filter that is unfinished or not allowed is only in ``state``."""

    filters: tuple[Filter, ...] = ()
    sort: tuple[Sort, ...] = ()
    state: PlanState = "ready"
    locale: str = ""

    def without(self, column_id: str) -> QueryPlan:
        """The plan without the filter of one column, for the list of its values."""
        return replace(self, filters=tuple(f for f in self.filters if f.column_id != column_id))


class _NotReadyError(Exception):
    def __init__(self, state: PlanState) -> None:
        super().__init__(state)
        self.state: PlanState = state


def parse_query(
    table: GridViewTable,
    query: Mapping[str, str],
    *,
    locale: str = "",
    search_columns: Sequence[GridViewColumn] | None = None,
) -> QueryPlan:
    """Read the request state of ``table`` once.

    A simple table sends its column filters in ``col_q``, an AG Grid table in ``filters``.
    ``search_columns`` are the columns of the toolbar search, by default those of the table.
    """
    filters: list[Filter] = []
    states: set[PlanState] = set()

    def add(column_id: str, read: tuple[tuple[Term, ...], ...]) -> None:
        if read:
            filters.append(Filter(read, column_id))

    named = {col.field or col.id: col for col in table.columns} | {
        col.id: col for col in table.columns
    }
    param = "filters" if table.backend == "ag_grid" else COL_FILTERS_PARAM
    for key, entry in column_filter_entries(query.get(param), param).items():
        column = named.get(key.strip())
        if column is not None:
            try:
                add(column.id, _column_filter(column, entry, column_locale(column, locale)))
            except _NotReadyError as exc:
                states.add(exc.state)
    columns = table.columns if search_columns is None else tuple(search_columns)
    try:
        searchable = tuple(col for col in columns if col.searchable) or columns
        add("", _alternatives(query.get(Q_PARAM) or "", searchable, locale))
    except _NotReadyError as exc:
        states.add(exc.state)
    return QueryPlan(
        filters=tuple(filters),
        sort=_sort(query.get("sort") or "", named),
        state="not_allowed" if "not_allowed" in states else "incomplete" if states else "ready",
        locale=locale,
    )


def _json(text: str, param: str) -> object:
    try:
        parsed: object = json.loads(text)
        # NaN and half of a character are no JSON, though the parser takes them.
        json.dumps(parsed, ensure_ascii=False, allow_nan=False).encode()
    except (ValueError, RecursionError) as exc:
        raise InvalidQueryError(f"{param}: invalid JSON") from exc
    return parsed


def column_filter_entries(text: str | None, param: str = COL_FILTERS_PARAM) -> dict[str, object]:
    """The filters of a request by column id, not read yet."""
    if not text or not text.strip():
        return {}
    entries = _json(text, param)
    if not is_object_dict(entries):
        raise InvalidQueryError(f"{param}: not an object")
    return {str(key): entry for key, entry in entries.items()}


def _sort(text: str, named: Mapping[str, GridViewColumn]) -> tuple[Sort, ...]:
    if not text.lstrip().startswith("["):
        return ()  # a page may have its own parameter of this name
    entries = _json(text, "sort")
    found: dict[str, Sort] = {}
    for entry in entries if is_object_list(entries) else ():
        column_id = entry.get("colId") if is_object_dict(entry) else None
        direction = entry.get("sort") if is_object_dict(entry) else None
        if not isinstance(column_id, str) or direction not in ("asc", "desc", None):
            raise InvalidQueryError("sort: not a list of columns with asc or desc")
        column = named.get(column_id)
        if column is not None and column.sortable and direction is not None:
            found.setdefault(column.id, Sort(column, descending=direction == "desc"))
    return tuple(found.values())


# The conditions of the text filter that AG Grid ships.
_TEXT_FILTERS: dict[str, tuple[TermKind, bool]] = {
    "contains": ("phrase", False),
    "notContains": ("phrase", True),
    "equals": ("exact", False),
    "notEqual": ("exact", True),
    "startsWith": ("starts", False),
    "endsWith": ("ends", False),
}


def _column_filter(
    column: GridViewColumn, entry: object, locale: str
) -> tuple[tuple[Term, ...], ...]:
    columns = (column,)
    if isinstance(entry, str):
        return _alternatives(entry, columns, locale, column)
    if entry is None or entry == {}:
        return ()
    if is_object_dict(entry):
        mode, values, text = entry.get("mode"), entry.get("values"), entry.get("expr")
        if mode in ("empty", "non_empty"):
            return ((Term("empty", columns, exclude=mode == "non_empty"),),)
        if is_object_list(values):
            chosen = frozenset(_chosen(column, item) for item in values) - {""}
            return ((Term("values", columns, values=chosen),),) if chosen or not values else ()
        if isinstance(text, str):
            return _alternatives(text, columns, locale, column)
        if entry.get("filterType") == "text":
            return _text_filter(column, entry.get("filter"), str(entry.get("type", "contains")))
    raise InvalidQueryError(f"{column.id}: not a filter of this column")


def _text_filter(
    column: GridViewColumn, text: object, condition: str
) -> tuple[tuple[Term, ...], ...]:
    if not isinstance(text, str) or condition not in _TEXT_FILTERS:
        raise InvalidQueryError(f"{column.id}: not a filter of this column")
    kind, exclude = _TEXT_FILTERS[condition]
    text = text.strip()
    return ((Term(kind, (column,), exclude, text),),) if text else ()


def _chosen(column: GridViewColumn, item: object) -> str:
    """One value of a value list as text, the way a cell shows it; ``""`` for an empty one."""
    if item is not None and not isinstance(item, (str, int, float)):
        raise InvalidQueryError(f"{column.id}: a value is neither text nor a number")
    return "" if is_empty_cell_value(item) else str(item).strip()


def _alternatives(
    query: str,
    columns: tuple[GridViewColumn, ...],
    locale: str,
    column: GridViewColumn | None = None,
) -> tuple[tuple[Term, ...], ...]:
    """Read ``query``; one ``column`` has no labels, and its type decides what is allowed."""
    if query.count('"') % 2:
        raise _NotReadyError("incomplete")
    groups = (
        _group([_term(item, columns, locale, column) for item in group], columns)
        for group in tokenize_smart_query(query)
    )
    return tuple(group for group in groups if group)


def _group(terms: Sequence[Term | None], columns: tuple[GridViewColumn, ...]) -> tuple[Term, ...]:
    """Join the conditions that one number of one cell must meet together: ``>10+<20``."""
    result: list[Term] = []
    joined: Term | None = None
    for term in terms:
        if term is None:
            continue
        if term.kind == "number" and not term.exclude and term.columns is columns:
            joined = (
                term if joined is None else replace(term, numbers=joined.numbers & term.numbers)
            )
        else:
            result.append(term)
    return (*result, joined) if joined else tuple(result)


def _term(
    item: SmartAndTerm,
    columns: tuple[GridViewColumn, ...],
    locale: str,
    column: GridViewColumn | None,
) -> Term | None:
    """Read one term; ``None`` for an empty one such as ``%%``."""
    text, exclude, quoted = item["term"].strip(), item["exclude"], item["quoted"]
    if quoted:
        term = Term("phrase", columns, exclude, text)
    else:
        everywhere = columns
        if column is None:
            columns, text = _scoped(text, columns)
        while len(text) > 1 and text[0] == "!":
            text, exclude = text[1:].strip(), not exclude
        if _is_unfinished(text, locale):
            raise _NotReadyError("incomplete")
        kind, text, numbers = _kind(text, locale)
        named = column is not None or columns is not everywhere
        numbers = numbers or NumberRange()
        term = Term(kind, columns, exclude, text, numbers, named=named)
    if term.kind != "number" and not term.text:
        return None
    is_wildcard = "%" in item["term"] and not quoted
    return term if column is None else _typed(term, column, locale, quoted, is_wildcard)


def _scoped(
    text: str, columns: tuple[GridViewColumn, ...]
) -> tuple[tuple[GridViewColumn, ...], str]:
    """The columns that a term names, or all of them, and the term without the name."""
    _, probe, has_scope = split_scope(f"{text}.", columns)
    if has_scope and probe == ".":
        raise _NotReadyError("incomplete")
    named, text, has_scope = split_scope(text, columns)
    return (named if has_scope else columns), text


def _typed(
    term: Term, column: GridViewColumn, locale: str, quoted: bool, is_wildcard: bool
) -> Term:
    """Check a term against the type of its column; a plain number there is an equality."""
    if term.kind == "number":
        allowed = column.filter is None or column.filter.type != "text"
    else:
        allowed = not is_number_column(column) or is_wildcard or term.kind in ("starts", "ends")
        number = None if allowed or quoted else read_float(term.text, locale)
        if number is not None:
            return replace(term, kind="number", text="", numbers=NumberRange(number, number))
    if not allowed:
        raise _NotReadyError("not_allowed")
    return term


def _is_unfinished(text: str, locale: str) -> bool:
    low, dots, high = text.partition("..")
    half = dots and (not low or not high) and read_float(low or high, locale) is not None
    return text in COMPARISONS or bool(half)


def _kind(text: str, locale: str) -> tuple[TermKind, str, NumberRange | None]:
    """Kind of a term, the text that it looks for, and its number condition."""
    if len(text) > 1 and text[0] == "^":
        return "starts", text[1:].strip(), None
    if len(text) > 1 and text[-1] == "$":
        return "ends", text[:-1].strip(), None
    numbers = read_range(text, locale)
    if numbers is not None:
        return "number", "", numbers
    if text[:1] == "%" and text[-1:] == "%":
        return "phrase", text[1:-1], None
    if text[:1] == "%":
        return "ends", text[1:], None
    if text[-1:] == "%":
        return "starts", text[:-1], None
    if " " in text or "%" in text:
        return "phrase", text, None
    return "word", text, None
