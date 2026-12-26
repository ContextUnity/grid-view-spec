"""Guard: encoded wire output must conform to grid-view-spec.v2.json."""

from __future__ import annotations

import json
from collections.abc import Iterator, Mapping
from dataclasses import MISSING, Field, fields, is_dataclass
from importlib import resources
from pathlib import Path

import jsonschema
import pytest

from grid_view_spec.mcp.examples import FIXTURE_CASE_IDS, load_fixture
from grid_view_spec.types.a2ui import A2UIPatch, A2UIPatchOp
from grid_view_spec.types.actions import GridViewActionBase
from grid_view_spec.types.block_base import GridViewBlockBase
from grid_view_spec.types.content import GridViewCardGroup, GridViewCardGroups
from grid_view_spec.types.form import (
    GridViewField,
    GridViewFieldCondition,
    GridViewFieldset,
    GridViewForm,
    GridViewValidator,
)
from grid_view_spec.types.header import GridViewHeader
from grid_view_spec.types.json import is_json_object, is_json_value_list
from grid_view_spec.types.layout import GridViewArea, GridViewLayout
from grid_view_spec.types.lazy import GridViewLazyResponse
from grid_view_spec.types.spec import GridViewSpec
from grid_view_spec.types.table_v2 import GridViewColumn, GridViewTable, GridViewTablePagination
from grid_view_spec.types.wire import (
    is_object_dict,
    is_object_list,
    is_object_tuple,
    is_wire_mapping,
)
from grid_view_spec.validate import spec_to_wire
from grid_view_spec.validate.wire import WireError
from grid_view_spec.wire_decode import decode_spec
from tests.wire_helpers import put

ROOT = Path(__file__).resolve().parents[1]
SCHEMA_PATH = ROOT / "schema" / "grid-view-spec.v2.json"
PACKAGED_SCHEMA_PATH = "schema/grid-view-spec.v2.json"


def _block_types(wire: Mapping[str, object]) -> list[object]:
    blocks = wire["blocks"]
    assert is_json_value_list(blocks)
    return [block["type"] for block in blocks if is_json_object(block)]


@pytest.fixture(scope="module")
def grid_view_spec_v2_schema() -> dict[str, object]:
    return json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))


def test_schema_toolbar_contains_clear_all(
    grid_view_spec_v2_schema: dict[str, object],
) -> None:
    """GridViewToolbar definition in the packaged schema must declare clear_all."""
    defs = grid_view_spec_v2_schema["$defs"]
    assert is_json_object(defs)
    toolbar_def = defs["GridViewToolbar"]
    assert is_json_object(toolbar_def)
    # allOf[1] is the object shape with properties
    all_of = toolbar_def["allOf"]
    assert is_json_value_list(all_of)
    all_of_item = all_of[1]
    assert is_json_object(all_of_item)
    properties = all_of_item["properties"]
    assert is_json_object(properties)
    assert "clear_all" in properties, "clear_all missing from GridViewToolbar schema"
    clear_all = properties["clear_all"]
    assert is_json_object(clear_all)
    assert clear_all["type"] == "boolean"


def test_packaged_schema_matches_repo_schema() -> None:
    repo_schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    resource = resources.files("grid_view_spec").joinpath(PACKAGED_SCHEMA_PATH)
    packaged_schema = json.loads(resource.read_text(encoding="utf-8"))
    assert repo_schema == packaged_schema


@pytest.mark.parametrize("case", list(FIXTURE_CASE_IDS))
def test_spec_to_wire_conforms_to_v2_schema(
    case: str,
    grid_view_spec_v2_schema: dict[str, object],
) -> None:
    """Every published example encodes to wire JSON the schema accepts."""
    spec = load_fixture(case)
    assert spec is not None
    jsonschema.validate(spec_to_wire(spec), grid_view_spec_v2_schema)


