"""Tests for grid_view_spec.mcp foundation tools."""

from __future__ import annotations

import ast
import asyncio
import importlib
import io
import json
import os
import re
import subprocess
import sys
from dataclasses import replace
from importlib import resources
from operator import attrgetter
from pathlib import Path
from typing import TypeGuard, get_args

import pytest
from fastmcp import Client
from fastmcp.client.transports import StdioTransport
from fastmcp.exceptions import ToolError
from mcp_types import TextContent
from starlette.applications import Starlette
from starlette.routing import Mount, Route

import grid_view_spec
from grid_view_spec import __version__
from grid_view_spec.backends.starlette import GridView
from grid_view_spec.mcp.a2ui import run_a2ui_catalog, run_apply_patch
from grid_view_spec.mcp.catalog import (
    HOST_BACKENDS,
    HTTP_ROUTES,
    run_catalog,
)
from grid_view_spec.mcp.envelope import McpEnvelope, envelope
from grid_view_spec.mcp.examples import FIXTURE_CASE_IDS, load_fixture, run_examples
from grid_view_spec.mcp.normalize import run_normalize
from grid_view_spec.mcp.schema import SCHEMA_TARGETS, get_schema, run_schema
from grid_view_spec.mcp.stdio import McpServer, McpTool
from grid_view_spec.mcp.validate import run_validate
from grid_view_spec.types.blocks import GridViewBlock
from grid_view_spec.types.content import GridViewContent
from grid_view_spec.types.layout import GridViewArea, GridViewLayout
from grid_view_spec.types.result import GridViewPolicy
from grid_view_spec.types.spec import GridViewSpec
from grid_view_spec.types.wire import is_wire_mapping
from grid_view_spec.validate import spec_from_wire, spec_to_wire, validate_spec
from grid_view_spec.validate.rules import read_rule_document
from tests.gridviewspec_fixtures import minimal_valid_spec
from tests.wire_helpers import as_str, put


def _is_dict(value: object) -> TypeGuard[dict[str, object]]:
    return isinstance(value, dict)


def _is_list(value: object) -> TypeGuard[list[object]]:
    return isinstance(value, list)


def _obj(value: object) -> dict[str, object]:
    """Narrow an envelope ``data``/``dict`` value to ``dict[str, object]`` for typed access."""
    assert _is_dict(value), f"expected dict, got {type(value)!r}"
    return value


def _list(value: object) -> list[object]:
    assert _is_list(value), f"expected list, got {type(value)!r}"
    return value


def _is_sequence(value: object) -> TypeGuard[list[object] | tuple[object, ...]]:
    return isinstance(value, (list, tuple))


def _list_or_tuple(value: object) -> list[object] | tuple[object, ...]:
    assert _is_sequence(value), f"expected a sequence, got {type(value)!r}"
    return value


# The installed command, started as a process of its own, as an MCP client starts it.
_COMMAND = str(Path(sys.executable).with_name("gridviewspec-mcp"))


def _client(mode: str = "auto") -> Client[StdioTransport]:
    """An MCP client that is not ours, so that other code checks the protocol."""
    return Client(StdioTransport(_COMMAND, [], keep_alive=False), mode=mode)


def _load_fixture(case: str) -> GridViewSpec:
    fixture = load_fixture(case)
    assert fixture is not None, f"unknown fixture case: {case!r}"
    return fixture


@pytest.mark.parametrize("case", list(FIXTURE_CASE_IDS))
def test_each_example_spec_validates_clean(case: str) -> None:
    """Every MCP example case passes validation, including the strict unknown-config policy."""
    result = validate_spec(_load_fixture(case))
    assert result.ok, [
        (d.code, d.path, d.message) for d in result.diagnostics if d.severity == "error"
    ]
    wire = spec_to_wire(_load_fixture(case))
    policy = GridViewPolicy(strict_unknown_config=True)
    if case == "rich_spec":
        # It exercises every field, assets included, which the default policy refuses.
        refused = run_validate(wire, policy=policy)
        assert {item["code"] for item in refused["diagnostics"]} == {"POLICY_DENIED"}
        policy = replace(policy, allow_template_assets=True)
    strict = run_validate(wire, policy=policy)
    assert strict["ok"] is True, strict["diagnostics"]


def test_envelope_ok_when_no_error_diagnostics() -> None:
    result = envelope("gridview_catalog", {"root": "GridViewSpec"}, [])
    assert result["ok"] is True
    assert result["tool"] == "gridview_catalog"
    assert "data" in result
    assert result["diagnostics"] == []


def test_envelope_not_ok_when_error_present() -> None:
    result = envelope(
        "gridview_validate",
        {"spec": {}},
        [{"severity": "error", "code": "x", "path": "", "message": "bad"}],
    )
    assert result["ok"] is False


