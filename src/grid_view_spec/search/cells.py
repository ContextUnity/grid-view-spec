"""What the search, the sort, and the value lists read from one cell."""

from __future__ import annotations

from decimal import Decimal

from grid_view_spec.types.json import RowDict
from grid_view_spec.types.numbers import numbers_in_text, read_float
from grid_view_spec.types.table_v2 import GridViewColumn
from grid_view_spec.types.wire import is_object_dict, is_object_list, is_object_tuple

EMPTY_TEXTS = ("", "-", "—", "–", "[]")


def is_empty_cell_value(value: object) -> bool:
    """The one rule for an empty cell: nothing, blank text, a dash, or a list without more."""
    if is_object_list(value) or is_object_tuple(value):
        return all(is_empty_cell_value(item) for item in value)
    return value is None or value == {} or str(value).strip() in EMPTY_TEXTS


def is_number_column(column: GridViewColumn) -> bool:
    """Whether filters read ``column`` as numbers; a declared filter comes before the type."""
    if column.filter is not None and column.filter.type in ("number", "text"):
        return column.filter.type == "number"
    return column.type in ("number", "currency")


def column_locale(column: GridViewColumn, locale: str) -> str:
    """Locale of the numbers in ``column``: that of its formatter, else that of the host."""
    return column.currency_formatter.locale if column.currency_formatter else locale


def item_text(item: object, column: GridViewColumn) -> str:
    """Shown text of one item of a cell; the items of a ``chip`` cell are objects."""
    if is_object_dict(item):
        item = item.get(str(column.extra.get("display_key", "name")), "")
    return "" if item is None else str(item).strip()


def value_texts(value: object, column: GridViewColumn) -> tuple[str, ...]:
    """The texts of a value: one for each item of a list, else one; none for a blank."""
    items = value if is_object_list(value) or is_object_tuple(value) else (value,)
    return tuple(text for item in items if (text := item_text(item, column)))


def cell_items(row: RowDict, column: GridViewColumn) -> tuple[str, ...]:
    """The texts that a cell shows."""
    return value_texts(row.get(column.field or column.id), column)


def choice_texts(row: RowDict, column: GridViewColumn) -> set[str]:
    """The texts that choose a cell in a value list.

    A browser that reads the cell from JSON offers ``45`` for 45.0 and ``true`` for True.
    """
    value = row.get(column.field or column.id)
    texts = set(value_texts(value, column))
    for item in value if is_object_list(value) or is_object_tuple(value) else (value,):
        if isinstance(item, bool):
            texts.add(str(item).lower())
        elif isinstance(item, float) and item.is_integer():
            texts.add(str(int(item)))
    return texts


def order_value(row: RowDict, column: GridViewColumn) -> object:
    """The value that sorting and number comparisons use: ``<field>__sort_val``, else the cell."""
    field = column.field or column.id
    value = row.get(f"{field}__sort_val")
    return row.get(field) if value is None or value == "" else value


def cell_numbers(row: RowDict, column: GridViewColumn, locale: str) -> list[float]:
    """Every number of a cell that a comparison can meet."""
    value = order_value(row, column)
    if isinstance(value, (int, float, Decimal)) and not isinstance(value, bool):
        number = read_float(value)
        return [] if number is None else [number]
    named = column_locale(column, locale)
    texts = value_texts(value, column)
    return [number for text in texts for number in numbers_in_text(text, named)]
