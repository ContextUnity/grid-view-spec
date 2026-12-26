"""The one reader of numbers in cells and queries, with the locales that it knows."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

CURRENCY_SYMBOLS: dict[str, str] = {
    "UAH": "₴",
    "USD": "$",
    "EUR": "€",
    "GBP": "£",
    "PLN": "zł",
    "JPY": "¥",
    "CHF": "CHF",
}


@dataclass(frozen=True, slots=True)
class LocaleRule:
    grouping: str
    decimal: str
    symbol_position: str  # "prefix" or "suffix"
    space_before_suffix: bool
    space_after_prefix: bool


_LOCALE_RULES: dict[str, LocaleRule] = {
    "uk-ua": LocaleRule(
        grouping=" ",
        decimal=",",
        symbol_position="suffix",
        space_before_suffix=True,
        space_after_prefix=False,
    ),
    "de-de": LocaleRule(
        grouping=".",
        decimal=",",
        symbol_position="suffix",
        space_before_suffix=True,
        space_after_prefix=False,
    ),
    "pl-pl": LocaleRule(
        grouping=" ",
        decimal=",",
        symbol_position="suffix",
        space_before_suffix=True,
        space_after_prefix=False,
    ),
    "fr-fr": LocaleRule(
        grouping=" ",
        decimal=",",
        symbol_position="suffix",
        space_before_suffix=True,
        space_after_prefix=False,
    ),
    "en-us": LocaleRule(
        grouping=",",
        decimal=".",
        symbol_position="prefix",
        space_before_suffix=False,
        space_after_prefix=False,
    ),
    "en-gb": LocaleRule(
        grouping=",",
        decimal=".",
        symbol_position="prefix",
        space_before_suffix=False,
        space_after_prefix=False,
    ),
    "ja-jp": LocaleRule(
        grouping=",",
        decimal=".",
        symbol_position="prefix",
        space_before_suffix=False,
        space_after_prefix=False,
    ),
}

_LOCALE_ALIASES: dict[str, str] = {
    "uk": "uk-ua",
    "en": "en-us",
    "de": "de-de",
    "pl": "pl-pl",
    "fr": "fr-fr",
    "ja": "ja-jp",
}

_DEFAULT_LOCALE_RULE = LocaleRule(
    grouping=",",
    decimal=".",
    symbol_position="prefix",
    space_before_suffix=True,
    space_after_prefix=False,
)


def locale_name(locale: str) -> str:
    """The known locale that ``locale`` means, such as ``en-us`` for ``en``; ``""`` without one."""
    normalized = locale.strip().replace("_", "-").lower()
    if normalized in _LOCALE_RULES:
        return normalized
    return _LOCALE_ALIASES.get(normalized.split("-")[0], "")


def locale_rule(locale: str) -> LocaleRule:
    return _LOCALE_RULES.get(locale_name(locale), _DEFAULT_LOCALE_RULE)


_SYMBOL = "|".join(map(re.escape, CURRENCY_SYMBOLS.values()))
_HEAD = re.compile(
    rf"(?:{_SYMBOL}|[A-Z]{{3}}(?=\s))?\s*([-+\u2212]?)\s*(?:{_SYMBOL}|[A-Z]{{3}}(?=\s))?\s*"
)
_TAIL = re.compile(rf"(?:{_SYMBOL}|(?<=\s)[A-Z]{{3}})$")
_BODY = re.compile(r"([0-9\s.,]+)(?:[eE]([-+]?[0-9]+))?")
_WHOLE = re.compile(r"[0-9]+|[0-9]{1,3}(?:([ .,])[0-9]{3})(?:\1[0-9]{3})*")
# A minus sign counts at the start of a word: "10-20" and "2024-05-03" hold no negative number.
_IN_TEXT = re.compile(
    rf"(?:(?<![^\s(\[=:])([-\u2212])(?:{_SYMBOL})?)?"
    r"((?:[0-9]{1,3}(?:[ \u00a0\u202f][0-9]{3}(?![0-9]))+|[0-9]+)(?:[.,][0-9]+)*)"
)


def _plain_digits(body: str, grouping: str) -> str | None:
    """``body`` with a point as its only separator; ``None`` when it is not a number."""
    cut = max(body.rfind(","), body.rfind("."))
    whole = _WHOLE.fullmatch(body)
    if whole is not None and (cut < 0 or body[cut] == grouping or body.count(body[cut]) > 1):
        return re.sub("[ .,]", "", body)
    integer, fraction = body[:cut], body[cut + 1 :]
    whole = _WHOLE.fullmatch(integer or "0")
    if cut < 0 or whole is None or whole[1] == body[cut]:
        return None
    if fraction and not fraction.isdigit() or not (integer or fraction):
        return None
    return f"{re.sub('[ .,]', '', integer)}.{fraction}"


def read_number(value: object, locale: str = "") -> int | float | Decimal | None:
    """The number in a cell, exact; ``None`` when the cell is not one number.

    A separator that stands alone is a decimal one, unless it groups thousands in ``locale`` and
    three digits follow. A currency symbol or code is allowed; another unit is not.
    """
    if isinstance(value, int):
        return int(value)
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, Decimal):
        return value if value.is_finite() else None
    if value is None:
        return None
    text = _TAIL.sub("", str(value).strip()).rstrip()
    head = _HEAD.match(text)
    body = _BODY.fullmatch(text, head.end() if head else 0)
    if head is None or body is None:
        return None
    grouping = locale_rule(locale).grouping if locale else ""
    digits = _plain_digits(re.sub(r"\s", " ", body[1].rstrip()), grouping)
    if digits is None:
        return None
    sign = "" if head[1] in ("", "+") else "-"
    try:
        return Decimal(f"{sign}{digits}e{body[2] or 0}")
    except InvalidOperation:
        return None


def read_float(value: object, locale: str = "") -> float | None:
    """:func:`read_number` for sums and comparisons; ``None`` also beyond the range of a float."""
    number = read_number(value, locale)
    try:
        result = None if number is None else float(number)
    except OverflowError:
        return None
    return result if result is None or math.isfinite(result) else None


def numbers_in_text(text: str, locale: str = "") -> list[float]:
    """Every number in a longer text, for the search; parts of a date count one by one."""
    if re.search(r"\d", text) is None:  # most cells of a search are words
        return []
    whole = read_float(text, locale)
    if whole is not None:
        return [whole]
    values: list[float | None] = []
    for match in _IN_TEXT.finditer(text):
        number = read_float(match[2], locale)
        if number is None:
            values.extend(read_float(digits) for digits in re.findall(r"\d+", match[2]))
        else:
            values.append(-number if match[1] else number)
    return [value for value in values if value is not None]