def test_card_groups_block_conforms_to_v2_schema(
    grid_view_spec_v2_schema: dict[str, object],
) -> None:
    """A GridViewCardGroups block with nested groups must validate against the schema."""
    spec = GridViewSpec(
        id="card_groups_page",
        blocks=(
            GridViewCardGroups(
                id="groups_block",
                groups=(
                    GridViewCardGroup(id="open", title="Open", count=5),
                    GridViewCardGroup(
                        id="closed",
                        title="Closed",
                        tone="success",
                        items=("c1", "c2"),
                        count="12",
                        empty_message="No items",
                    ),
                ),
            ),
        ),
        layout=GridViewLayout(root=GridViewArea(id="root", blocks=("groups_block",))),
    )
    wire = spec_to_wire(spec)
    jsonschema.validate(wire, grid_view_spec_v2_schema)
    assert _block_types(wire) == ["card_groups"]


def test_table_pagination_block_conforms_to_v2_schema(
    grid_view_spec_v2_schema: dict[str, object],
) -> None:
    """A GridViewTable carrying a GridViewTablePagination must validate against the schema."""
    spec = GridViewSpec(
        id="pagination_page",
        blocks=(
            GridViewTable(
                id="paged_table",
                columns=(GridViewColumn(id="name", label="Name", field="name"),),
                pagination=GridViewTablePagination(
                    page=2,
                    page_size=10,
                    total=95,
                    mode="server",
                    page_size_options=(10, 25, 50),
                ),
            ),
        ),
        layout=GridViewLayout(root=GridViewArea(id="root", blocks=("paged_table",))),
    )
    wire = spec_to_wire(spec)
    jsonschema.validate(wire, grid_view_spec_v2_schema)
    assert _block_types(wire) == ["table"]


def test_header_section_presentation_conforms_to_v2_schema(
    grid_view_spec_v2_schema: dict[str, object],
) -> None:
    """A GridViewHeader with presentation=section must validate against the schema."""
    spec = GridViewSpec(
        id="section_page",
        blocks=(GridViewHeader(id="sec_header", title="Section", presentation="section"),),
        layout=GridViewLayout(root=GridViewArea(id="root", blocks=("sec_header",))),
    )
    wire = spec_to_wire(spec)
    jsonschema.validate(wire, grid_view_spec_v2_schema)
    assert _block_types(wire) == ["header"]


def test_form_with_validators_and_fieldsets_conforms_to_v2_schema(
    grid_view_spec_v2_schema: dict[str, object],
) -> None:
    """A GridViewForm with fields, validators, fieldsets, values, and errors must validate."""
    spec = GridViewSpec(
        id="form_page",
        blocks=(
            GridViewForm(
                id="entry_form",
                fields=(
                    GridViewField(
                        name="email",
                        label="Email",
                        type="text",
                        required=True,
                        placeholder="you@example.com",
                        validators=(
                            GridViewValidator(kind="required"),
                            GridViewValidator(kind="email", message="Invalid email"),
                        ),
                        visible_when=GridViewFieldCondition(field="kind", equals="contact"),
                    ),
                ),
                fieldsets=(
                    GridViewFieldset(id="main", label="Main", fields=("email",), columns=2),
                ),
                values={"email": ""},
                errors={"email": ("Invalid email",)},
            ),
        ),
        layout=GridViewLayout(root=GridViewArea(id="root", blocks=("entry_form",))),
    )
    wire = spec_to_wire(spec)
    jsonschema.validate(wire, grid_view_spec_v2_schema)
    assert _block_types(wire) == ["form"]


# Plain strings in the schema; the decoder replaces a value outside its list.
_KNOWN_WORDS = {"variant": "primary", "tone": "danger", "badge_tone": "danger"}

Node = Mapping[str, object]


def _node(value: object) -> Node:
    assert is_wire_mapping(value), f"expected a schema object, got {value!r}"
    return value


def _nodes(value: object) -> list[Node]:
    return [_node(item) for item in value] if is_object_list(value) else []


