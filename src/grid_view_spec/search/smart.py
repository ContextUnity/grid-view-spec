"""Smart toolbar search — same semantics as ``GridView.parseSmartQuery`` / column filters."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping, Sequence
from typing import TypedDict

from grid_view_spec.search.column_scope import (
    ColumnSearchMeta,
    cells_for_scope,
    parse_scoped_term,
)
from grid_view_spec.search.term_match import (
    extract_numeric_values,
    has_smart_syntax,
    is_numeric_expression,
    match_column_expression,
    match_query_term,
    numeric_expr_matches_value,
    term_is_expression,
)

__all__ = [
    "SmartAndTerm",
    "has_smart_syntax",
    "match_smart_haystack",
    "parse_smart_query",
    "tokenize_smart_query",
]

_EXCLUDE_PREFIXES = ("-", "\u2212", "\u2013", "\u2014")


def _is_exclude_prefix(ch: str) -> bool:
    return ch in _EXCLUDE_PREFIXES


class SmartAndTerm(TypedDict):
    term: str
    exclude: bool
    quoted: bool


def _split_or_groups(raw: str) -> list[str]:
    groups: list[str] = []
    buf: list[str] = []
    in_quote = False
    for ch in raw:
        if ch == '"':
            in_quote = not in_quote
            buf.append(ch)
        elif not in_quote and ch in "/\\,":
            chunk = "".join(buf).strip()
            if chunk:
                groups.append(chunk)
            buf = []
        else:
            buf.append(ch)
    chunk = "".join(buf).strip()
    if chunk:
        groups.append(chunk)
    return groups


def parse_group_and_terms(group: str) -> list[SmartAndTerm]:
    """Parse one OR group into AND terms (``+``, ``-``, quoted literals)."""
    terms: list[SmartAndTerm] = []
    i = 0
    n = len(group)
    while i < n:
        while i < n and group[i].isspace():
            i += 1
        if i >= n:
            break
        if group[i] == "+":
            i += 1
            continue
        exclude = False
        if _is_exclude_prefix(group[i]):
            exclude = True
            i += 1
        while i < n and group[i].isspace():
            i += 1
        if i >= n:
            break
        if group[i] == '"':
            i += 1
            start = i
            while i < n and group[i] != '"':
                i += 1
            term = group[start:i]
            if i < n:
                i += 1
            if term or exclude:
                terms.append({"term": term, "exclude": exclude, "quoted": True})
            continue
        start = i
        while i < n:
            if group[i] == '"':
                break
            if group[i] == "+":
                if i > start:
                    break
                i += 1
                start = i
                continue
            if group[i].isspace():
                j = i
                while j < n and group[j].isspace():
                    j += 1
                if j < n and _is_exclude_prefix(group[j]) and i > start:
                    break
                i = j
                continue
            i += 1
        text = group[start:i].strip()
        if text:
            terms.append({"term": text, "exclude": exclude, "quoted": False})
    return terms


def tokenize_smart_query(text: str) -> list[list[SmartAndTerm]]:
    raw = str(text or "").strip()
    if not raw:
        return []
    return [parse_group_and_terms(g) for g in _split_or_groups(raw)]


def parse_smart_query(text: str) -> tuple[dict[int, list[str]], dict[int, list[str]]]:
    """Parse OR groups and AND tokens; ``-`` prefix excludes."""
    positives: dict[int, list[str]] = defaultdict(list)
    negatives: dict[int, list[str]] = defaultdict(list)
    groups = tokenize_smart_query(text)
    for gi, and_terms in enumerate(groups):
        for item in and_terms:
            term = item["term"]
            if not term:
                continue
            if item["exclude"]:
                negatives[gi].append(term)
            else:
                positives[gi].append(term)
    return dict(positives), dict(negatives)


def _cell_matches_numeric_terms(cell: str, terms: Sequence[str]) -> bool:
    """One number of *cell* satisfies every expression in *terms*."""
    return any(
        all(numeric_expr_matches_value(value, term) for term in terms)
        for value in extract_numeric_values(cell)
    )


def _scoped_cells_for_term(
    item: SmartAndTerm,
    *,
    cells: list[str],
    cells_by_key: Mapping[str, str] | None,
    columns: Sequence[ColumnSearchMeta] | None,
) -> tuple[str, list[str], bool]:
    """Inner term, the cells it searches, and whether a ``label:`` chose them."""
    if item["quoted"] or cells_by_key is None or not columns:
        return item["term"], cells, False
    scope, inner = parse_scoped_term(item["term"], columns)
    if scope is None:
        return inner, cells, False
    return inner, cells_for_scope(scope, cells_by_key, columns, all_cells=cells), True


def _match_term_in_cells(cells: list[str], term: str, *, quoted: bool) -> bool:
    """An expression reads each cell on its own; plain text reads the joined cells."""
    if not quoted:
        if len(term) > 1 and term[0] == "!":
            return not _match_term_in_cells(cells, term[1:].strip(), quoted=False)
        if term_is_expression(term):
            return any(match_column_expression(cell, term) for cell in cells)
    return match_query_term(" ".join(cells), term, quoted=quoted)


def _match_smart_group(
    and_terms: list[SmartAndTerm],
    cells: list[str],
    *,
    cells_by_key: Mapping[str, str] | None = None,
    columns: Sequence[ColumnSearchMeta] | None = None,
) -> bool:
    """AND one group; its unscoped comparisons must hold for one number of one cell."""
    same_cell: list[str] = []
    for item in and_terms:
        inner, scoped_cells, has_scope = _scoped_cells_for_term(
            item, cells=cells, cells_by_key=cells_by_key, columns=columns
        )
        free = not (has_scope or item["quoted"] or item["exclude"])
        if free and is_numeric_expression(inner):
            same_cell.append(inner)
        elif _match_term_in_cells(scoped_cells, inner, quoted=item["quoted"]) == item["exclude"]:
            return False
    return not same_cell or any(_cell_matches_numeric_terms(cell, same_cell) for cell in cells)


def match_smart_haystack(
    haystack: str,
    query: str,
    *,
    cells: list[str] | None = None,
    cells_by_key: Mapping[str, str] | None = None,
    columns: Sequence[ColumnSearchMeta] | None = None,
) -> bool:
    """Match haystack with ``/`` OR, ``+`` AND, ``-`` exclude, quotes, space rules."""
    raw = str(query or "").strip()
    if not raw:
        return True
    hay = str(haystack or "")
    cell_list = list(cells) if cells is not None else [hay]
    cell_map = dict(cells_by_key) if cells_by_key is not None else None
    col_list = list(columns) if columns is not None else None

    groups = tokenize_smart_query(raw)
    if not groups:
        return match_query_term(hay, raw)

    for and_terms in groups:
        if not and_terms:
            continue
        if _match_smart_group(
            and_terms,
            cell_list,
            cells_by_key=cell_map,
            columns=col_list,
        ):
            return True
    return False
