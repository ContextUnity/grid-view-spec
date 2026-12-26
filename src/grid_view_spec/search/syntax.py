"""The grammar of the search: groups, terms, column labels, and number conditions."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol, TypedDict, TypeVar

from grid_view_spec.types.numbers import numbers_in_text

COMPARISONS = (">=", "<=", ">", "<", "=")
_EXCLUDE_PREFIXES = "-\u2212\u2013\u2014"


@dataclass(frozen=True, slots=True)
class NumberRange:
    """The numbers from ``low`` to ``high``; an open end does not include its bound."""

    low: float = -math.inf
    high: float = math.inf
    low_open: bool = False
    high_open: bool = False

    def __contains__(self, value: float) -> bool:
        above = value > self.low if self.low_open else value >= self.low
        return above and (value < self.high if self.high_open else value <= self.high)

    def __and__(self, other: NumberRange) -> NumberRange:
        low, low_open = max((self.low, self.low_open), (other.low, other.low_open))
        high, high_closed = min((self.high, not self.high_open), (other.high, not other.high_open))
        return NumberRange(low, high, low_open, not high_closed)


_NO_NUMBER = NumberRange(math.inf, -math.inf)


def single_number(text: str, locale: str = "") -> float | None:
    """The number of a query term, also with a unit; ``None`` for no number or several."""
    numbers = numbers_in_text(text, locale)
    return numbers[0] if len(numbers) == 1 else None


def read_range(term: str, locale: str = "") -> NumberRange | None:
    """The condition of ``>10`` or ``10..20``; ``None`` for a term of another kind."""
    low_text, dots, high_text = term.partition("..")
    if dots:
        low, high = single_number(low_text, locale), single_number(high_text, locale)
        if low is not None and high is not None:
            return NumberRange(min(low, high), max(low, high))
    sign = next((sign for sign in COMPARISONS if term.startswith(sign)), "")
    operand = term[len(sign) :].strip()
    if not sign or not operand:
        return None
    number = single_number(operand, locale)
    if number is None:
        return _NO_NUMBER
    return NumberRange(
        low=-math.inf if "<" in sign else number,
        high=math.inf if ">" in sign else number,
        low_open=sign == ">",
        high_open=sign == "<",
    )


class Labeled(Protocol):
    @property
    def label(self) -> str: ...


ColumnT = TypeVar("ColumnT", bound=Labeled)


def _label_key(text: str) -> str:
    return text.casefold().replace(" ", "")


def split_scope(term: str, columns: Sequence[ColumnT]) -> tuple[tuple[ColumnT, ...], str, bool]:
    """Columns that ``label:term`` searches, the term without its label, and whether it had one."""
    hint, colon, rest = term.partition(":")
    needle = _label_key(hint)
    if colon and needle and rest.strip():
        named = tuple(col for col in columns if needle in _label_key(col.label))
        if named:
            return named, rest.strip(), True
    return tuple(columns), term.strip(), False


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
        if group[i] in _EXCLUDE_PREFIXES:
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
                if j < n and group[j] in _EXCLUDE_PREFIXES and i > start:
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
