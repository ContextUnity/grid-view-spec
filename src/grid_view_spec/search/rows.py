"""Filter and sort rows in memory by a :class:`QueryPlan`."""

from __future__ import annotations

import re
from collections.abc import Sequence
from decimal import Decimal
from functools import cache
from typing import TYPE_CHECKING

from grid_view_spec.search.cells import (
    cell_items,
    cell_numbers,
    choice_texts,
    column_locale,
    is_empty_cell_value,
    is_number_column,
    order_value,
    value_texts,
)
from grid_view_spec.search.plan import Filter, QueryPlan, Sort, Term
from grid_view_spec.search.syntax import single_number
from grid_view_spec.types.json import RowDict
from grid_view_spec.types.numbers import numbers_in_text, read_number
from grid_view_spec.types.table_v2 import GridViewColumn

if TYPE_CHECKING:
    from pyuca import Collator


def select_rows(rows: Sequence[RowDict], plan: QueryPlan) -> tuple[RowDict, ...]:
    """Rows that meet ``plan``, in its order; each section keeps its own rows."""
    if not plan.filters and not plan.sort:
        return tuple(rows)
    result: list[RowDict] = []
    section: list[RowDict] = []
    header: RowDict | None = None
    for row in rows:
        if row.get("__section__"):
            result.extend(_section(header, section, plan))
            header, section = row, []
        elif _row_matches(row, plan):
            section.append(row)
    result.extend(_section(header, section, plan))
    return tuple(result)


def _section(header: RowDict | None, rows: Sequence[RowDict], plan: QueryPlan) -> Sequence[RowDict]:
    """One section in order; without rows it has no header either."""
    for sort in reversed(plan.sort):
        rows = _sorted(rows, sort, plan.locale)
    return (header, *rows) if rows and header is not None else rows


def _sorted(rows: Sequence[RowDict], sort: Sort, locale: str) -> list[RowDict]:
    """Order by one column: numbers before text, equal cells as they were, blanks always last.

    A cell of a number column with one number, such as ``900 грн``, is this number.
    """
    column, locale = sort.column, column_locale(sort.column, locale)
    keyed: list[tuple[tuple[bool, TextKey], RowDict]] = []
    blank: list[RowDict] = []
    for row in rows:
        value = order_value(row, column)
        number = None if isinstance(value, (str, bool)) else read_number(value)
        if number is not None:
            keyed.append(((False, ((0, number, ()),)), row))
            continue
        texts = value_texts(value, column)
        if is_empty_cell_value(texts):
            blank.append(row)
            continue
        text = ", ".join(texts)
        numbers = numbers_in_text(text, locale) if is_number_column(column) else []
        is_one = len(numbers) == 1
        key = (not is_one, ((0, numbers[0], ()),) if is_one else text_key(text))
        keyed.append((key, row))
    keyed.sort(key=lambda pair: pair[0], reverse=sort.descending)
    return [*(row for _, row in keyed), *blank]


TextKey = tuple[tuple[int, int | float | Decimal, tuple[int, ...]], ...]

# The collator needs a time that grows with the square of the length.
_COMPARED_CHARACTERS = 200


@cache
def _collator() -> Collator:
    """The Unicode order of letters; its table loads with the first text that is sorted."""
    from pyuca import Collator

    return Collator()


def text_key(text: str) -> TextKey:
    """Order of texts, without regard to case; groups of digits compare as whole numbers.

    Signs stand before digits and digits before letters, as in the browser.
    """
    parts = re.findall(r"[0-9]+|[^0-9]+", text[:_COMPARED_CHARACTERS].casefold())
    keys: list[tuple[int, int | float | Decimal, tuple[int, ...]]] = []
    for part in parts:
        if part[0] in "0123456789":
            keys.append((1, int(part), ()))
        else:
            letters = _collator().sort_key(part)
            keys.append((0 if letters < _collator().sort_key("0") else 2, 0, letters))
    return tuple(keys)


class _Cells:
    """The cells of one row; the text of several columns is joined once."""

    __slots__ = ("_texts", "locale", "row")

    def __init__(self, row: RowDict, locale: str) -> None:
        self.row = row
        self.locale = locale
        self._texts: dict[int, tuple[str, str]] = {}

    def texts(self, columns: tuple[GridViewColumn, ...]) -> tuple[str, str]:
        """Joined text of ``columns``, with and without its spaces."""
        texts = self._texts.get(id(columns))
        if texts is None:
            items = (item for column in columns for item in cell_items(self.row, column))
            text = " ".join(items).casefold()
            texts = self._texts[id(columns)] = (text, text.replace(" ", ""))
        return texts


def _row_matches(row: RowDict, plan: QueryPlan) -> bool:
    cells = _Cells(row, plan.locale)
    return all(_filter_matches(cells, entry) for entry in plan.filters)


def _filter_matches(cells: _Cells, entry: Filter) -> bool:
    return any(
        all(_term_matches(cells, term) is not term.exclude for term in alternative)
        for alternative in entry.alternatives
    )


def _term_matches(cells: _Cells, term: Term) -> bool:
    kind = term.kind
    if kind == "word":
        return term.text.casefold() in cells.texts(term.columns)[1]
    if kind == "phrase":
        return term.text.casefold() in cells.texts(term.columns)[0]
    if kind == "number":
        return any(
            number in term.numbers
            for column in term.columns
            for number in cell_numbers(cells.row, column, cells.locale)
        )
    if kind == "empty":
        return all(_is_empty(cells, column) for column in term.columns)
    if kind == "values":
        return any(
            not term.values.isdisjoint(choice_texts(cells.row, column)) for column in term.columns
        )
    items = [item for column in term.columns for item in cell_items(cells.row, column)]
    return any(text_matches(term, item) for item in items)


def text_matches(term: Term, item: str) -> bool:
    """Whether one text meets the text condition of ``term``, without regard to case."""
    text, item = term.text.casefold(), item.casefold()
    if term.kind == "word":
        return text in item.replace(" ", "")
    if term.kind == "phrase":
        return text in item
    if term.kind == "starts":
        return item.startswith(text)
    if term.kind == "ends":
        return item.endswith(text)
    return text == item


def _is_empty(cells: _Cells, column: GridViewColumn) -> bool:
    """A number column counts zero as empty."""
    items = cell_items(cells.row, column)
    if is_empty_cell_value(items):
        return True
    locale = column_locale(column, cells.locale)
    return is_number_column(column) and all(single_number(item, locale) == 0 for item in items)