def test_gridview_catalog_payload() -> None:
    result = run_catalog()
    assert result["ok"] is True
    assert result["tool"] == "gridview_catalog"
    data = result["data"]
    assert data["root"] == "GridViewSpec"
    assert data["blocks"] == [block.__name__ for block in get_args(GridViewBlock)]
    registries_obj = data.get("registries")
    assert is_wire_mapping(registries_obj)
    assert "image" in _list(registries_obj.get("ag_grid_renderers"))
    column = _obj(run_schema(target="GridViewColumn")["data"]["schema"])
    column_properties = _obj(column["properties"])
    assert {"editable", "editor", "renderer", "currency_formatter"} <= set(column_properties)
    codes = _obj(data["diagnostic_codes"])
    assert "EDITOR_SELECT_WITHOUT_OPTIONS" in _list(codes["validate"])
    assert "INVALID_WIRE" in _obj(codes["tool"])
    assert "area_types" in data
    assert "rules" in data
    table_settings = _obj(data["table_settings"])
    assert table_settings["surfaces"] == ["drawer", "modal"]
    meaning = as_str(table_settings["meaning"])
    assert "membership controls" in meaning
    assert "order has no semantic effect" in meaning
    wire = table_settings["wire"]
    assert isinstance(wire, str)
    assert "GridViewTable.settings" in wire


def test_gridview_table_schema_exposes_settings_and_toolbar_contract() -> None:
    table = _obj(run_schema(target="GridViewTable")["data"]["schema"])
    all_of = _list(table["allOf"])
    properties = next(_obj(item)["properties"] for item in all_of if "properties" in _obj(item))
    assert "settings" in _obj(properties)
    toolbar = _obj(run_schema(target="GridViewToolbar")["data"]["schema"])
    toolbar_all_of = _list(toolbar["allOf"])
    toolbar_properties = next(
        _obj(item)["properties"] for item in toolbar_all_of if "properties" in _obj(item)
    )
    assert "target" in _obj(toolbar_properties)


def _editable_table_wire(editor: dict[str, object], **table: object) -> dict[str, object]:
    return {
        "id": "page",
        "blocks": [
            {
                "id": "t",
                "type": "table",
                "columns": [
                    {"id": "c", "label": "C", "field": "c", "editable": True, "editor": editor}
                ],
                "edit": {"mode": "cell", "commit_endpoint": "/commit"},
                **table,
            }
        ],
        "layout": {"root": {"id": "root", "blocks": ["t"]}},
    }


def test_catalog_enums_are_the_values_validation_accepts() -> None:
    """An advertised enum value validates; a value outside the list is rejected by name."""
    enums = _obj(run_catalog()["data"]["enums"])
    option = {"options": [{"value": "a", "label": "A"}]}
    for editor_type in _list(enums["GridViewEditor.type"]):
        for search_mode in _list(enums["GridViewTable.search_mode"]):
            wire = _editable_table_wire({"type": editor_type, **option}, search_mode=search_mode)
            result = run_validate(wire)
            assert result["ok"] is True, (editor_type, search_mode, result["diagnostics"])

    for wire, field in (
        (_editable_table_wire({"type": "textarea"}), "editor.type"),
        (_editable_table_wire({"type": "text"}, search_mode="per_column"), "search_mode"),
    ):
        result = run_validate(wire)
        assert result["ok"] is False
        diagnostic = _obj(result["diagnostics"][0])
        assert diagnostic["code"] == "INVALID_WIRE"
        assert as_str(diagnostic["path"]).endswith(f".{field}")


def test_gridview_schema_loads_package_resource() -> None:
    resource = resources.files("grid_view_spec").joinpath("schema/grid-view-spec.v2.json")
    assert resource.is_file()
    loaded = json.loads(resource.read_text(encoding="utf-8"))
    assert loaded["title"] == "GridViewSpec v2"


@pytest.mark.parametrize("target", sorted(SCHEMA_TARGETS))
def test_gridview_schema_known_targets_resolve(target: str) -> None:
    fragment = get_schema(target)
    assert isinstance(fragment, dict)
    result = run_schema(target=target)
    assert result["ok"] is True
    data = _obj(result["data"])
    assert data["target"] == target
    assert data["schema"] == fragment


def test_gridview_schema_unknown_target_errors() -> None:
    result = run_schema(target="NotARealTarget")
    assert result["ok"] is False
    data = _obj(result["data"])
    assert data["target"] == "NotARealTarget"
    known_targets = _list(data["known_targets"])
    available_targets_data = _list(data["available_targets"])
    assert "GridViewTable" in known_targets
    assert "GridViewTable" in available_targets_data
    assert result["diagnostics"][0]["code"] == "unknown_schema_target"
    assert "available targets" in result["diagnostics"][0]["message"]


@pytest.mark.parametrize("target", ["GridViewArea", "GridViewLayout", "SetFilterModel"])
def test_gridview_schema_resolves_non_featured_defs_targets(target: str) -> None:
    # Any $defs entry resolves, not only the curated SCHEMA_TARGETS.
    assert target not in SCHEMA_TARGETS
    result = run_schema(target=target)
    assert result["ok"] is True
    data = _obj(result["data"])
    assert data["target"] == target
    assert isinstance(data["schema"], dict)


def test_gridview_schema_available_targets_superset_of_featured() -> None:
    from grid_view_spec.mcp.schema import available_targets

    available = set(available_targets())
    assert SCHEMA_TARGETS <= available
    assert len(available) > len(SCHEMA_TARGETS)


def test_gridview_catalog_exposes_discovery_pointers() -> None:
    from grid_view_spec.mcp.schema import available_targets

    data = _obj(run_catalog()["data"])
    schema_targets = _list(data["schema_targets"])
    assert schema_targets == list(available_targets())
    assert "GridViewToolbar" in schema_targets
    assert "GridViewTable" in _list(data["featured_schema_targets"])
    assert list(FIXTURE_CASE_IDS) == data["example_cases"]


