"""Framework-agnostic row binding for tables, KPI, and charts."""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import replace

from grid_view_spec.types.content import (
    ColumnFormat,
    GridViewKpi,
    KpiSpec,
)
from grid_view_spec.types.date_time_formatter import (
    DateTimeFormatter,
    format_datetime_value,
)
from grid_view_spec.types.formatters import CurrencyFormatter
from grid_view_spec.types.json import RowDict
from grid_view_spec.types.spec import GridViewBlock
from grid_view_spec.types.table_v2 import GridViewTable


def format_currency(value: object, formatter: CurrencyFormatter, currency: object = None) -> str:
    """Format numeric values using the typed CurrencyFormatter."""
    return formatter.format(value, currency=currency)


def format_datetime(value: object, formatter: DateTimeFormatter) -> str:
    """Format date and time values using the canonical date-time formatter."""
    return format_datetime_value(value, formatter)


def format_currency_parts(
    value: object, formatter: CurrencyFormatter, currency: object = None
) -> tuple[str, str, str, str]:
    """Return display text and optional symbol color for an escaped template."""
    return formatter.format_parts(value, currency=currency)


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
    n = float(value)
    if fmt == ColumnFormat.PERCENT:
        return f"{n:.1f}%"
    if fmt == ColumnFormat.CURRENCY:
        return _group_number(round(n), 0)
    if fmt == ColumnFormat.NUMBER:
        if abs(n - round(n)) < 1e-9:
            return _group_number(round(n), 0)
        return _group_number(n, 2)
    return str(value)


def table_rows(
    block: GridViewTable,
    page_rows: Sequence[RowDict],
) -> tuple[RowDict, ...]:
    if block.rows:
        return block.rows
    return tuple(page_rows)


def resolve_kpi_value(spec: KpiSpec, rows: Sequence[RowDict]) -> str | int | float:
    if spec.aggregate == "count":
        return len(rows)
    if spec.column_key is None:
        return 0
    values = _numeric_values(rows, spec.column_key)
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


def _numeric_values(rows: Sequence[RowDict], column_key: str) -> list[float]:
    values: list[float] = []
    for row in rows:
        raw = row.get(column_key)
        if isinstance(raw, bool):
            continue
        if isinstance(raw, (int, float)):
            values.append(float(raw))
        elif isinstance(raw, str):
            try:
                # Parity with JS num(): strip all whitespace, first comma -> decimal dot.
                normalized = re.sub(r"\s", "", raw).replace(",", ".", 1)
                values.append(float(normalized))
            except ValueError:
                continue
    return values
