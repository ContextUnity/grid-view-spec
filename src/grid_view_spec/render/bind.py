"""Framework-agnostic row binding for tables, KPI, and charts."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace

from grid_view_spec.search.cells import is_empty_cell_value
from grid_view_spec.types.content import (
    ColumnFormat,
    GridViewKpi,
    KpiSpec,
)
from grid_view_spec.types.date_time_formatter import (
    default_datetime_text,
    format_datetime_value,
)
from grid_view_spec.types.formatters import CurrencyFormatter
from grid_view_spec.types.json import RowDict
from grid_view_spec.types.numbers import locale_name, read_float, read_number
from grid_view_spec.types.spec import GridViewBlock
from grid_view_spec.types.table_v2 import GridViewColumn, GridViewTable


def currency_parts(
    value: object, column: GridViewColumn, currency: object, locale: str, data_locale: str
) -> tuple[str, str, str, str]:
    """Text of a currency cell around its symbol, and the symbol color.

    A column without a formatter reads the value in ``data_locale`` and shows ``currency`` or UAH
    in ``locale``; a value that is no number is shown as it is.
    """
    formatter = column.currency_formatter
    if formatter is None:
        number, text = read_number(value, data_locale), str(value)
        if number is None:
            return (text, "", "", "")
        value = number
        formatter = CurrencyFormatter(
            locale=locale, precision_by_currency={"UAH": 0}, empty_value=text
        )
    return formatter.format_parts(value, currency=currency)


def date_text(value: object, column: GridViewColumn, locale: str) -> str:
    """Text of a date cell; without a formatter in ``locale`` and the value's own time zone."""
    if column.date_time_formatter is not None:
        return format_datetime_value(value, column.date_time_formatter)
    kind = "date" if column.type == "date" else "datetime"
    return default_datetime_text(value, kind, locale_name(locale))


def tone_class(value: object, column: GridViewColumn, tone: str) -> str:
    """CSS class for the ``value_color`` of a cell; zero and empty cells have none."""
    signed = tone == "signed"
    if signed or column.type in ("number", "currency"):
        number = read_number(value) or 0  # the locale changes the size, never the sign
        if signed and number:
            return "cm-val-positive" if number > 0 else "cm-val-negative"
        shown = bool(number) and not signed
    else:
        shown = not is_empty_cell_value(value) and value != "0"
    return f"cm-val-{tone}" if tone and shown else ""


def with_currency_default(block: GridViewBlock, default: CurrencyFormatter | None) -> GridViewBlock:
    """Give currency columns and KPI items without a formatter the spec-level one."""
    if default is None:
        return block
    if isinstance(block, GridViewTable):
        return replace(
            block,
            columns=tuple(
                replace(col, currency_formatter=default)
                if col.type == "currency" and col.currency_formatter is None
                else col
                for col in block.columns
            ),
        )
    if isinstance(block, GridViewKpi):
        return replace(
            block,
            items=tuple(
                replace(item, currency_formatter=default)
                if item.format == ColumnFormat.CURRENCY and item.currency_formatter is None
                else item
                for item in block.items
            ),
        )
    return block


def _group_number(n: float, decimals: int) -> str:
    """Group thousands with a non-breaking space; comma decimal separator (uk)."""
    formatted = f"{n:,.{decimals}f}"
    int_part, _, frac = formatted.partition(".")
    grouped = int_part.replace(",", " ")
    return f"{grouped},{frac}" if frac else grouped


def format_kpi_value(
    value: str | int | float,
    fmt: ColumnFormat,
    currency_formatter: CurrencyFormatter | None = None,
) -> str:
    """Render a resolved KPI value as display text (parity with frontend kpi.ts)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return str(value)
    if fmt == ColumnFormat.CURRENCY and currency_formatter is not None:
        return currency_formatter.format(value)
    if fmt == ColumnFormat.PERCENT:
        return f"{value:.1f}%"
    if fmt == ColumnFormat.CURRENCY:
        return _group_number(round(value), 0)
    if fmt == ColumnFormat.NUMBER:
        if abs(value - round(value)) < 1e-9:
            return _group_number(round(value), 0)
        return _group_number(value, 2)
    return str(value)


def table_rows(
    block: GridViewTable,
    page_rows: Sequence[RowDict],
) -> tuple[RowDict, ...]:
    if block.rows:
        return block.rows
    return tuple(page_rows)


def resolve_kpi_value(
    spec: KpiSpec, rows: Sequence[RowDict], locale: str = ""
) -> str | int | float:
    if spec.aggregate == "count":
        return len(rows)
    if spec.column_key is None:
        return 0
    numbers = (read_float(row.get(spec.column_key), locale) for row in rows)
    values = [number for number in numbers if number is not None]
    if spec.aggregate == "sum":
        return sum(values) if values else 0
    if spec.aggregate == "avg":
        return sum(values) / len(values) if values else 0
    if spec.aggregate == "min":
        return min(values) if values else 0
    if spec.aggregate == "max":
        return max(values) if values else 0
    return 0


def kpi_block_rows(block: GridViewKpi, page_rows: Sequence[RowDict]) -> tuple[RowDict, ...]:
    return tuple(page_rows)
