"""Run a :class:`QueryPlan` on a queryset: the rows of ``select_rows``, chosen by the database."""

from __future__ import annotations

import math
import re
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Generic, TypeVar

from django.conf import settings
from django.core.exceptions import BadRequest, ValidationError
from django.db import connections
from django.db.models import (
    BooleanField,
    Case,
    CharField,
    DecimalField,
    Exists,
    Expression,
    F,
    Field,
    FileField,
    FloatField,
    IntegerField,
    Model,
    OrderBy,
    OuterRef,
    Q,
    QuerySet,
    Subquery,
    TextField,
    Value,
    When,
)
from django.db.models.functions import Cast, Replace, Trim
from django.db.models.lookups import (
    IContains,
    IEndsWith,
    IExact,
    In,
    IRegex,
    IStartsWith,
)
from django.db.models.sql import Query
from grid_view_spec.search.cells import EMPTY_TEXTS, is_number_column
from grid_view_spec.search.plan import InvalidQueryError, QueryPlan, Term, parse_query
from grid_view_spec.search.rows import text_key, text_matches
from grid_view_spec.search.syntax import NumberRange
from grid_view_spec.types.export_context import Q_PARAM
from grid_view_spec.types.json import RowDict
from grid_view_spec.types.table_v2 import GridViewColumn, GridViewTable
from grid_view_spec.types.wire import is_object_tuple

__all__ = [
    "BadQueryError",
    "ColumnSource",
    "QuerySource",
    "apply_queryset_search",
    "select_queryset",
]

QuerySetT = TypeVar("QuerySetT", bound=QuerySet[Model, object])
RecordT = TypeVar("RecordT")

_NO_ROWS = Q(pk__in=[])
_TEXT_LOOKUPS = {
    "word": IContains,
    "phrase": IContains,
    "starts": IStartsWith,
    "ends": IEndsWith,
    "exact": IExact,
}
_BOOLEAN_LABELS: Mapping[str, object] = {"True": True, "False": False}


class BadQueryError(InvalidQueryError, BadRequest):
    """A query that the database cannot answer; Django answers 400 in every view."""


@dataclass(frozen=True, slots=True)
class ColumnSource:
    """Where the database holds a column.

    ``labels`` maps each word that a cell shows to the stored value, or to a tuple of them.
    Search, value lists, and the sort then read the words.
    """

    path: str
    labels: Mapping[str, object] = field(default_factory=dict[str, object])

    def shown(self) -> Case | F:
        """What a cell shows: the word of the stored value, else the value itself."""
        if not self.labels:
            return F(self.path)
        words = (
            When(**{f"{self.path}__in": _stored(held)}, then=Value(word))
            for word, held in self.labels.items()
        )
        return Case(*words, output_field=TextField())


@dataclass(frozen=True, slots=True)
class QuerySource(Generic[RecordT]):
    """All rows of a table as a queryset; ``row`` makes the row of one record."""

    queryset: QuerySet[Model, RecordT]
    columns: Mapping[str, ColumnSource]
    row: Callable[[RecordT], RowDict]

    def count(self, plan: QueryPlan, /) -> int:
        return _filtered(self.queryset, plan, self.columns).count()

    def rows(self, plan: QueryPlan, /) -> Iterator[RowDict]:
        records = select_queryset(self.queryset, plan, self.columns)
        return map(self.row, records.iterator(chunk_size=2000))


def select_queryset(
    qs: QuerySetT, plan: QueryPlan, columns: Mapping[str, ColumnSource]
) -> QuerySetT:
    """Records that meet ``plan``, in its order.

    Equal records keep the order of ``qs``, and the primary key comes last, so that pages never
    repeat or miss a record. ``columns`` maps column ids; a sort of another column has no effect.
    """
    query = qs.query
    keys = [
        _Cells.of(qs, sort.column, columns[sort.column.id]).order(sort.descending)
        for sort in plan.sort
        if sort.column.id in columns
    ]
    if not query.standard_ordering:  # Django turns the whole order around after ``reverse()``
        for key in keys:
            key.reverse_ordering()
    last: Sequence[str] = ("pk",)
    before = query.order_by
    if isinstance(query.group_by, tuple) or (query.distinct and not query.default_cols):
        last = (*query.values_select, *query.annotation_select)  # a key would split the groups
    elif query.default_ordering:
        before = before or query.get_meta().ordering or ()
    return _filtered(qs, plan, columns).order_by(*keys, *before, *last)


