"""Typed value formatters for GridViewSpec columns and blocks."""

from __future__ import annotations

import dataclasses
import re
from collections.abc import Mapping
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation, localcontext
from typing import NotRequired, TypedDict

from grid_view_spec.types.date_time_formatter import (
    DateTimeFormatter as DateTimeFormatter,
)
from grid_view_spec.types.date_time_formatter import (
    format_datetime_value as format_datetime_value,
)
from grid_view_spec.types.numbers import CURRENCY_SYMBOLS, locale_rule, read_number


class CurrencyFormatterWire(TypedDict):
    """Wire representation of CurrencyFormatter JSON payload."""

    currency: NotRequired[str]
    locale: NotRequired[str]
    precision: NotRequired[int]
    show_symbol: NotRequired[bool]
    empty_value: NotRequired[str]
    strict: NotRequired[bool]
    symbol_colors: NotRequired[dict[str, str]]
    precision_by_currency: NotRequired[dict[str, int]]


_CURRENCY_CODE = re.compile(r"[A-Z]{3}\Z")
_SYMBOL_COLOR = re.compile(r"#[0-9a-fA-F]{3}(?:[0-9a-fA-F]{3})?\Z")


def _format_currency(
    value: Decimal,
    *,
    currency: str,
    locale: str,
    precision: int,
    show_symbol: bool,
) -> str:
    """Format Decimal into locale-aware currency representation."""
    rule = locale_rule(locale)
    prec = max(0, min(precision, 6))
    digits_count = len(value.as_tuple().digits) + prec + 4
    with localcontext() as ctx:
        ctx.prec = max(28, digits_count)
        if prec == 0:
            quant = Decimal("1")
        else:
            quant = Decimal(f"1e-{prec}")
        try:
            rounded = value.quantize(quant, rounding=ROUND_HALF_UP)
        except (InvalidOperation, OverflowError):
            return ""

        is_negative = rounded < Decimal(0)
        abs_d = abs(rounded)
        d_str = f"{abs_d:f}"
        parts = d_str.split(".")
        int_str = parts[0]
        frac_part = parts[1] if len(parts) > 1 else ("0" * prec if prec > 0 else "")

    # Format integer part with thousands grouping
    groups: list[str] = []
    while int_str:
        groups.append(int_str[-3:])
        int_str = int_str[:-3]
    groups.reverse()
    formatted_int = rule.grouping.join(groups) if groups else "0"

    # Format fractional part
    if prec > 0:
        number_str = f"{formatted_int}{rule.decimal}{frac_part}"
    else:
        number_str = formatted_int

    if not show_symbol:
        return f"-{number_str}" if is_negative else number_str

    curr_upper = currency.upper()
    symbol = CURRENCY_SYMBOLS.get(curr_upper, currency)
    is_multi_letter = len(symbol) > 1

    if rule.symbol_position == "suffix":
        symbol_spaced = f" {symbol}" if rule.space_before_suffix or is_multi_letter else symbol
        res = f"{number_str}{symbol_spaced}"
        return f"-{res}" if is_negative else res

    # prefix
    symbol_spaced = f"{symbol} " if is_multi_letter else symbol
    res = f"{symbol_spaced}{number_str}"
    return f"-{res}" if is_negative else res


@dataclasses.dataclass(frozen=True, slots=True)
class CurrencyFormatter:
    """Format numeric values as localized currency strings.

    Total function: never raises exceptions on invalid or empty inputs.
    """

    currency: str = "UAH"
    locale: str = "uk-UA"
    precision: int = 2
    show_symbol: bool = True
    empty_value: str = "—"
    strict: bool = False
    symbol_colors: Mapping[str, str] = dataclasses.field(default_factory=lambda: dict[str, str]())
    precision_by_currency: Mapping[str, int] = dataclasses.field(
        default_factory=lambda: dict[str, int]()
    )

    def format_parts(self, value: object, *, currency: object = None) -> tuple[str, str, str, str]:
        """Return escaped-by-caller text around the optional colored symbol."""
        fallback = (self.empty_value, "", "", "")
        try:
            code = self.currency if currency is None or currency == "" else currency
            if not isinstance(code, str):
                return fallback
            code = code.upper()
            if _CURRENCY_CODE.fullmatch(code) is None:
                return fallback
            precision = self.precision_by_currency.get(code, self.precision)
            if type(precision) is not int or not 0 <= precision <= 6:
                return fallback
            if isinstance(value, bool) or (self.strict and isinstance(value, str)):
                return fallback
            num = read_number(value, self.locale)
            if num is None:
                return fallback
            text = _format_currency(
                Decimal(str(num)),
                currency=code,
                locale=self.locale,
                precision=precision,
                show_symbol=self.show_symbol,
            )
            if not text:
                return fallback
            if not self.show_symbol:
                return (text, "", "", "")
            symbol = CURRENCY_SYMBOLS.get(code, code)
            index = text.find(symbol)
            if index < 0:
                return fallback
            color = self.symbol_colors.get(code, "")
            if color and _SYMBOL_COLOR.fullmatch(color) is None:
                return fallback
            return (text[:index], symbol, text[index + len(symbol) :], color)
        except Exception:
            return fallback

    def format(self, value: object, *, currency: object = None) -> str:
        """Format ``value`` to a currency string; ``empty_value`` when it cannot be formatted."""
        prefix, symbol, suffix, _ = self.format_parts(value, currency=currency)
        return prefix + symbol + suffix

    def __call__(self, value: object, *, currency: object = None) -> str:
        """Callable interface delegating to :meth:`format`."""
        return self.format(value, currency=currency)