def test_gridview_catalog_exposes_host_integration() -> None:
    data = _obj(run_catalog()["data"])
    assert data["host_backends"] == list(HOST_BACKENDS)
    assert data["http_routes"] == HTTP_ROUTES
    protocol = _obj(data["host_protocol"])
    assert protocol["type"] == "GridViewHost"
    methods = _list(protocol["methods"])
    method_names = [_obj(item)["name"] for item in methods]
    assert "get_grid_prefs" in method_names
    assert "save_grid_prefs" in method_names
    assert "hidden_form_fields" in method_names
    http_routes = _obj(data["http_routes"])
    django_defaults = _obj(http_routes["django_defaults"])
    included = _list(django_defaults["included_routes"])
    prefs_route = next(
        _obj(route) for route in included if _obj(route)["name"] == "grid_view_spec:grid_prefs"
    )
    assert prefs_route["auth"] == (
        "guard if set; authenticated subjects persist server-side, "
        "anonymous requests return local_only"
    )
    assert any(_obj(route)["name"] == "grid_view_spec:export_xlsx" for route in included)
    assert any(_obj(route)["name"] == "grid_view_spec:lazy" for route in included)
    backend_ids = [_obj(item)["id"] for item in _list(data["host_backends"])]
    assert backend_ids == ["django", "jinja2", "starlette", "fastapi", "fragment", "wire"]


def test_gridview_catalog_lists_the_routes_of_an_asgi_application() -> None:
    app = Starlette()
    GridView(app, prefix="/ui")
    registered = {
        route.path.rstrip("/") for route in app.routes if isinstance(route, (Mount, Route))
    }
    asgi = _obj(_obj(run_catalog()["data"])["http_routes"])["starlette_fastapi"]
    listed = {str(_obj(route)["path"]) for route in _list(_obj(asgi)["included_routes"])}
    assert {path.replace("<prefix>", "/ui").rstrip("/") for path in listed} == registered


def test_gridview_catalog_exposes_facet_dictionary_route_and_rules() -> None:
    data = _obj(run_catalog()["data"])
    http_routes = _obj(data["http_routes"])
    django_defaults = _obj(http_routes["django_defaults"])
    included = _list(django_defaults["included_routes"])
    dict_route = next(
        _obj(r) for r in included if _obj(r)["name"] == "grid_view_spec:filter_dictionary"
    )
    assert dict_route["view"] == "column_filter_dictionary"
    assert dict_route["path"] == "grid/filter-dictionary/"
    facets = _obj(http_routes["facets"])
    enable = as_str(facets["enable"])
    assert "GridViewFilters(facets=True)" in enable
    assert "compute_queryset_facets" in as_str(facets["orm_adapter"])
    assert "register_facet_source" in as_str(facets["registry"])
    assert all(as_str(_obj(route)["auth"]).startswith("guard") for route in included)
    assert "GRID_VIEW_SPEC_GUARD" in _obj(http_routes["settings"])
    assert any("faceting:" in str(rule) for rule in _list(data["rules"]))


def test_gridview_schema_featured_targets_include_filter_option() -> None:
    from grid_view_spec.mcp.schema import SCHEMA_TARGETS

    assert "GridViewFilterOption" in SCHEMA_TARGETS
    result = run_schema(target="GridViewFilterOption")
    assert result["ok"] is True
    props = _obj(_obj(result["data"]["schema"])["properties"])
    assert "count" in props and "disabled" in props


def test_gridview_schema_filters_def_declares_facets() -> None:
    result = run_schema(target="GridViewFilters")
    assert result["ok"] is True
    # GridViewFilters is an allOf def; properties live under allOf[1].properties
    schema = _obj(result["data"]["schema"])
    all_of = _list(schema["allOf"])
    props = next(_obj(item)["properties"] for item in all_of if "properties" in _obj(item))
    props_obj = _obj(props)
    assert _obj(props_obj["facets"])["type"] == "boolean"
    assert "fragment_endpoint" in props_obj
    assert "navigate_on_change" in props_obj


def test_gridview_validate_minimal_valid_spec() -> None:
    wire = spec_to_wire(minimal_valid_spec())
    result = run_validate(wire)
    assert result["ok"] is True
    assert result["tool"] == "gridview_validate"
    spec_payload = result["data"].get("spec")
    assert isinstance(spec_payload, dict)
    assert spec_payload["id"] == "page_records"
    assert result["diagnostics"] == []


def test_gridview_examples_lists_fixture_cases() -> None:
    assert "minimal_valid_spec" in FIXTURE_CASE_IDS


def test_gridview_examples_minimal_valid_spec() -> None:
    result = run_examples(case="minimal_valid_spec")
    assert result["ok"] is True
    data = _obj(result["data"])
    assert data["case"] == "minimal_valid_spec"
    spec_payload = data.get("spec")
    assert isinstance(spec_payload, dict)
    assert spec_payload["id"] == "page_records"


def test_gridview_examples_column_set_filter() -> None:
    result = run_examples(case="column_set_filter")
    assert result["ok"] is True
    data = _obj(result["data"])
    assert data["case"] == "column_set_filter"
    spec_payload = data.get("spec")
    assert isinstance(spec_payload, dict)
    assert spec_payload["id"] == "column_set_filter"


def test_gridview_examples_unknown_case_lists_known() -> None:
    result = run_examples(case="not_a_case")
    assert result["ok"] is False
    data = _obj(result["data"])
    known_cases = _list(data["known_cases"])
    assert "minimal_valid_spec" in known_cases
    assert "column_set_filter" in known_cases