class _Schema:
    def __init__(self, document: Node) -> None:
        self.root = document
        self.defs = {**_node(document["$defs"]), "GridViewSpec": document}

    def resolve(self, node: Node) -> Node:
        ref = node.get("$ref")
        if not isinstance(ref, str):
            return node
        return self.root if ref == "#" else _node(self.defs[ref.removeprefix("#/$defs/")])

    def properties(self, node: Node) -> dict[str, Node]:
        """Return the properties of an object, with those of its base definitions."""
        node = self.resolve(node)
        found: dict[str, Node] = {}
        for part in _nodes(node.get("allOf")):
            found.update(self.properties(part))
        found.update({k: _node(v) for k, v in _node(node.get("properties", {})).items()})
        return found

    def required(self, node: Node) -> set[object]:
        node = self.resolve(node)
        own = node.get("required")
        names = set(own) if is_object_list(own) else set[object]()
        return names.union(*(self.required(part) for part in _nodes(node.get("allOf"))))

    def properties_of(self, node: Node, value: object) -> dict[str, Node]:
        """Return the properties for a typed value; a union or open field uses its type name."""
        name = type(value).__name__
        found = self.properties(node) or self.properties(_node(self.defs.get(name, {})))
        assert found, f"{name}: the schema has no definition for this type"
        return found

    def sample(self, node: Node, name: str = "", seen: frozenset[str] = frozenset()) -> object:
        """Return a value that differs from the default in every field."""
        ref = node.get("$ref")
        if ref == "#/$defs/JsonValue":
            return "x"
        if isinstance(ref, str):
            name = ref.rpartition("/")[2]
        brief = name in seen
        node = self.resolve(node)
        properties = self.properties(node)
        if properties:
            names = self.required(node) if brief else set(properties)
            return {
                key: self.sample(item, f"{name}.{key}", seen | {name})
                for key, item in properties.items()
                if key in names
            }
        options = [item for item in _nodes(node.get("oneOf")) if item.get("type") != "null"]
        if options or "allOf" in node:
            options = options or _nodes(node["allOf"])
            best = next((item for item in options if "$ref" in item), options[-1])
            return self.sample(best, name, seen)
        if "const" in node:
            return node["const"]
        default, choices, kind = node.get("default"), node.get("enum"), node.get("type")
        if is_object_list(choices):
            return next(item for item in choices if item and item != default)
        kind = kind[0] if is_object_list(kind) else kind
        if kind in ("array", "object"):
            item = _node(node.get("items", node.get("additionalProperties", {})))
            if kind == "object":
                return {"x": self.sample(item, name, seen) if item else "x"}
            union = _nodes(self.resolve(item).get("oneOf"))
            if union:
                known = {str(option["$ref"]).rpartition("/")[2] for option in union}
                inner = str(item["$ref"]).rpartition("/")[2]
                return [
                    self.sample(option, "", seen | (known if inner in seen else {inner}))
                    for option in union
                ]
            return [self.sample(item, name, seen) if item else {"x": "x"}]
        word = _KNOWN_WORDS.get(name.rpartition(".")[2], "x")
        return {"string": word, "integer": 3, "boolean": default is not True}[str(kind)]

    def types(self, node: Node) -> set[str]:
        """Return the JSON types that a node allows; an open node allows all of them."""
        node = self.resolve(node)
        if options := _nodes(node.get("oneOf")):
            return set[str]().union(*(self.types(option) for option in options))
        if parts := _nodes(node.get("allOf")):
            return set(_JSON_VALUES).intersection(*(self.types(part) for part in parts))
        stated = node.get("type")
        found = {str(item) for item in stated} if is_object_list(stated) else {str(stated)}
        if stated is None:
            words = node.get("enum", [node["const"]] if "const" in node else None)
            if not is_object_list(words):
                return set(_JSON_VALUES)
            found = {"null" if word is None else "string" for word in words}
        return found | ({"integer"} if "number" in found else set[str]())

    @staticmethod
    def kind(value: object) -> str:
        return next(kind for kind, new in _JSON_VALUES.items() if type(new) is type(value))

    def places(
        self, node: Node, value: object, name: str, *place: str | int
    ) -> Iterator[tuple[tuple[str | int, ...], str, set[str]]]:
        """Yield the place, field name and allowed JSON types of everything in a sample."""
        if place:
            yield place, name, self.types(node)
        ref = node.get("$ref")
        name = ref.rpartition("/")[2] if isinstance(ref, str) else name
        node = self.resolve(node)
        if options := _nodes(node.get("oneOf", node.get("allOf"))):
            for option in () if self.properties(node) else options:
                fields_of = self.properties(option)
                if self.kind(value) in self.types(option) and (
                    not fields_of
                    or not is_wire_mapping(value)
                    or value.keys() <= fields_of.keys()
                    and fields_of.get("type", {}).get("const") in (None, value.get("type"))
                ):
                    yield from list(self.places(option, value, name, *place))[1:]
                    return
        if is_object_list(value):
            item = _node(node.get("items", {}))
            for index, entry in enumerate(value):
                yield from self.places(item, entry, name, *place, index)
        elif is_wire_mapping(value):
            properties = self.properties(node)
            rest = _node(node.get("additionalProperties") or {})
            for key, entry in value.items():
                found = f"{name}.{key}" if key in properties else name
                yield from self.places(properties.get(key, rest), entry, found, *place, key)

    def typed_values(self, node: Node, value: object) -> Iterator[tuple[object, dict[str, Node]]]:
        """Yield every dataclass value in the tree with the schema properties of its fields."""
        if is_object_tuple(value):
            for item in value:
                yield from self.typed_values(_node(self.resolve(node).get("items", {})), item)
        elif is_dataclass(value):
            properties = self.properties_of(node, value)
            yield value, properties
            for field in fields(value):
                yield from self.typed_values(
                    properties.get(field.name, {}), getattr(value, field.name)
                )

    def declared(self, node: Node, default: object, python: object) -> object:
        """Return a declared default with the omitted fields of an object filled in."""
        if not is_dataclass(python):
            return default
        return {
            key: self.declared(
                item, _node(default).get(key, item.get("default")), getattr(python, key)
            )
            for key, item in self.properties_of(node, python).items()
        }


