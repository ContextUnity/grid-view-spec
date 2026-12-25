"""A2UI projection and JSON backend tests."""

from __future__ import annotations

from dataclasses import replace
from typing import TypeGuard

import pytest

from grid_view_spec.backends.json import render_context_to_wire
from grid_view_spec.hosts.memory import InMemoryHost
from grid_view_spec.mcp.a2ui import run_apply_patch
from grid_view_spec.mcp.envelope import GridViewMcpPolicy
from grid_view_spec.mcp.normalize import run_normalize
from grid_view_spec.mcp.validate import run_validate
from grid_view_spec.render.a2ui import (
    apply_a2ui_patch,
    from_a2ui_intent,
    to_a2ui_catalog,
    to_a2ui_surface,
)
from grid_view_spec.render.spec_renderer import build_render_context, render_grid_view_spec
from grid_view_spec.types.a2ui import A2UIIntent, A2UIPatch, A2UIPatchOp, A2UIPatchOpKind
from grid_view_spec.types.assets import GridViewTemplateAsset
from grid_view_spec.types.blocks import GridViewBlock
from grid_view_spec.types.content import GridViewContent, GridViewTemplate
from grid_view_spec.types.form import GridViewForm
from grid_view_spec.types.json import JsonValue
from grid_view_spec.types.layout import GridViewArea, GridViewLayout
from grid_view_spec.types.overlay import GridViewOverlay
from grid_view_spec.types.result import GridViewPolicy
from grid_view_spec.types.spec import GridViewSpec
from grid_view_spec.types.spec_meta import GridViewConfig
from grid_view_spec.types.table_v2 import (
    GridViewColumn,
    GridViewEditor,
    GridViewTable,
    GridViewTableEdit,
)
from grid_view_spec.types.wire import WireValue
from grid_view_spec.validate import spec_from_wire, spec_to_wire, validate_spec
from tests.gridviewspec_fixtures import minimal_valid_spec


def _is_wire_dict(value: object) -> TypeGuard[dict[str, WireValue]]:
    return isinstance(value, dict)


def _is_wire_list(value: object) -> TypeGuard[list[WireValue]]:
    return isinstance(value, list)


def _wire_dict(value: object) -> dict[str, WireValue]:
    assert _is_wire_dict(value), f"expected wire dict, got {type(value)!r}"
    return value


def _wire_list(value: object) -> list[WireValue]:
    assert _is_wire_list(value), f"expected wire list, got {type(value)!r}"
    return value


def test_to_a2ui_catalog_uses_block_registry() -> None:
    catalog = to_a2ui_catalog()
    assert catalog.version == "2"
    assert "table" in catalog.block_types
    assert "toolbar" in catalog.block_types


def test_to_a2ui_surface_projects_layout() -> None:
    spec = minimal_valid_spec()
    surface = to_a2ui_surface(spec)
    assert surface.spec_id == spec.id
    assert "page_header" in surface.blocks
    assert isinstance(surface.layout, dict)


def test_apply_a2ui_patch_add_block_atomic() -> None:
    spec = minimal_valid_spec()
    content = GridViewContent(id="note", body="hello")
    patch = A2UIPatch(
        ops=(
            A2UIPatchOp(op="add_block", block_id="note", block=content),
            A2UIPatchOp(op="place_block", block_id="note", area_id="root"),
        )
    )
    result = apply_a2ui_patch(spec, patch)
    assert result.ok
    assert result.spec is not None
    assert any(block.id == "note" for block in result.spec.blocks)


def test_apply_a2ui_patch_aborts_on_missing_block() -> None:
    spec = minimal_valid_spec()
    patch = A2UIPatch(ops=(A2UIPatchOp(op="remove_block", block_id="missing"),))
    result = apply_a2ui_patch(spec, patch)
    assert not result.ok
    assert result.diagnostics[0].code == "PATCH_MISSING_BLOCK"


def test_from_a2ui_intent_allows_content_body() -> None:
    intent = A2UIIntent(
        description="content_page",
        blocks=(GridViewContent(id="note", body="<b>x</b>"),),
        layout={"root": {"id": "root", "type": "stack", "blocks": ["note"]}},
    )
    result = from_a2ui_intent(intent, policy=GridViewPolicy())
    assert result.ok