def test_gridview_a2ui_catalog_payload() -> None:
    result = run_a2ui_catalog()
    assert result["ok"] is True
    assert result["tool"] == "gridview_a2ui_catalog"
    data = _obj(result["data"])
    assert data["catalog"] == "grid-view-spec"
    assert data["source_contract"] == "GridViewSpec"
    components = _list(data.get("components") or [])
    table = next(_obj(item) for item in components if _obj(item).get("name") == "GridViewTable")
    assert table["editable"] is True
    assert table["dynamic_columns"] is True


_NOTE = {"id": "note", "type": "content", "body": "hello"}


@pytest.mark.parametrize(
    ("patch", "root", "side"),
    [
        (
            [
                {"op": "add_block", "block": _NOTE},
                {"op": "place_block", "area_id": "root", "block_id": "note", "after": "t"},
            ],
            ["t", "note", "q", "w"],
            [],
        ),
        ([{"op": "add_block", "block": _NOTE, "area_id": "side"}], ["t", "q", "w"], ["note"]),
        (
            [{"op": "add_block", "block": _NOTE, "area_id": "root", "after": "q"}],
            ["t", "q", "note", "w"],
            [],
        ),
        (
            [{"op": "move_block", "block_id": "t", "area_id": "root", "after": "q"}],
            ["q", "t", "w"],
            [],
        ),
        (
            [{"op": "move_block", "block_id": "w", "area_id": "root", "after": "t"}],
            ["t", "w", "q"],
            [],
        ),
        (
            [{"op": "move_block", "block_id": "q", "area_id": "root", "after": "q"}],
            ["t", "q", "w"],
            [],
        ),
        (
            [{"op": "move_block", "block_id": "t", "area_id": "side"}],
            ["q", "w"],
            ["t"],
        ),
        # ``after`` is read from the spec the earlier op produced.
        (
            [
                {"op": "move_block", "block_id": "w", "area_id": "root", "after": "t"},
                {"op": "move_block", "block_id": "t", "area_id": "root", "after": "w"},
            ],
            ["w", "t", "q"],
            [],
        ),
        (
            [
                {"op": "add_block", "block": _NOTE, "area_id": "side"},
                {"op": "update_block", "block_id": "note", "set": {"body": "changed"}},
            ],
            ["t", "q", "w"],
            ["note"],
        ),
    ],
)
def test_gridview_apply_patch_add_and_place_block(
    patch: list[object], root: list[str], side: list[str]
) -> None:
    spec = GridViewSpec(
        id="page",
        blocks=tuple(GridViewContent(id=block_id) for block_id in ("t", "q", "w")),
        layout=GridViewLayout(
            root=GridViewArea(id="root", blocks=("t", "q", "w"), areas=(GridViewArea(id="side"),))
        ),
    )
    result = run_apply_patch(spec_to_wire(spec), patch)
    assert result["ok"] is True, result["diagnostics"]
    # Whatever the tool accepts, the next call can read.
    assert spec_from_wire(_obj(result["data"])["spec"]).ok
    layout_root = _obj(_obj(_obj(result["data"])["spec"])["layout"])["root"]
    assert list(_list_or_tuple(_obj(layout_root)["blocks"])) == root
    side_area = _obj(_list_or_tuple(_obj(layout_root)["areas"])[0])
    assert list(_list_or_tuple(side_area["blocks"])) == side


def _nested(levels: int) -> dict[str, object]:
    value: dict[str, object] = {}
    for _ in range(levels - 1):
        value = {"n": value}
    return value


@pytest.mark.parametrize(
    ("op", "code", "path"),
    [
        ({"op": "remove_block", "block_id": "missing_block"}, "PATCH_MISSING_BLOCK", "ops[0]"),
        ({"op": _nested(100_000)}, "unknown_patch_op", "ops[0]"),
        (
            {"op": "add_block", "block": {**_NOTE, "extra": _nested(150)}},
            "INVALID_WIRE",
            "ops[0].block",
        ),
        (
            {"op": "add_block", "block": {**_NOTE, "extra": _nested(900)}},
            "INVALID_WIRE",
            "ops[0].block",
        ),
        (
            {"op": "update_block", "block_id": "page_header", "set": {"extra": _nested(900)}},
            "INVALID_WIRE",
            "ops[0].set",
        ),
        # The block is within the limit on its own; inside the spec it is not.
        ({"op": "add_block", "block": {**_NOTE, "extra": _nested(126)}}, "INVALID_WIRE", "ops[0]"),
        ("add", "PATCH_INVALID_OP", "ops[0]"),
        ({"op": "add_block"}, "PATCH_INVALID_OP", "ops[0]"),
        ({"op": "add_block", "block": _NOTE, "area_id": 1}, "PATCH_INVALID_OP", "ops[0]"),
        ({"op": "remove_block"}, "PATCH_INVALID_OP", "ops[0]"),
        ({"op": "update_block", "block_id": "page_header"}, "PATCH_INVALID_OP", "ops[0]"),
        ({"op": "place_block", "block_id": "page_header"}, "PATCH_INVALID_OP", "ops[0]"),
    ],
    ids=[
        "missing-block",
        "nested-op-name",
        "add-deep",
        "add-very-deep",
        "update-deep",
        "near-limit-result",
        "not-an-object",
        "no-block",
        "wrong-area",
        "no-block-id",
        "no-set",
        "no-area",
    ],
)
def test_gridview_apply_patch_atomic_abort_returns_input_spec(
    op: object, code: str, path: str
) -> None:
    wire = spec_to_wire(minimal_valid_spec())
    result = run_apply_patch(wire, [op])
    assert result["ok"] is False
    data = _obj(result["data"])
    assert data["spec"] == wire
    assert result["diagnostics"][0]["code"] == code
    assert result["diagnostics"][0]["path"] == path


