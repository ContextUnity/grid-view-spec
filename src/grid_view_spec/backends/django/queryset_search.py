"""Django ORM queryset search — smart and simple toolbar semantics."""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Protocol, Self, TypeVar

from django.db.models import Q
from grid_view_spec.backends.django.ag_grid.server import build_expr_q
from grid_view_spec.search.column_scope import (
    ColumnSearchMeta,
    column_keys_for_hint,
    parse_scoped_term,
)
from grid_view_spec.search.smart import SmartAndTerm, tokenize_smart_query
from grid_view_spec.search.term_match import is_numeric_expression, term_is_expression
from grid_view_spec.types.table_v2 import GridViewColumn

__all__ = [
    "QuerySetLike",
    "apply_column_queryset_search",
    "apply_simple_queryset_search",
    "apply_smart_queryset_search",
]


class SupportsFilter(Protocol):
    def filter(self, q: Q) -> Self: ...


QuerySetLike = TypeVar("QuerySetLike", bound=SupportsFilter)


def apply_simple_queryset_search(
    qs: QuerySetLike,
    query: str,
    *,
    fields: Sequence[str],
) -> QuerySetLike:
    """AND-combine whitespace/comma-separated terms; each term ORs across *fields*."""
    q = query.strip()
    if not q or not fields:
        return qs
    terms = [term for term in q.replace(",", " ").split() if term]
    combined = Q()
    for term in terms:
        term_q = Q()
        for field in fields:
            term_q |= Q(**{f"{field}__icontains": term})
        combined &= term_q
    return qs.filter(combined)


def _term_spaced_regex(term: str) -> str:
    chars = [re.escape(c) for c in term if not c.isspace()]
    if not chars:
        return ""
    return r"\s*".join(chars)


def _term_or_fields(term: str, fields: tuple[str, ...]) -> Q:
    combined = Q()
    for field in fields:
        combined |= Q(**{f"{field}__icontains": term})
    return combined


def _term_or_fields_space_insensitive(term: str, fields: tuple[str, ...]) -> Q:
    pattern = _term_spaced_regex(term.strip())
    if not pattern:
        return Q(pk__in=[])
    combined = Q()
    for field in fields:
        combined |= Q(**{f"{field}__iregex": pattern})
    return combined


_NO_ROWS = Q(pk__in=[])


@dataclass(frozen=True, slots=True)
class _SearchColumn:
    meta: ColumnSearchMeta
    path: str
    numeric: bool


def _search_columns(
    columns: Sequence[GridViewColumn], field_map: Mapping[str, str] | None
) -> tuple[_SearchColumn, ...]:
    """Searchable columns with their ORM path; *field_map* drops the columns it omits."""
    known = [col for col in columns if field_map is None or col.id in field_map]
    return tuple(
        _SearchColumn(
            meta={"key": col.id, "label": col.label},
            path=field_map[col.id] if field_map is not None else col.field or col.id,
            numeric=col.type in ("number", "currency"),
        )
        for col in [col for col in known if col.searchable] or known
    )


def _scope_columns(
    term: str, columns: tuple[_SearchColumn, ...]
) -> tuple[tuple[_SearchColumn, ...], str, bool]:
    """Columns one term searches, the term without its ``label:``, and whether it had one."""
    metas = [col.meta for col in columns]
    hint, inner = parse_scoped_term(term, metas)
    if hint is None:
        return columns, inner, False
    keys = column_keys_for_hint(hint, metas)
    return tuple(col for col in columns if col.meta["key"] in keys), inner, True


def _any_column_q(
    columns: tuple[_SearchColumn, ...], lookup: Callable[[_SearchColumn], Q | None]
) -> Q:
    """OR of *lookup* over *columns*; a NULL value is no match, so its negation is one."""
    combined = Q()
    for col in columns:
        condition = lookup(col)
        if condition is not None:
            combined |= condition & Q(**{f"{col.path}__isnull": False})
    return combined or _NO_ROWS


