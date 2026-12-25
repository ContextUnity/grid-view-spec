"""Compile the packaged rule document and run it over a spec.

``schema/grid-view-spec.rules.v2.json`` holds the rules and describes its own language.
Compiling rejects anything this engine does not know, so no rule is ever skipped.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Container, Mapping, Sequence
from importlib import resources
from operator import attrgetter
from string import Formatter
from typing import TypeGuard

from grid_view_spec.types.result import (
    GridViewDiagnostic,
    GridViewDiagnosticSeverity,
    GridViewPolicy,
)
from grid_view_spec.types.spec import GridViewSpec
from grid_view_spec.types.wire import is_object_list, is_object_tuple, is_wire_mapping
from grid_view_spec.validate.checks import CHECKS
from grid_view_spec.validate.refs import (
    BLOCK_CLASSES,
    SOURCES,
    build_block_index,
    collect_area_ids,
)


class Scope(list[object]):
    """The current items, by slot; the slot after an item holds its index."""

    seen: list[set[object]]  # The values each "unique" rule has met.


Getter = Callable[[Scope], object]
Test = Callable[[Scope], bool]
# Appends the diagnostics of a node and returns whether there were any.
Node = Callable[[Scope, list[GridViewDiagnostic]], bool]
JsonMap = Mapping[str, object]

_CONDITIONS = {"set", "not_null", "equals", "in", "type", "check"}
_ROOTS = ("document", "policy", "blocks", "areas")
_REPORT = {"code", "severity", "path", "message"}
_DOCUMENT_KEYS = {
    *("about", "kinds", "conditions", "types", "sources", "checks"),
    *("patterns", "sets", "items", "collections", "phases"),
}
_SEVERITIES: dict[object, GridViewDiagnosticSeverity] = {"error": "error", "warning": "warning"}


class RuleDocumentError(ValueError):
    """The rule document has something that this engine cannot run."""


def _is_mapping(value: object) -> TypeGuard[Mapping[object, object]]:
    return isinstance(value, Mapping)


def _contains(values: object, item: object) -> bool:
    if not _is_container(values):
        raise TypeError(f"{values!r} is not a list or map")
    return item in values


def _is_container(value: object) -> TypeGuard[Container[object]]:
    return isinstance(value, Container)


def _sequence(value: object) -> Sequence[object]:
    if is_object_tuple(value) or is_object_list(value):
        return value
    raise TypeError(f"{value!r} is not a list")


def _map(value: object, label: str) -> JsonMap:
    if not is_wire_mapping(value):
        raise RuleDocumentError(f"{label} must be an object")
    return value


def _list(value: object, label: str) -> list[object]:
    if not is_object_list(value):
        raise RuleDocumentError(f"{label} must be a list")
    return value


def _text(value: object, label: str) -> str:
    if not isinstance(value, str):
        raise RuleDocumentError(f"{label} must be text")
    return value


def _limit(raw: JsonMap, key: str) -> float | None:
    value = raw.get(key)
    if value is not None and type(value) is not int:
        raise RuleDocumentError(f"{key} must be an integer")
    return value


def _keys(raw: JsonMap, required: set[str], optional: set[str], label: str) -> None:
    missing, unknown = required - raw.keys(), raw.keys() - required - optional
    if missing or unknown:
        raise RuleDocumentError(f"{label}: missing {sorted(missing)}, unknown {sorted(unknown)}")


def _is_number(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


# A typed spec holds the lists of the wire format as tuples.
_TYPES: dict[str, Callable[[object], bool]] = {
    "null": lambda value: value is None,
    "nonempty_string": lambda value: isinstance(value, str) and value != "",
    "number": _is_number,
    "integer": lambda value: isinstance(value, int) and not isinstance(value, bool),
    "list": is_object_tuple,
    "not_list": lambda value: not is_object_tuple(value),
    "pair": lambda value: is_object_tuple(value) and len(value) == 2,
}


def _read(value: object, steps: list[str]) -> object:
    for at, step in enumerate(steps):
        if value is None:
            return None
        name = step.removesuffix("[]")
        value = value.get(name) if _is_mapping(value) else getattr(value, name)
        if name != step:
            rest = steps[at + 1 :]
            found = [_read(item, rest) for item in _sequence(value)]
            if any(later.endswith("[]") for later in rest):
                return [item for part in found for item in _sequence(part)]
            return found
    return value


class _Compiler:
    """Turns nodes into functions; ``slots`` maps the items in scope to scope positions."""

    def __init__(self, document: JsonMap) -> None:
        self.items = _map(document["items"], "items")
        self.collections = _map(document["collections"], "collections")
        self.sets = _map(document["sets"], "sets")
        self.patterns = _map(document["patterns"], "patterns")
        self.arity = {
            name: len(_list(_map(entry, name).get("args"), f"args of {name}"))
            for table in ("sources", "checks")
            for name, entry in _map(document[table], table).items()
        }
        self.slots = {name: slot for slot, name in enumerate(_ROOTS)}
        self.size = len(_ROOTS)
        self.uniques = 0
        self.used: set[str] = set()
        self.codes: set[str] = set()
        # The "unique" rules to reset for each item of a slot.
        self.resets: dict[int, list[int]] = {}
        self.kinds: dict[str, tuple[set[str], set[str], Callable[[JsonMap], Test]]] = {
            "unique": ({"value", "within"}, set(), self._unique),
            "reference": ({"value"}, {"in", "type"}, self._reference),
            "count": (set(), {"of", "items", "min", "max"}, self._count),
            "one_of": ({"value", "values"}, {"by", "also"}, self._one_of),
            "pattern": ({"value", "pattern"}, set(), self._pattern),
            "type": ({"value", "type"}, {"min"}, self._type),
        }

    # --- references and text

    def ref(self, raw: object) -> Getter:
        text = _text(raw, "reference")
        head, _, field = text.partition(".")
        if head == "sets":
            values = self._set(text)
            return lambda scope: values
        name, marker, index = head.partition("@")
        slot = self.slots.get(name)
        if slot is None:
            raise RuleDocumentError(f"{text!r}: {name!r} is not in scope")
        if marker:
            if index != "index" or field or name in _ROOTS:
                raise RuleDocumentError(f"unknown reference {text!r}")
            slot += 1
        if not field:
            return lambda scope: scope[slot]
        if field not in _list(self.items[name], f"fields of {name}"):
            raise RuleDocumentError(f"{name!r} has no field {field!r}")
        steps = field.split(".")
        if steps == [field]:
            get = attrgetter(field)
            return lambda scope: get(scope[slot])
        return lambda scope: _read(scope[slot], steps)

    def _set(self, raw: object) -> list[object]:
        """A list of constants, written in place or as ``sets.name``."""
        if isinstance(raw, str):
            head, _, name = raw.partition(".")
            raw = self.sets.get(name) if head == "sets" else None
        return _list(raw, "a set")

    def text(self, raw: object) -> Callable[[Scope], str]:
        parts: list[tuple[str, Getter | None, bool]] = []
        for literal, name, spec, conversion in Formatter().parse(_text(raw, "path or message")):
            if spec or conversion not in (None, "r"):
                raise RuleDocumentError(f"unknown placeholder format in {raw!r}")
            get = None if name is None else self.ref(name)
            parts.append((literal, get, conversion == "r"))

        def render(scope: Scope) -> str:
            return "".join(
                literal
                if get is None
                else f"{literal}{get(scope)!r}"
                if quoted
                else f"{literal}{get(scope)}"
                for literal, get, quoted in parts
            )

        return render

    # --- tests: kinds and conditions

    def _unique(self, raw: JsonMap) -> Test:
        value, within = self.ref(raw["value"]), _text(raw["within"], "within")
        if within not in self.slots:
            raise RuleDocumentError(f"within: {within!r} is not in scope")
        rule = self.uniques
        self.uniques += 1
        self.resets.setdefault(self.slots[within], []).append(rule)

        def test(scope: Scope) -> bool:
            seen, item = scope.seen[rule], value(scope)
            if item in seen:
                return False
            seen.add(item)
            return True

        return test

    def _reference(self, raw: JsonMap) -> Test:
        value = self.ref(raw["value"])
        if ("in" in raw) == ("type" in raw):
            raise RuleDocumentError("reference needs one of 'in' and 'type'")
        if "in" in raw:
            known = self.ref(raw["in"])
            return lambda scope: _contains(known(scope), value(scope))
        names = _list(raw["type"], "type")
        if unknown := [name for name in names if name not in BLOCK_CLASSES]:
            raise RuleDocumentError(f"unknown block types {unknown}")
        classes = tuple(cls for name, cls in BLOCK_CLASSES.items() if name in names)
        blocks = self.slots["blocks"]

        def test(scope: Scope) -> bool:
            index = scope[blocks]
            block = index.get(value(scope)) if _is_mapping(index) else None
            return block is None or isinstance(block, classes)

        return test

    def _count(self, raw: JsonMap) -> Test:
        low, high = _limit(raw, "min") or 0, _limit(raw, "max")
        top = float("inf") if high is None else high
        if ("of" in raw) == ("items" in raw):
            raise RuleDocumentError("count needs one of 'of' and 'items'")
        if "items" in raw:
            items = self.ref(raw["items"])
            return lambda scope: low <= len(_sequence(items(scope))) <= top
        refs = [self.ref(ref) for ref in _list(raw["of"], "of")]
        return lambda scope: low <= sum(1 for ref in refs if ref(scope)) <= top

    def _one_of(self, raw: JsonMap) -> Test:
        value = self.ref(raw["value"])
        if "by" in raw:
            by = self.ref(raw["by"])
            table = {key: self._set(item) for key, item in _map(raw["values"], "values").items()}

            def test(scope: Scope) -> bool:
                key = by(scope)
                allowed = table.get(key) if isinstance(key, str) else None
                return allowed is None or value(scope) in allowed

            return test
        values = self._set(raw["values"])
        if "also" not in raw:
            return lambda scope: value(scope) in values
        also = self.ref(raw["also"])
        return lambda scope: value(scope) in values or _contains(also(scope), value(scope))

    def _pattern(self, raw: JsonMap) -> Test:
        value = self.ref(raw["value"])
        pattern = self.patterns.get(_text(raw["pattern"], "pattern"))
        match = re.compile(_text(pattern, f"pattern {raw['pattern']!r}")).fullmatch

        def test(scope: Scope) -> bool:
            text = value(scope)
            return isinstance(text, str) and match(text) is not None

        return test

    def _type(self, raw: JsonMap) -> Test:
        has_type = self._has_type([raw["value"], raw["type"]])
        low = _limit(raw, "min")
        if low is None:
            return has_type
        if raw["type"] != "integer":
            raise RuleDocumentError("'min' needs the type 'integer'")
        value = self.ref(raw["value"])

        def test(scope: Scope) -> bool:
            number = value(scope)
            return has_type(scope) and isinstance(number, int) and number >= low

        return test

    def _has_type(self, raw: object) -> Test:
        value, name = self._pair(raw)
        test = _TYPES.get(_text(name, "type"))
        if test is None:
            raise RuleDocumentError(f"unknown type {name!r}")
        return lambda scope: test(value(scope))

    def _pair(self, raw: object) -> tuple[Getter, object]:
        pair = _list(raw, "condition")
        if len(pair) != 2:
            raise RuleDocumentError(f"{pair} must have two items")
        return self.ref(pair[0]), pair[1]

    def _condition(self, name: str, raw: object) -> Test:
        if name == "check":
            return self._check(_list(raw, "check"))
        if name == "type":
            return self._has_type(raw)
        if name in ("set", "not_null"):
            ref = self.ref(raw)
            if name == "set":
                return lambda scope: bool(ref(scope))
            return lambda scope: ref(scope) is not None
        value, constant = self._pair(raw)
        if name == "equals":
            return lambda scope: value(scope) == constant
        if name == "in":
            allowed = self._set(constant)
            return lambda scope: value(scope) in allowed
        raise RuleDocumentError(f"unknown condition {name!r}")

    def _check(self, raw: list[object]) -> Test:
        name, args = _text(raw[0] if raw else None, "check"), raw[1:]
        check = CHECKS.get(name)
        if check is None or len(args) != self.arity[name]:
            raise RuleDocumentError(f"unknown check or wrong arguments: {raw}")
        refs = [self.ref(arg) for arg in args]
        return lambda scope: check(*[ref(scope) for ref in refs])

    def when(self, raw: JsonMap) -> list[Test]:
        conditions = _map(raw.get("when", {}), "when")
        return [self._condition(name, value) for name, value in conditions.items()]

    # --- nodes

    def node(self, value: object, inherited: JsonMap) -> Node:
        raw = _map(value, "rule")
        report = {**inherited, **{key: raw[key] for key in _REPORT & raw.keys()}}
        return self._group(raw, report) if "rules" in raw else self._rule(raw, report)

    def _rule(self, raw: JsonMap, report: JsonMap) -> Node:
        if "check" in raw:
            _keys(raw, {"check", "args"}, {"when", *_REPORT}, "check")
            test = self._check([raw["check"], *_list(raw["args"], "args")])
        else:
            kind = _text(raw.get("kind"), "kind")
            if kind not in self.kinds:
                raise RuleDocumentError(f"unknown rule kind {kind!r}")
            required, optional, compile_kind = self.kinds[kind]
            _keys(raw, {"kind", *required}, {"when", *_REPORT, *optional}, kind)
            test = compile_kind(raw)
        _keys(report, {"code", "path", "message"}, {"severity"}, "report")
        code, path, message = (
            _text(report["code"], "code"),
            self.text(report["path"]),
            self.text(report["message"]),
        )
        self.codes.add(code)
        severity = _SEVERITIES.get(report.get("severity", "error"))
        if severity is None:
            raise RuleDocumentError(f"unknown severity {report['severity']!r}")
        when = self.when(raw)

        def run(scope: Scope, out: list[GridViewDiagnostic]) -> bool:
            for condition in when:
                if not condition(scope):
                    return False
            if test(scope):
                return False
            out.append(GridViewDiagnostic(severity, code, path(scope), message(scope)))
            return True

        return run

    def _group(self, raw: JsonMap, report: JsonMap) -> Node:
        _keys(raw, {"rules"}, {"each", "when", "first", *_REPORT}, "group")
        each = raw.get("each", [])
        chain = [each] if isinstance(each, str) else _list(each, "each")
        if len(chain) > 1:
            inner = {**raw, "each": chain[1:]}
            return self._each(chain[0], {"rules": [inner]}, report)
        return self._each(chain[0], raw, report) if chain else self._body(raw, report)

    def _body(self, raw: JsonMap, report: JsonMap) -> Node:
        when = self.when(raw)
        nodes = [self.node(rule, report) for rule in _list(raw["rules"], "rules")]
        first = raw.get("first", False)
        if not isinstance(first, bool):
            raise RuleDocumentError("first must be true or false")

        def run(scope: Scope, out: list[GridViewDiagnostic]) -> bool:
            for condition in when:
                if not condition(scope):
                    return False
            reported = False
            for node in nodes:
                if node(scope, out):
                    if first:
                        return True
                    reported = True
            return reported

        return run

    def _each(self, name: object, raw: JsonMap, report: JsonMap) -> Node:
        if name not in self.collections:
            raise RuleDocumentError(f"unknown collection {name!r}")
        collection = _map(self.collections[_text(name, "each")], f"collection {name!r}")
        self.used.add(_text(name, "each"))
        _keys(collection, {"item", "source", "args"}, {"type"}, f"collection {name!r}")
        source = _text(collection["source"], "source")
        args = _list(collection["args"], "args")
        if source not in SOURCES or len(args) != self.arity[source]:
            raise RuleDocumentError(f"collection {name!r}: unknown source or wrong arguments")
        if ("type" in collection) != (source in ("block", "action")):
            raise RuleDocumentError(f"collection {name!r}: 'type' belongs to block and action")
        refs = [self.ref(arg) for arg in args]
        if "type" in collection:
            kind = collection["type"]
            if kind not in self._set(f"sets.{source}_types"):
                raise RuleDocumentError(f"collection {name!r}: unknown {source} type {kind!r}")
            refs.append(lambda scope: kind)
        item = _text(collection["item"], "item")
        if item in self.slots or item not in self.items:
            raise RuleDocumentError(f"collection {name!r}: item {item!r} is unknown or in use")
        slot = self.slots[item] = self.size
        self.size += 2
        body = self._body(raw, report)
        del self.slots[item]
        resets = self.resets.pop(slot, [])
        first = raw.get("first", False)
        iterate = SOURCES[source]

        def run(scope: Scope, out: list[GridViewDiagnostic]) -> bool:
            reported = False
            for index, value in enumerate(iterate(*[ref(scope) for ref in refs])):
                scope[slot], scope[slot + 1] = value, index
                for rule in resets:
                    scope.seen[rule].clear()
                if body(scope, out):
                    if first:
                        return True
                    reported = True
            return reported

        return run


class RuleSet:
    """The compiled rule document."""

    def __init__(self, raw: object) -> None:
        document = _map(raw, "the rule document")
        _keys(document, _DOCUMENT_KEYS, set(), "the rule document")
        compiler = _Compiler(document)
        for table, known in (
            ("kinds", compiler.kinds),
            ("conditions", _CONDITIONS),
            ("types", _TYPES),
            ("sources", SOURCES),
            ("checks", CHECKS),
        ):
            _keys(_map(document[table], table), set(known), set(), table)
        phases = _map(document["phases"], "phases")
        _keys(phases, {"wire_policy", "spec"}, set(), "phases")
        self._phases: dict[str, list[Node]] = {}
        self.codes: dict[str, frozenset[str]] = {}  # What the rules of each phase can report.
        for name, nodes in phases.items():
            compiler.codes = set()
            self._phases[name] = [compiler.node(node, {}) for node in _list(nodes, name)]
            self.codes[name] = frozenset(compiler.codes)
        _keys(compiler.collections, compiler.used, set(), "collections that no rule uses")
        self._size, self._uniques = compiler.size, compiler.uniques
        self._sets = {name: _list(values, name) for name, values in compiler.sets.items()}

    def names(self, name: str) -> frozenset[str]:
        """The texts in ``sets[name]``."""
        return frozenset(_text(item, name) for item in self._sets[name])

    def run(
        self, phase: str, spec: GridViewSpec, policy: GridViewPolicy
    ) -> list[GridViewDiagnostic]:
        scope = Scope([spec, policy, build_block_index(spec), collect_area_ids(spec.layout.root)])
        scope.extend([None] * (self._size - len(scope)))
        scope.seen = [set() for _ in range(self._uniques)]
        diagnostics: list[GridViewDiagnostic] = []
        for node in self._phases[phase]:
            node(scope, diagnostics)
        return diagnostics


def read_rule_document() -> object:
    """The packaged rule document, as parsed JSON."""
    name = "schema/grid-view-spec.rules.v2.json"
    text = resources.files("grid_view_spec").joinpath(name).read_text(encoding="utf-8")
    document: object = json.loads(text)
    return document


RULES = RuleSet(read_rule_document())