_DEEP_WIRE = """{
  "id": "page",
  "blocks": [
    {"type": "actions", "id": "a", "items": [
      {"type": "menu", "id": "m", "items": [{"type": "button"}, {"type": "button"}]}
    ]},
    {"type": "table", "id": "t", "columns": [
      {"id": "a"},
      {"id": "b", "filter": {}, "editor": {"validators": [{}]}, "date_time_formatter": {}}
    ]},
    {"type": "form", "id": "f", "fields": [{"name": "x", "validators": [{}]}]},
    {"type": "overlay", "id": "o", "spec": {"id": "nested", "blocks": [
      {"type": "actions", "id": "x", "items": [{"type": "button", "confirm": {}}]}
    ]}},
    {"type": "filters", "id": "s", "schema": [{"id": "x"}]}
  ],
  "layout": {"root": {"areas": [{"id": "side", "areas": [{"id": "deep", "style": {}}]}]}}
}"""


@pytest.mark.parametrize(
    ("path", "value"),
    [
        ("id", ""),
        ("blocks", {}),
        ("blocks.0.items.0.items.1.type", "zzz"),
        ("blocks.1.columns", {}),
        ("blocks.1.columns.1", "name"),
        ("blocks.1.columns.1.type", "zzz"),
        ("blocks.1.columns.1.filter.options", 5),
        ("blocks.1.columns.1.editor.validators.0.kind", "zzz"),
        ("blocks.1.columns.1.date_time_formatter.strict", "yes"),
        ("blocks.2.fields.0.validators.0.kind", "zzz"),
        ("blocks.3.spec.id", 5),
        ("blocks.3.spec.blocks.0.items.0.confirm.tone", "zzz"),
        ("blocks.4.schema.0.type", "zzz"),
        ("blocks.4.facet_params", ["a"]),
        ("layout.root.areas.0.areas.0.style.gap", "zzz"),
    ],
)
def test_every_entry_names_the_exact_place_of_a_wire_error(path: str, value: object) -> None:
    good = json.loads(_DEEP_WIRE)
    steps = [int(step) if step.isdigit() else step for step in path.split(".")]
    wire = _obj(put(good, tuple(steps), value))

    # A dataclass that refuses its fields is named as a whole.
    place = path.removesuffix(".facet_params")
    found = [spec_from_wire(wire).diagnostics[0]]
    assert [(item.code, item.path) for item in found] == [("INVALID_WIRE", place)]
    calls = [(run_validate(wire), place), (run_normalize(wire), place)]
    calls.append((run_apply_patch(wire, []), place))
    if path.startswith("blocks."):
        _, index, *rest = place.split(".")
        block = _obj(_list(wire["blocks"])[int(index)])
        add = {"op": "add_block", "block": block}
        update = {"op": "update_block", "block_id": block["id"], "set": block}
        calls.append((run_apply_patch({"id": "e"}, [add]), ".".join(["ops[0].block", *rest])))
        calls.append((run_apply_patch(good, [update]), ".".join(["ops[0].set", *rest])))
    for answer, expected in calls:
        assert [(item["code"], item["path"]) for item in answer["diagnostics"]] == [
            ("INVALID_WIRE", expected)
        ]


# Past 251 levels this client cannot write the request; the raw table below goes deeper.
@pytest.mark.parametrize("levels", [150, 251])
def test_mcp_client_gets_a_diagnostic_for_a_spec_nested_too_deeply(levels: int) -> None:
    spec: dict[str, object] = {"id": "deep", "blocks": [{**_NOTE, "extra": _nested(levels)}]}
    calls: list[tuple[str, dict[str, object]]] = [
        ("gridview_validate", {"spec": spec}),
        ("gridview_normalize", {"spec": spec}),
        ("gridview_apply_patch", {"spec": spec, "patch": []}),
    ]

    async def talk() -> list[object]:
        async with _client() as client:
            return [(await client.call_tool(*call)).structured_content for call in calls]

    for answer in asyncio.run(talk()):
        envelope = _obj(answer)
        assert envelope["ok"] is False
        assert envelope["data"] == {}
        assert _obj(_list_or_tuple(envelope["diagnostics"])[0])["code"] == "INVALID_WIRE"


_OBJECT_SCHEMA = {"type": "object", "additionalProperties": True}
# The arguments of every tool: their JSON Schema and which of them are required.
_ARGUMENTS: dict[str, tuple[dict[str, object], list[str]]] = {
    "gridview_catalog": ({}, []),
    "gridview_schema": ({"target": {"type": "string", "default": "GridViewSpec"}}, []),
    "gridview_validate": ({"spec": _OBJECT_SCHEMA}, ["spec"]),
    "gridview_normalize": (
        {
            "spec": _OBJECT_SCHEMA,
            "policy": {"anyOf": [_OBJECT_SCHEMA, {"type": "null"}], "default": None},
        },
        ["spec"],
    ),
    "gridview_examples": ({"case": {"type": "string"}}, ["case"]),
    "gridview_a2ui_catalog": ({}, []),
    "gridview_apply_patch": (
        {"spec": _OBJECT_SCHEMA, "patch": {"type": "array", "items": {}}},
        ["spec", "patch"],
    ),
}