def apply_queryset_search(
    qs: QuerySetT, query: str, *, fields: Sequence[str] | Mapping[str, ColumnSource]
) -> QuerySetT:
    """Filter ``qs`` by the text of a search box, without a table; the order stays."""
    columns = (
        fields if isinstance(fields, Mapping) else {path: ColumnSource(path) for path in fields}
    )
    table = GridViewTable(
        id="search", columns=tuple(GridViewColumn(id=name, label="") for name in columns)
    )
    plan = parse_query(table, {Q_PARAM: query}, locale=settings.LANGUAGE_CODE)
    return _filtered(qs, plan, columns)


def _filtered(qs: QuerySetT, plan: QueryPlan, columns: Mapping[str, ColumnSource]) -> QuerySetT:
    found: dict[str, _Cells] = {}

    def cells(term: Term) -> Iterator[_Cells]:
        for column in term.columns:
            if column.id in columns:
                if column.id not in found:
                    found[column.id] = _Cells.of(qs, column, columns[column.id])
                yield found[column.id]

    for entry in plan.filters:
        if entry.column_id and entry.column_id not in columns:
            raise BadQueryError(f"{entry.column_id}: the server cannot filter this column")
        any_of = Q()
        for alternative in entry.alternatives:
            all_of = Q()
            for term in alternative:
                all_of &= _term_q(term, tuple(cells(term)))
            any_of |= all_of
        qs = qs.filter(any_of)
    return qs


def _term_q(term: Term, cells: tuple[_Cells, ...]) -> Q:
    if "\0" in term.text or any("\0" in value for value in term.values):
        raise BadQueryError("no stored text holds a NUL character")
    if term.kind == "number":
        cells = tuple(cell for cell in cells if cell.is_number)
        if term.named and (not cells or term.numbers.low == math.inf):
            names = ", ".join(column.id for column in term.columns)
            raise BadQueryError(f"{names}: a comparison needs a number, also in the database")
    found = Q()
    for cell in cells:
        found |= cell.matching(term)
    found = found or _NO_ROWS
    return ~found if term.exclude else found