def _nested_extra(levels: int) -> GridViewContent:
    value: dict[str, JsonValue] = {}
    for _ in range(levels - 1):
        value = {"n": value}
    return GridViewContent(id="deep", extra=value)


@pytest.mark.parametrize("entry", ["patch-spec", "patch-block", "intent-blocks", "intent-layout"])
def test_a2ui_refuses_input_nested_too_deeply(entry: str) -> None:
    deep = _nested_extra(900)
    area: dict[str, JsonValue] = {"id": "a"}
    for index in range(900):
        area = {"id": str(index), "areas": [area]}
    empty = GridViewSpec(id="page")
    add = A2UIPatch(ops=(A2UIPatchOp(op="add_block", block_id="deep", block=deep),))
    if entry == "patch-spec":
        result = apply_a2ui_patch(replace(empty, blocks=(deep,)), A2UIPatch(ops=()))
    elif entry == "patch-block":
        result = apply_a2ui_patch(empty, add)
    else:
        intent = (
            A2UIIntent(blocks=(deep,))
            if entry == "intent-blocks"
            else A2UIIntent(layout={"root": area})
        )
        result = from_a2ui_intent(intent, policy=GridViewPolicy())
    assert [item.code for item in result.diagnostics] == ["INVALID_WIRE"]


_RAW = GridViewTemplate(id="raw", mode="raw", html="<script>alert(1)</script>")


def _overlay(nested: GridViewSpec) -> GridViewOverlay:
    return GridViewOverlay(id="ov", spec=nested)


def _nested_page(*blocks: GridViewBlock, config: GridViewConfig | None = None) -> GridViewSpec:
    return GridViewSpec(
        id="nested",
        config=config or GridViewConfig(),
        blocks=blocks,
        layout=GridViewLayout(root=GridViewArea(id="root", blocks=tuple(b.id for b in blocks))),
    )


_ASSET = GridViewTemplateAsset(id="x", kind="script", src="https://evil.example/x.js")
_COLUMNS = (
    GridViewColumn(
        id="name", label="Name", field="name", editor=GridViewEditor("text"), editable=True
    ),
)


def _editable(commit_endpoint: str) -> GridViewTable:
    return GridViewTable(
        id="edit",
        columns=_COLUMNS,
        edit=GridViewTableEdit(mode="row", commit_endpoint=commit_endpoint),
    )