def _numeric_terms_q(terms: Sequence[str], columns: tuple[_SearchColumn, ...]) -> Q:
    """Rows where one numeric column satisfies every expression in *terms*."""

    def lookup(col: _SearchColumn) -> Q | None:
        combined = Q()
        for term in terms:
            condition = build_expr_q(col.path, term, numeric=True) if col.numeric else None
            if condition is None:
                return None
            combined &= condition
        return combined

    return _any_column_q(columns, lookup)


def _column_term_q(term: str, columns: tuple[_SearchColumn, ...], *, quoted: bool) -> Q:
    """Translate one term without its scope, as ``match_query_term`` reads it."""
    if quoted:
        return _any_column_q(columns, lambda col: _term_or_fields(term, (col.path,)))
    if len(term) > 1 and term[0] == "!":
        return ~_column_term_q(term[1:].strip(), columns, quoted=False)
    if is_numeric_expression(term):
        return _numeric_terms_q((term,), columns)
    if term_is_expression(term):
        if not term.strip("%^$ "):
            return _NO_ROWS
        return _any_column_q(columns, lambda col: build_expr_q(col.path, term))
    if " " in term:
        return _any_column_q(columns, lambda col: _term_or_fields(term, (col.path,)))
    return _any_column_q(columns, lambda col: _term_or_fields_space_insensitive(term, (col.path,)))


def _column_group_q(and_terms: Sequence[SmartAndTerm], columns: tuple[_SearchColumn, ...]) -> Q:
    """AND one group; its unscoped numeric expressions must hold for the same column."""
    combined = Q()
    same_column: list[str] = []
    for item in and_terms:
        if not item["term"].strip():
            continue
        if item["quoted"]:
            term_filter = _column_term_q(item["term"], columns, quoted=True)
        else:
            scoped, inner, has_scope = _scope_columns(item["term"], columns)
            if not (has_scope or item["exclude"]) and is_numeric_expression(inner):
                same_column.append(inner)
                continue
            term_filter = _column_term_q(inner, scoped, quoted=False)
        combined &= ~term_filter if item["exclude"] else term_filter
    if same_column:
        combined &= _numeric_terms_q(same_column, columns)
    return combined


def apply_column_queryset_search(
    qs: QuerySetLike,
    query: str,
    *,
    columns: Sequence[GridViewColumn],
    field_map: Mapping[str, str] | None = None,
) -> QuerySetLike:
    """Filter *qs* with the full toolbar syntax over the searchable *columns*."""
    search_columns = _search_columns(columns, field_map)
    if not query.strip() or not search_columns:
        return qs
    outer = Q()
    for and_terms in tokenize_smart_query(query):
        outer |= _column_group_q(and_terms, search_columns)
    return qs.filter(outer) if outer else qs


def apply_smart_queryset_search(
    qs: QuerySetLike,
    query: str,
    *,
    fields: tuple[str, ...] | list[str],
    term_q: Callable[[str], Q] | None = None,
) -> QuerySetLike:
    """Filter *qs*: ``/`` or ``\\`` OR groups; ``+`` AND tokens inside each group."""
    field_list = tuple(fields)
    if not query.strip() or not field_list:
        return qs

    groups = tokenize_smart_query(query)

    def term_filter(term: str, *, quoted: bool) -> Q:
        if term_q is not None:
            return term_q(term)
        if quoted or " " in term or term_is_expression(term):
            return _term_or_fields(term, field_list)
        return _term_or_fields_space_insensitive(term, field_list)

    if not groups:
        return qs.filter(term_filter(query.strip(), quoted=False))

    outer = Q()
    for and_terms in groups:
        if not and_terms:
            continue
        inner = Q()
        for item in and_terms:
            term = item["term"]
            if not term:
                continue
            q = term_filter(term, quoted=item["quoted"])
            if item["exclude"]:
                inner &= ~q
            else:
                inner &= q
        if inner:
            outer |= inner
    if not outer:
        return qs
    return qs.filter(outer)