def _python_default(field: Field[object]) -> object:
    return field.default if field.default_factory is MISSING else field.default_factory()


def _encode(value: object, without_defaults_of: type | None = None) -> object:
    """Encode a typed value, leaving out the fields with a default in one type."""
    if is_dataclass(value):
        return {
            field.name: _encode(getattr(value, field.name), without_defaults_of)
            for field in fields(value)
            if type(value) is not without_defaults_of
            or (field.name == "type" and isinstance(value, (GridViewBlockBase, GridViewActionBase)))
            or _python_default(field) is MISSING
        }
    if is_object_dict(value):
        return {key: _encode(item, without_defaults_of) for key, item in value.items()}
    if is_object_tuple(value):
        return [_encode(item, without_defaults_of) for item in value]
    return value


def _json(value: object) -> str:
    """Compare as JSON text, so that ``0``, ``false`` and ``null`` differ."""
    return json.dumps(_encode(value), sort_keys=True)


def _lost(sent: object, kept: object, path: str) -> Iterator[str]:
    if is_wire_mapping(sent) and is_wire_mapping(kept):
        for key, item in sent.items():
            yield from _lost(item, kept.get(key), f"{path}.{key}")
    elif is_object_list(sent) and is_object_list(kept) and len(sent) == len(kept):
        for index, item in enumerate(sent):
            label = item.get("type", index) if is_wire_mapping(item) else index
            yield from _lost(item, kept[index], f"{path}[{label}]")
    elif sent != kept:
        yield f"{path}: sent {sent!r}, kept {kept!r}"


