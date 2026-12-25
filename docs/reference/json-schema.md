# JSON Schema

Wire format for `GridViewSpec` v2:

**Repository file:** [`schema/grid-view-spec.v2.json`](https://github.com/ContextUnity/grid-view-spec/blob/main/schema/grid-view-spec.v2.json)

The installed package carries the same file at `grid_view_spec/schema/grid-view-spec.v2.json`.

## Python wire helpers

```python
from grid_view_spec import spec_from_wire, spec_to_wire

wire_dict = spec_to_wire(spec)

result = spec_from_wire(wire_dict)
if result.ok:
    spec = result.spec
else:
    for diagnostic in result.diagnostics:
        print(diagnostic.code, diagnostic.path, diagnostic.message)
```

`spec_from_wire` returns a `GridViewResult`, not a spec. A payload that cannot be decoded gives
`ok=False` with an `INVALID_WIRE` diagnostic, and a `mode="raw"` template block gives `POLICY_DENIED`
(see [Validation and wire](../spec/validation.md#policy)). Decoding does not check the rules between blocks;
call `validate_spec(spec)` for that. See [Validation and wire](../spec/validation.md).

## MCP

- `gridview_schema` — schema fragment for tooling
- `gridview_validate` — structural diagnostics on wire JSON

[MCP server](../tools/mcp-server.md)

## MCP contract file

Maintainer reference (not a tutorial): `docs/grid-view-spec.mcp` in the repository.