@pytest.mark.parametrize(("mode", "version"), [("legacy", "2025-11-25"), ("auto", "2026-07-28")])
def test_independent_client_lists_and_calls_every_tool(mode: str, version: str) -> None:
    spec: dict[str, object] = {
        **spec_to_wire(minimal_valid_spec()),
        "title": "\u041f\u0440\u0438\u0432\u0456\u0442 \u2028 \U0001f600",
    }
    policy: dict[str, object] = {"allow_raw_html": True}
    calls: list[tuple[str, dict[str, object], object]] = [
        ("gridview_catalog", {}, run_catalog()),
        ("gridview_schema", {}, run_schema(target="GridViewSpec")),
        ("gridview_schema", {"target": "Nope"}, run_schema(target="Nope")),
        ("gridview_validate", {"spec": spec}, run_validate(spec)),
        ("gridview_normalize", {"spec": spec}, run_normalize(spec)),
        ("gridview_normalize", {"spec": spec, "policy": None}, run_normalize(spec)),
        ("gridview_normalize", {"spec": spec, "policy": policy}, run_normalize(spec)),
        ("gridview_examples", {"case": "rich_spec"}, run_examples(case="rich_spec")),
        ("gridview_a2ui_catalog", {}, run_a2ui_catalog()),
        ("gridview_apply_patch", {"spec": spec, "patch": [1]}, run_apply_patch(spec, [1])),
    ]
    refused: list[tuple[str, dict[str, object], str]] = [
        ("gridview_validate", {}, "spec: missing required argument"),
        ("gridview_validate", {"spec": "x"}, "spec: must be an object, not str"),
        ("gridview_normalize", {"spec": spec, "policy": 3}, "policy: must be an object or null"),
        ("gridview_schema", {"target": None}, "target: must be text"),
        ("gridview_apply_patch", {"spec": spec, "patch": {}}, "patch: must be an array"),
        ("gridview_catalog", {"x": 1}, "x: unexpected argument"),
        ("nope", {}, "Unknown tool: 'nope'"),
    ]

    async def talk() -> None:
        async with _client(mode) as client:
            assert client.protocol_version == version
            info = client.server_info
            assert info is not None
            assert (info.name, info.version) == ("gridviewspec-mcp", __version__)
            tools = await client.list_tools()
            assert {
                tool.name: (tool.input_schema["properties"], tool.input_schema.get("required", []))
                for tool in tools
            } == _ARGUMENTS
            assert all(tool.description for tool in tools)
            for name, arguments, expected in calls:
                answer = await client.call_tool(name, arguments)
                wire: object = json.loads(json.dumps(expected))
                assert answer.structured_content == wire
                (item,) = answer.content
                assert isinstance(item, TextContent)
                assert json.loads(item.text) == wire
            for name, arguments, message in refused:
                with pytest.raises(ToolError, match=message):
                    await client.call_tool(name, arguments)

    asyncio.run(talk())


def _exchange(
    lines: list[bytes], *flags: str, command: tuple[str, ...] = (_COMMAND,)
) -> list[dict[str, object]]:
    """Send the lines, close the input, and return the answers of the finished server."""
    done = subprocess.run(
        [*command, *flags],
        input=b"\n".join(lines),
        capture_output=True,
        env={**os.environ, "LC_ALL": "C", "PYTHONUTF8": "0", "PYTHONIOENCODING": "ascii"},
        timeout=60,
    )
    assert done.returncode == 0, done.stderr
    return [_obj(json.loads(line)) for line in done.stdout.split(b"\n") if line]


def _request(method: str, params: object = None, **fields: object) -> bytes:
    message: dict[str, object] = {"jsonrpc": "2.0", "id": 1, "method": method, **fields}
    if params is not None:
        message["params"] = params
    return json.dumps(message, ensure_ascii=False).encode()


def _meta(version: object) -> dict[str, object]:
    prefix = "io.modelcontextprotocol/"
    return {"_meta": {f"{prefix}protocolVersion": version, f"{prefix}clientCapabilities": {}}}