@pytest.mark.parametrize(
    ("block", "permission", "marker"),
    [
        (_RAW, "allow_raw_html", _RAW.html),
        (_overlay(_nested_page(_RAW)), "allow_raw_html", _RAW.html),
        (
            GridViewTemplate(id="tpl", template="grid_view/spec/content.html", assets=(_ASSET,)),
            "allow_template_assets",
            "cm-template-file",  # the renderer prints table and config assets only
        ),
        (
            GridViewTable(id="tbl", columns=(GridViewColumn(id="n", label="N"),), assets=(_ASSET,)),
            "allow_template_assets",
            _ASSET.src,
        ),
        (
            _overlay(_nested_page(config=GridViewConfig(assets=(_ASSET,)))),
            "allow_template_assets",
            _ASSET.src,
        ),
        (
            GridViewForm(id="form", endpoint="https://evil.example/login"),
            "allow_external_endpoints",
            "https://evil.example/login",
        ),
        (
            _overlay(_nested_page(GridViewForm(id="form", endpoint="/\\evil.example/login"))),
            "allow_external_endpoints",
            "evil.example/login",
        ),
        (_editable("//evil.example/{id}"), "allow_external_endpoints", "//evil.example/"),
        # A row without an id fills "", so these leave the site at save time.
        (_editable("/{id}/evil.example/steal"), "allow_external_endpoints", "/evil.example/"),
        (_editable("{id}//evil.example/steal"), "allow_external_endpoints", "//evil.example/"),
    ],
    ids=[
        "raw",
        "nested-raw",
        "template-assets",
        "table-assets",
        "nested-config-assets",
        "form-endpoint",
        "nested-form-endpoint",
        "commit-endpoint",
        "commit-endpoint-empty-id-slash",
        "commit-endpoint-empty-id-prefix",
    ],
)
def test_from_a2ui_intent_policy_denies_raw_html(
    block: GridViewBlock, permission: str, marker: str
) -> None:
    """Every path that reads an untrusted spec denies host-only content unless allowed."""
    grant = {permission: True}
    permitted = replace(GridViewPolicy(), **grant)
    intent = A2UIIntent(
        description="raw_page",
        blocks=(block,),
        layout={"root": {"id": "root", "type": "stack", "blocks": [block.id]}},
    )
    result = from_a2ui_intent(intent, policy=GridViewPolicy())
    assert not result.ok
    assert any(item.code == "POLICY_DENIED" for item in result.diagnostics)

    spec = GridViewSpec(
        id="raw_page",
        blocks=(block,),
        layout=GridViewLayout(root=GridViewArea(id="root", blocks=(block.id,))),
    )
    wire = spec_to_wire(spec)
    decoded = spec_from_wire(wire)
    assert not decoded.ok
    assert decoded.spec is None
    assert [item.code for item in decoded.diagnostics] == ["POLICY_DENIED"]
    assert spec_from_wire(wire, policy=permitted).ok

    patch: list[object] = [{"op": "add_block", "block": {"id": "note", "type": "content"}}]
    for envelope in (run_validate(wire), run_normalize(wire), run_apply_patch(wire, patch)):
        assert not envelope["ok"]
        assert any(item["code"] == "POLICY_DENIED" for item in envelope["diagnostics"])
    allowed = replace(GridViewMcpPolicy(), **grant)
    assert run_validate(wire, policy=allowed)["ok"]
    assert run_normalize(wire, policy=grant)["ok"]
    assert run_apply_patch(wire, patch, policy=allowed)["ok"]

    # Patch ops may not bring it in, whether they add a block or replace one.
    host_page = minimal_valid_spec()
    target = GridViewContent(id=block.id)
    bases: tuple[tuple[A2UIPatchOpKind, GridViewSpec], ...] = (
        ("add_block", host_page),
        ("update_block", replace(host_page, blocks=host_page.blocks + (target,))),
    )
    for op, base in bases:
        change = A2UIPatch(ops=(A2UIPatchOp(op=op, block_id=block.id, block=block),))
        refused = apply_a2ui_patch(base, change, policy=GridViewPolicy())
        assert not refused.ok, op
        assert refused.spec is None
        assert [item.code for item in refused.diagnostics] == ["POLICY_DENIED"]
        assert apply_a2ui_patch(base, change, policy=permitted).ok

    # What the host already built does not block a patch of other blocks.
    note = A2UIPatch(
        ops=(A2UIPatchOp(op="add_block", block_id="n2", block=GridViewContent(id="n2")),)
    )
    assert apply_a2ui_patch(spec, note, policy=GridViewPolicy()).ok

    # A spec built in Python is host code: it validates and renders as written.
    assert validate_spec(spec).ok
    assert marker in render_grid_view_spec(spec, (), host=InMemoryHost(), backend="html")


def test_render_grid_view_spec_json_backend() -> None:
    spec = minimal_valid_spec()
    host = InMemoryHost()
    payload = render_grid_view_spec(spec, (), host=host, backend="json")
    assert isinstance(payload, dict)
    spec_wire = payload["spec"]
    assert isinstance(spec_wire, dict)
    assert spec_wire["id"] == spec.id


def test_json_wire_rows_match_single_render_context_pass() -> None:
    spec = minimal_valid_spec()
    host = InMemoryHost()
    rows = ({"name": "Alpha"}, {"name": "Beta"})
    ctx = build_render_context(spec, rows, host=host)
    wire = render_context_to_wire(ctx)
    json_ctx = render_grid_view_spec(spec, rows, host=host, backend="context")
    assert isinstance(json_ctx, type(ctx))
    assert wire["spec"] == spec_to_wire(spec)
    resolved = ctx.blocks["records_table"]
    wire_rows = _wire_list(_wire_dict(_wire_dict(wire["blocks"])["records_table"])["rows"])
    assert wire_rows == [{"name": "Alpha"}, {"name": "Beta"}]
    assert tuple(dict(row) for row in resolved.rows) == rows
    assert json_ctx.blocks["records_table"].rows == resolved.rows
    assert _wire_list(_wire_dict(_wire_dict(wire["blocks"])["records_table"])["rows"]) == [
        dict(row) for row in json_ctx.blocks["records_table"].rows
    ]