@dataclass(frozen=True, slots=True)
class _Cells:
    """The cells of one column in the database."""

    model: type[Model]
    database: str
    column: GridViewColumn
    path: str
    labels: Mapping[str, object]
    type: Field[object, object]
    has_many: bool  # one row has several values, over a relation

    @classmethod
    def of(
        cls, qs: QuerySet[Model, object], column: GridViewColumn, source: ColumnSource
    ) -> _Cells:
        is_annotation = source.path.split("__")[0] in qs.query.annotations
        query = qs.query.chain() if is_annotation else Query(qs.model)
        kind = F(source.path).resolve_expression(query).output_field
        labels = source.labels or (_BOOLEAN_LABELS if isinstance(kind, BooleanField) else {})
        many = not is_annotation and repeats_rows(query)
        return cls(qs.model, qs.db, column, source.path, labels, kind, many)

    @property
    def is_number(self) -> bool:
        return not self.labels and isinstance(self.type, (IntegerField, FloatField, DecimalField))

    @property
    def is_text(self) -> bool:
        return isinstance(self.type, (CharField, TextField, FileField))

    def matching(self, term: Term) -> Q:
        # A NULL must not match, so that its negation does.
        found = Q(**{f"{self.path}__isnull": False}) & self._condition(term)
        if self.has_many:
            found = Q(Exists(self._record().filter(found)))
        return ~found if term.kind == "empty" else found

    def _record(self) -> QuerySet[Model]:
        """The record of the outer query alone, so that its related values repeat no row."""
        records: QuerySet[Model] = QuerySet(self.model)
        return records.filter(pk=OuterRef("pk"))

    def _condition(self, term: Term) -> Q:
        """Condition on one value; for ``empty`` the condition of a value that is not empty."""
        if term.kind == "number":
            return self._within(term.numbers)
        if term.kind == "empty":
            filled = ~self._is_blank() if self.is_text else Q()
            is_zero = self.is_number and is_number_column(self.column)
            return filled & ~Q(**{self.path: 0}) if is_zero else filled
        if term.kind == "values":
            return self._one_of(term.values)
        if self.labels:
            return self._one_of(word for word in self.labels if text_matches(term, word))
        return self._text_q(term)

    def _text_q(self, term: Term) -> Q:
        shown = F(self.path) if self.is_text else Cast(F(self.path), TextField())
        if term.kind == "word":  # its spaces do not count
            shown = Replace(shown, Value(" "), Value(""), output_field=TextField())
        elif term.kind != "phrase":
            shown = Trim(shown)
        if term.text.isascii() or connections[self.database].vendor != "sqlite":
            return Q(_TEXT_LOOKUPS[term.kind](shown, term.text))
        # LIKE in SQLite knows the case of the ASCII letters only.
        start = "^" if term.kind in ("starts", "exact") else ""
        end = r"\Z" if term.kind in ("ends", "exact") else ""
        return Q(IRegex(shown, f"{start}{re.escape(term.text)}{end}"))

    def _within(self, numbers: NumberRange) -> Q:
        if numbers.low > numbers.high:
            return _NO_ROWS
        found = Q()
        if numbers.low > -math.inf:  # as a float; a field would round the bound to its type
            name = f"{self.path}__{'gt' if numbers.low_open else 'gte'}"
            found &= Q(**{name: Value(numbers.low, FloatField())})
        if numbers.high < math.inf:
            name = f"{self.path}__{'lt' if numbers.high_open else 'lte'}"
            found &= Q(**{name: Value(numbers.high, FloatField())})
        return found

    def _is_blank(self) -> Q:
        return Q(In(Trim(F(self.path)), EMPTY_TEXTS))

    def _one_of(self, words: Iterable[str]) -> Q:
        stored: list[object] = []
        texts: list[str] = []
        for word in words:
            if word in self.labels:
                stored.extend(_stored(self.labels[word]))
            elif self.labels and self.labels is not _BOOLEAN_LABELS:
                continue  # no cell shows this word
            elif self.is_text:
                texts.append(word)
            else:
                stored.append(self._value(word))
        found = Q(**{f"{self.path}__in": stored})
        return found | Q(In(Trim(F(self.path)), texts)) if texts else found

    def _value(self, word: str) -> object:
        """The chosen ``word`` as a value of this field."""
        try:
            # The browser reads a Boolean from JSON and sends ``true``.
            is_json = isinstance(self.type, BooleanField) and word in ("true", "false")
            text = word.capitalize() if is_json else word
            value: object = self.type.to_python(text)
            if isinstance(value, int) and abs(value) >= 2**63:
                raise ValueError("larger than a number of the database")
            # A date at the edge of the calendar has no UTC time.
            self.type.get_db_prep_value(value, connections[self.database])
        except (TypeError, ValueError, ArithmeticError, ValidationError) as exc:
            raise BadQueryError(f"{self.column.id}: a value of the wrong type") from exc
        return value

    def order(self, descending: bool) -> OrderBy:
        """Order by this column; blank cells are last in both directions."""
        key = self._key()
        if self.has_many:
            values = self._record().annotate(gv_key=key)
            first = values.order_by(OrderBy(F("gv_key"), nulls_last=True)).values("gv_key")[:1]
            key = Subquery(first)
        return OrderBy(key, descending=descending, nulls_last=True)

    def _key(self) -> Expression | F | Subquery:
        if self.labels:
            words = sorted(self.labels, key=text_key)
            return Case(
                *(
                    When(**{f"{self.path}__in": _stored(self.labels[word])}, then=Value(rank))
                    for rank, word in enumerate(words)
                ),
                output_field=IntegerField(),
            )
        if self.is_text:
            return Case(When(self._is_blank(), then=None), default=F(self.path))
        return F(self.path)


def _stored(value: object) -> tuple[object, ...]:
    return value if is_object_tuple(value) else (value,)


def repeats_rows(query: Query) -> bool:
    """Whether a join of ``query`` can give one record several times."""
    joins = (getattr(join, "join_field", None) for join in query.alias_map.values())
    return any(getattr(join, "multiple", False) for join in joins)
