"""gridview_a2ui_catalog and gridview_apply_patch — wire adapters over render.a2ui."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from grid_view_spec.mcp.envelope import (
    GridViewMcpPolicy,
    McpDiagnostic,
    McpEnvelope,
    diagnostic_to_mcp,
    envelope,
    invalid_wire_envelope,
)
from grid_view_spec.render.a2ui import apply_a2ui_patch, to_a2ui_catalog
from grid_view_spec.types.a2ui import A2UIPatch, A2UIPatchOp, A2UIPatchOpKind
from grid_view_spec.types.result import GridViewDiagnostic
from grid_view_spec.types.spec import GridViewSpec
from grid_view_spec.types.wire import is_wire_mapping
from grid_view_spec.validate import spec_to_wire
from grid_view_spec.validate.validate import wire_policy_diagnostics
from grid_view_spec.wire_decode import decode_block, decode_spec

TOOL_CATALOG = "gridview_a2ui_catalog"
TOOL_PATCH = "gridview_apply_patch"

_PATCH_OPS: frozenset[A2UIPatchOpKind] = frozenset(
    (
        "add_block",
        "update_block",
        "remove_block",
        "place_block",
        "unplace_block",
        "move_block",
    )
)

_COMPONENT_METADATA: dict[str, dict[str, object]] = {
    "table": {
        "name": "GridViewTable",
        "type": "table",
        "editable": True,
        "dynamic_columns": True,
    },
    "form": {
        "name": "GridViewForm",
        "type": "form",
        "declarative_validators": True,
    },
    "gallery": {
        "name": "GridViewGallery",
        "type": "gallery",
        "lazy": True,
        "lightbox": True,
    },
    "image": {"name": "GridViewImage", "type": "image"},
    "overlay": {"name": "GridViewOverlay", "type": "overlay"},
    "template": {
        "name": "GridViewTemplate",
        "type": "template",
        "modes": ["file", "raw"],
        "trusted_host_content": True,
    },
}

_BLOCK_TYPE_NAMES: dict[str, str] = {
    "header": "GridViewHeader",
    "toolbar": "GridViewToolbar",
    "filters": "GridViewFilters",
    "actions": "GridViewActions",
    "table": "GridViewTable",
    "charts": "GridViewCharts",
    "kpi": "GridViewKpi",
    "cards": "GridViewCards",
    "card_groups": "GridViewCardGroups",
    "gallery": "GridViewGallery",
    "image": "GridViewImage",
    "tabs": "GridViewTabs",
    "nav": "GridViewNav",
    "content": "GridViewContent",
    "form": "GridViewForm",
    "overlay": "GridViewOverlay",
    "template": "GridViewTemplate",
}


def _components_from_catalog(block_types: tuple[str, ...]) -> list[dict[str, object]]:
    components: list[dict[str, object]] = []
    for block_type in block_types:
        if block_type in _COMPONENT_METADATA:
            components.append(dict(_COMPONENT_METADATA[block_type]))
            continue
        name = _BLOCK_TYPE_NAMES.get(block_type, f"GridView{block_type.title()}")
        components.append({"name": name, "type": block_type})
    return components


def run_a2ui_catalog() -> McpEnvelope:
    catalog = to_a2ui_catalog()
    return envelope(
        TOOL_CATALOG,
        {
            "catalog": "grid-view-spec",
            "source_contract": "GridViewSpec",
            "version": catalog.version,
            "block_types": list(catalog.block_types),
            "components": _components_from_catalog(catalog.block_types),
        },
        [],
    )


def _patch_diagnostic(
    *,
    code: str,
    message: str,
    path: str = "",
) -> McpDiagnostic:
    return {
        "severity": "error",
        "code": code,
        "path": path,
        "message": message,
    }


def _block_wire(spec: GridViewSpec, block_id: str) -> dict[str, object]:
    wire = spec_to_wire(spec)
    blocks_raw = wire.get("blocks")
    if not isinstance(blocks_raw, list):
        raise KeyError(block_id)
    for item in blocks_raw:
        if isinstance(item, dict) and item.get("id") == block_id:
            return dict(item)
    raise KeyError(block_id)


def _area_blocks(spec: GridViewSpec, area_id: str) -> tuple[str, ...] | None:
    from grid_view_spec.types.layout import GridViewArea

    def find(area: GridViewArea) -> tuple[str, ...] | None:
        if area.id == area_id:
            return area.blocks
        for child in area.areas:
            found = find(child)
            if found is not None:
                return found
        return None

    return find(spec.layout.root)


def _resolve_after_index(spec: GridViewSpec, area_id: str, block_id: str, after: object) -> int:
    if after is None:
        return -1
    blocks = _area_blocks(spec, area_id)
    if blocks is None:
        return -1
    if not isinstance(after, str):
        return -1
    try:
        index = blocks.index(after) + 1
    except ValueError:
        return len(blocks)
    # The index applies after the moved block has left the area.
    return index - 1 if block_id in blocks[:index] else index


def _decode_add_block(
    raw: Mapping[str, object],
    *,
    spec: GridViewSpec,
    path: str,
) -> tuple[A2UIPatchOp | None, McpDiagnostic | None]:
    block_raw = raw.get("block")
    if not is_wire_mapping(block_raw):
        return None, _patch_diagnostic(
            code="invalid_wire",
            message="add_block requires block object",
            path=path,
        )
    try:
        block = decode_block(block_raw)
    except (KeyError, TypeError, ValueError) as exc:
        return None, _patch_diagnostic(
            code="invalid_wire",
            message=str(exc),
            path=path,
        )
    area_raw = raw.get("area_id")
    if area_raw is not None and not isinstance(area_raw, str):
        return None, _patch_diagnostic(
            code="invalid_wire",
            message="add_block area_id must be a string",
            path=path,
        )
    area_id = area_raw or ""
    return A2UIPatchOp(
        op="add_block",
        block_id=block.id,
        block=block,
        area_id=area_id,
        index=_resolve_after_index(spec, area_id, block.id, raw.get("after")),
    ), None


def _decode_patch_op(
    raw: Mapping[str, object],
    *,
    spec: GridViewSpec,
    op_index: int,
) -> tuple[A2UIPatchOp | None, McpDiagnostic | None]:
    path = f"ops[{op_index}]"
    op_raw = raw.get("op")
    if not isinstance(op_raw, str) or op_raw not in _PATCH_OPS:
        # Only a string is echoed: ``repr`` of a deeply nested value raises RecursionError.
        named = repr(op_raw) if isinstance(op_raw, str) else f"of type {type(op_raw).__name__}"
        return None, _patch_diagnostic(
            code="unknown_patch_op",
            message=f"unsupported patch op {named}",
            path=path,
        )
    op: A2UIPatchOpKind = op_raw

    if op == "add_block":
        return _decode_add_block(raw, spec=spec, path=path)

    block_id_raw = raw.get("block_id")
    if not isinstance(block_id_raw, str) or not block_id_raw:
        return None, _patch_diagnostic(
            code="invalid_wire",
            message=f"{op} requires block_id",
            path=path,
        )
    block_id = block_id_raw

    if op == "update_block":
        set_raw = raw.get("set")
        if not is_wire_mapping(set_raw):
            return None, _patch_diagnostic(
                code="invalid_wire",
                message="update_block requires set object",
                path=path,
            )
        try:
            merged: dict[str, object] = dict(_block_wire(spec, block_id))
            merged.update(set_raw)
            merged["id"] = block_id
            block = decode_block(merged)
        except KeyError:
            return None, _patch_diagnostic(
                code="PATCH_MISSING_BLOCK",
                message=f"unknown block id {block_id!r}",
                path=path,
            )
        except (TypeError, ValueError) as exc:
            return None, _patch_diagnostic(
                code="invalid_wire",
                message=str(exc),
                path=path,
            )
        return A2UIPatchOp(op="update_block", block_id=block_id, block=block), None

    if op == "remove_block":
        return A2UIPatchOp(op="remove_block", block_id=block_id), None

    area_id_raw = raw.get("area_id")
    if not isinstance(area_id_raw, str) or not area_id_raw:
        return None, _patch_diagnostic(
            code="invalid_wire",
            message=f"{op} requires area_id",
            path=path,
        )
    index = _resolve_after_index(spec, area_id_raw, block_id, raw.get("after"))
    return A2UIPatchOp(
        op=op,
        block_id=block_id,
        area_id=area_id_raw,
        index=index,
    ), None


def _step_diagnostics(items: Sequence[GridViewDiagnostic], op_index: int) -> list[McpDiagnostic]:
    """MCP diagnostics of a failed op; errors without a path point at the op."""
    path = f"ops[{op_index}]"
    diagnostics: list[McpDiagnostic] = []
    for item in items:
        mapped = diagnostic_to_mcp(item)
        if mapped["severity"] == "error" and not mapped["path"]:
            mapped = _patch_diagnostic(code=mapped["code"], message=mapped["message"], path=path)
        diagnostics.append(mapped)
    if not diagnostics:
        diagnostics.append(
            _patch_diagnostic(code="patch_failed", message="patch op failed", path=path)
        )
    return diagnostics


def run_apply_patch(
    spec: Mapping[str, object],
    patch: Sequence[object],
    *,
    policy: GridViewMcpPolicy | None = None,
) -> McpEnvelope:
    active_policy = policy or GridViewMcpPolicy()
    input_wire = dict(spec)

    try:
        decoded_spec = decode_spec(spec)
    except (KeyError, TypeError, ValueError) as exc:
        return invalid_wire_envelope(TOOL_PATCH, spec, exc)

    grid_policy = active_policy.to_grid_view_policy()
    current = decoded_spec
    for op_index, item in enumerate(patch):
        if not is_wire_mapping(item):
            return envelope(
                TOOL_PATCH,
                {"spec": input_wire},
                [
                    _patch_diagnostic(
                        code="invalid_wire",
                        message="patch op must be an object",
                        path=f"ops[{op_index}]",
                    )
                ],
            )
        # Decoded against the spec the earlier ops produced: ``after`` and ``set`` read it.
        op, error = _decode_patch_op(item, spec=current, op_index=op_index)
        if op is None:
            return envelope(TOOL_PATCH, {"spec": input_wire}, [error] if error else [])
        step = apply_a2ui_patch(current, A2UIPatch(ops=(op,)), policy=grid_policy)
        if not step.ok or step.spec is None:
            return envelope(
                TOOL_PATCH, {"spec": input_wire}, _step_diagnostics(step.diagnostics, op_index)
            )
        current = step.spec

    denied = [diagnostic_to_mcp(item) for item in wire_policy_diagnostics(current, grid_policy)]
    if denied:
        return envelope(TOOL_PATCH, {"spec": input_wire}, denied)
    wire = spec_to_wire(current)
    return envelope(TOOL_PATCH, {"spec": wire}, [])