def test_server_answers_every_malformed_line_and_stops_when_the_input_closes() -> None:
    deep = b'{"n":' * 100_000 + b"{}" + b"}" * 100_000
    no_capabilities = {"_meta": {"io.modelcontextprotocol/protocolVersion": "2026-07-28"}}
    nested = {"spec": _nested(900)}
    # The id and the error code of each answer; None for a line without an answer.
    table: list[tuple[bytes, tuple[object, object] | None]] = [
        (b"hello", (None, -32700)),
        (b"\xff\xfe\xfd", (None, -32700)),
        (b'{"jsonrpc":"2.0","id":1,"method":"ping","params":' + deep + b"}", (None, -32700)),
        (b"", None),
        (b"[]", (None, -32600)),
        (b"5", (None, -32600)),
        (_request("ping", jsonrpc="1.0"), (1, -32600)),
        (_request("ping", id=None), (None, -32600)),
        (_request("ping", id=True), (None, -32600)),
        (b'{"jsonrpc":"2.0","id":4}', (4, -32600)),
        (_request("ping", []), (1, -32602)),
        (_request("foo/bar", id="a"), ("a", -32601)),
        (_request("server/discover"), (1, -32601)),
        (_request("ping", _meta("2026-07-28")), (1, -32601)),
        (_request("tools/list", _meta("1900-01-01"), id="old"), ("old", -32022)),
        (_request("tools/list", _meta(5)), (1, -32602)),
        (_request("tools/list", no_capabilities), (1, -32602)),
        (_request("tools/call"), (1, -32602)),
        (_request("tools/call", {"name": 5}), (1, -32602)),
        (_request("tools/call", {"name": "gridview_catalog", "arguments": []}), (1, -32602)),
        (_request("tools/call", {"name": "gridview_validate", "arguments": nested}), (1, None)),
        (b'{"jsonrpc":"2.0","method":"notifications/initialized"}', None),
        (b'{"jsonrpc":"2.0","method":"notifications/unknown"}', None),
        (_request("ping", id="last"), ("last", None)),
    ]
    answers = _exchange([line for line, _ in table])
    found = [(item.get("id"), _obj(item.get("error", {})).get("code")) for item in answers]
    assert found == [expected for _, expected in table if expected is not None]
    (old,) = (item for item in answers if item.get("id") == "old")
    assert _obj(old["error"])["data"] == {"supported": ["2026-07-28"], "requested": "1900-01-01"}


def test_a_batch_gets_one_array_with_the_answers_of_its_requests() -> None:
    notification = b'{"jsonrpc":"2.0","method":"notifications/initialized"}'
    items = [_request("ping", id=11), notification, b"5", b"[]", _request("nope", id="b")]
    done = subprocess.run(
        [_COMMAND],
        input=b"[%s]\n[%s]\n%s" % (b",".join(items), notification, _request("ping", id="last")),
        capture_output=True,
        timeout=60,
    )
    batch, last = (json.loads(line) for line in done.stdout.splitlines())
    found = [(item.get("id"), _obj(item.get("error", {})).get("code")) for item in map(_obj, batch)]
    assert found == [(11, None), (None, -32600), (None, -32600), ("b", -32601)]
    assert last == {"jsonrpc": "2.0", "id": "last", "result": {}}


def test_initialize_answers_the_requested_version_or_the_newest() -> None:
    versions = {
        "2024-11-05": "2024-11-05",
        "2025-03-26": "2025-03-26",
        "2025-06-18": "2025-06-18",
        "2025-11-25": "2025-11-25",
        "2099-01-01": "2025-11-25",
    }
    answers = _exchange([_request("initialize", {"protocolVersion": item}) for item in versions])
    assert [_obj(item["result"])["protocolVersion"] for item in answers] == [*versions.values()]


def _validate(**fields: object) -> bytes:
    spec = {"id": "p", "layout": {"root": {"id": "root", "blocks": ["b"]}}, **fields}
    return _request("tools/call", {"name": "gridview_validate", "arguments": {"spec": spec}})


def test_each_policy_option_changes_its_own_check_and_no_other() -> None:
    raw = {"id": "b", "type": "template", "mode": "raw", "html": "<b>x</b>"}
    file = {"id": "f", "type": "template", "mode": "file", "template_name": "x.html"}
    form = {"id": "b", "type": "form", "endpoint": "https://other.example/save"}
    chart = {"id": "c", "type": "bar", "options": {"no_such_option": 1}}
    patch = {
        "spec": {"id": "p", "blocks": [_NOTE], "layout": {"root": {"id": "root"}}},
        "patch": [{"op": "add_block", "block": file, "area_id": "root"}],
    }
    # A request, its answer without options, and the option that reverses the answer.
    table: list[tuple[bytes, bool, str]] = [
        (_validate(blocks=[raw]), False, "--policy-allow-raw-html"),
        (
            _validate(blocks=[{**_NOTE, "id": "b", "trusted_style": {"css_vars": {"--x": "1"}}}]),
            False,
            "--policy-allow-trusted-css-vars",
        ),
        (
            _validate(
                blocks=[{**_NOTE, "id": "b"}],
                config={"assets": [{"id": "a", "kind": "script", "src": "/x.js"}]},
            ),
            False,
            "--policy-allow-template-assets",
        ),
        (_validate(blocks=[form]), False, "--policy-allow-external-endpoints"),
        (
            _validate(blocks=[{"id": "b", "type": "charts", "charts": [chart]}]),
            True,
            "--policy-strict-unknown-config",
        ),
        (
            _request("tools/call", {"name": "gridview_apply_patch", "arguments": patch}),
            True,
            "--policy-disallow-template-file",
        ),
    ]
    normalize = {"spec": {"id": "p", "blocks": [raw]}, "policy": {"allow_raw_html": True}}
    # A client cannot allow what the server refuses.
    for arguments in (normalize, {"spec": normalize["spec"]}):
        call = _request("tools/call", {"name": "gridview_normalize", "arguments": arguments})
        table.append((call, False, "--policy-allow-raw-html"))
    lines = [line for line, _, _ in table]
    module = (sys.executable, "-m", "grid_view_spec.mcp")
    for flags in ([], *([flag] for flag in dict.fromkeys(flag for _, _, flag in table))):
        answers = [
            _obj(_obj(answer["result"])["structuredContent"])
            for answer in _exchange(lines, *flags, command=module)
        ]
        expected = [ok is not (flag in flags) for _, ok, flag in table]
        assert [item["ok"] for item in answers] == expected, (flags, answers)