def test_decoder_keeps_every_declared_field(grid_view_spec_v2_schema: dict[str, object]) -> None:
    schema = _Schema(grid_view_spec_v2_schema)
    wire = schema.sample(schema.root, "#")
    assert list(_lost(wire, spec_to_wire(decode_spec(wire)), "GridViewSpec")) == []


_JSON_VALUES: dict[str, object] = {
    "string": "zzz",
    "integer": 5,
    "number": 1.5,
    "boolean": True,
    "null": None,
    "array": [],
    "object": {},
}


def test_decoder_refuses_exactly_the_types_that_the_schema_refuses(
    grid_view_spec_v2_schema: dict[str, object],
) -> None:
    """Every property of the schema takes a value of each JSON type in turn."""
    schema = _Schema(grid_view_spec_v2_schema)
    wire = schema.sample(schema.root, "#")
    problems: set[str] = set()
    for place, name, types in schema.places(schema.root, wire, "#"):
        for kind, new in _JSON_VALUES.items():
            try:
                decode_spec(put(wire, place, new))
            except WireError as exc:
                # The surfaces of table settings are judged together.
                word = kind == "string" and name == "GridViewTableSettings"
                here = exc.path == ".".join(map(str, place[:-1] if word else place))
                if not here and (kind == "string" or kind not in types):
                    problems.add(f"{name}: {kind} is reported at {exc.path}")
                # Of an allowed type, only an unknown word, an object without its keys and
                # empty table settings may be refused.
                judged = (
                    kind == "object"
                    or (kind == "string" and not str(exc).startswith("expected"))
                    or (kind == "array" and name == "GridViewTable.settings")
                )
                if kind in types and here and not judged:
                    problems.add(f"{name}: {kind} is allowed by the schema only")
            else:
                if kind not in types:
                    problems.add(f"{name}: {kind} is allowed by the decoder only")
    assert sorted(problems) == []


def test_schema_python_and_decoder_agree_on_defaults(
    grid_view_spec_v2_schema: dict[str, object],
) -> None:
    schema = _Schema(grid_view_spec_v2_schema)
    spec = decode_spec(schema.sample(schema.root, "#"))
    roots: tuple[tuple[Node, object], ...] = (
        (schema.root, spec),
        ({"$ref": "#/$defs/GridViewLazyResponse"}, GridViewLazyResponse(block_id="x")),
        (
            {"$ref": "#/$defs/A2UIPatch"},
            A2UIPatch(ops=(A2UIPatchOp(op="remove_block", block_id="x"),)),
        ),
    )
    problems: set[str] = set()
    for node, root in roots:
        for value, properties in schema.typed_values(node, root):
            assert is_dataclass(value)
            name = type(value).__name__
            python = {field.name: field for field in fields(value)}
            problems.update(f"{name}.{key}: only in Python" for key in python.keys() - properties)
            problems.update(
                f"{name}.{key}: only in the schema" for key in properties - python.keys()
            )
            for key in python.keys() & properties:
                item, default = properties[key], _python_default(python[key])
                declared = item.get("const", item.get("default", MISSING))
                if default is MISSING or declared is MISSING:
                    if default is not MISSING or "default" in item:
                        problems.add(f"{name}.{key}: only one of schema and Python has a default")
                elif _json(schema.declared(item, declared, default)) != _json(default):
                    problems.add(f"{name}.{key}: schema {declared!r}, Python {default!r}")
    for kind in {type(value) for value, _ in schema.typed_values(schema.root, spec)}:
        decoded = decode_spec(_encode(spec, without_defaults_of=kind))
        for value, _ in schema.typed_values(schema.root, decoded):
            if type(value) is not kind or not is_dataclass(value):
                continue
            for field in fields(value):
                default, actual = _python_default(field), getattr(value, field.name)
                if default is not MISSING and _json(actual) != _json(default):
                    problems.add(
                        f"{kind.__name__}.{field.name}: decoder {actual!r}, Python {default!r}"
                    )
    assert sorted(problems) == []