def test_text_ignores_the_locale() -> None:
    case = "\u043d\u0456"
    (answer,) = _exchange(
        [_request("tools/call", {"name": "gridview_examples", "arguments": {"case": case}})]
    )
    example = _obj(_obj(answer["result"])["structuredContent"])
    assert _obj(example["data"])["case"] == case


# The callables that take the code of a diagnostic, with its position among the arguments.
_TAKES_CODE = {
    "GridViewDiagnostic": 1,
    "McpDiagnostic": None,
    "error": 0,
    "_patch_error": 0,
    "_patch_diagnostic": None,
    "replace": None,
}


def _passed_code(node: ast.AST) -> ast.expr | None:
    """The code expression of a node that builds a diagnostic, or None for any other node."""
    if isinstance(node, ast.Dict):
        keys = [key.value if isinstance(key, ast.Constant) else None for key in node.keys]
        return node.values[keys.index("code")] if {"severity", "code"} <= set(keys) else None
    if not isinstance(node, ast.Call):
        return None
    name = ast.unparse(node.func).rpartition(".")[2]
    keywords = {item.arg: item.value for item in node.keywords}
    if name not in _TAKES_CODE and not {"severity", "code"} <= keywords.keys():
        return None
    position = _TAKES_CODE.get(name)
    if "code" in keywords:
        return keywords["code"]
    if position is not None and len(node.args) > position:
        return node.args[position]
    assert name == "replace", f"no readable code: {ast.unparse(node)}"
    return None


def _codes_raised_in_python() -> set[str]:
    """The codes at every place that builds a diagnostic; fails on a form that it cannot read."""
    package = Path(grid_view_spec.__file__).parent
    found: set[str] = set()
    for path in package.rglob("*.py"):
        module = ".".join(path.relative_to(package.parent).with_suffix("").parts)
        tree = ast.parse(path.read_text(encoding="utf-8"))
        # The innermost function around each node.
        owner: dict[ast.AST, str] = {}
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                owner.update(dict.fromkeys(ast.walk(node), node.name))
            if isinstance(node, ast.alias):
                assert node.asname is None or node.name not in _TAKES_CODE, f"{module}: alias"
        for node in ast.walk(tree):
            value = _passed_code(node)
            if value is None or isinstance(value, ast.Dict):  # A dict is a JSON Schema.
                continue
            text, place = ast.unparse(value), f"{module}:{value.lineno}"
            if text == "code":
                # The callers are read instead; the rule engine takes its codes from the rules.
                in_rules = module == "grid_view_spec.validate.rules"
                assert in_rules or owner.get(node) in _TAKES_CODE, f"{place}: unknown helper"
            elif not text.endswith((".code", "['code']")):  # Else another diagnostic's code.
                assert isinstance(value, (ast.Name, ast.Attribute)), f"{place}: name the code"
                found.add(as_str(attrgetter(text)(importlib.import_module(module))))
    return found


def test_catalog_lists_every_code_that_the_package_can_raise_and_no_other() -> None:
    codes = _obj(_obj(run_catalog()["data"])["diagnostic_codes"])
    listed = [*_list(codes["validate"]), *_obj(codes["tool"])]
    in_rules = set(re.findall(r'"code": "(\w+)"', json.dumps(read_rule_document())))
    assert sorted(map(as_str, listed)) == sorted(in_rules | _codes_raised_in_python())


def test_a_tool_that_raises_or_prints_leaves_the_protocol_intact(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def broken(_: object) -> McpEnvelope:
        print("stray output")
        raise RuntimeError("boom")

    def not_json(_: object) -> McpEnvelope:
        return envelope("not_json", {"value": float("nan")}, [])

    tools = (McpTool("broken", "", {}, broken), McpTool("not_json", "", {}, not_json))
    lines = [_request("tools/call", {"name": tool.name}) for tool in tools]
    wire = io.BytesIO()
    monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(b"\n".join(lines))))
    monkeypatch.setattr(sys, "stdout", io.TextIOWrapper(wire))
    McpServer("t", "", tools).run()
    results = [_obj(_obj(json.loads(line))["result"]) for line in wire.getvalue().splitlines()]
    assert [result["isError"] for result in results] == [True, True]
    texts = [as_str(_obj(_list(result["content"])[0])["text"]) for result in results]
    assert texts[0] == "Error calling tool 'broken': boom"
    assert texts[1].startswith("Error calling tool 'not_json': ")
    assert "stray output" in capsys.readouterr().err


def test_gridview_apply_patch_unknown_op() -> None:
    wire = spec_to_wire(minimal_valid_spec())
    result = run_apply_patch(wire, [{"op": "teleport_block", "block_id": "x"}])
    assert result["ok"] is False
    assert result["diagnostics"][0]["code"] == "unknown_patch_op"
    assert result["data"]["spec"] == wire


def test_mcp_modules_have_no_django_imports() -> None:
    import grid_view_spec.mcp.a2ui as mcp_a2ui
    import grid_view_spec.mcp.server as mcp_server
    import grid_view_spec.mcp.stdio as mcp_stdio

    for module in (mcp_a2ui, mcp_server, mcp_stdio):
        source = module.__file__
        assert source is not None
        tree = ast.parse(open(source, encoding="utf-8").read())
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert not alias.name.startswith("django")
            elif isinstance(node, ast.ImportFrom) and node.module is not None:
                assert not node.module.startswith("django")
