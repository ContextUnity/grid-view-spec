# MCP server

The **gridviewspec-mcp** server exposes read-mostly tools for working with GridViewSpec JSON:
catalog, schema, validation, normalization, examples, and A2UI patches.

It runs as a separate process (stdio). It does not render HTML and does not need a web framework.

## Install

The plain package contains the server and registers the **`gridviewspec-mcp`** command. It needs no
other package and no extra.

```bash
pip install grid-view-spec
gridviewspec-mcp --help
```

The script is placed in the **same bin directory as pip** for that install:

| Install mode | CLI location |
|--------------|--------------|
| virtualenv | `venv/bin/gridviewspec-mcp` |
| `pip install --user` | `~/.local/bin/gridviewspec-mcp` |
| system-wide pip | system `bin/` (e.g. `/usr/local/bin`) |

Editable checkout:

```bash
pip install --user -e /path/to/grid-view-spec
# or
./scripts/install-mcp-cli.sh
```

Alternative entry (same server):

```bash
python -m grid_view_spec.mcp --help
```

## MCP client configuration

Point your MCP client at the installed command. Example `.mcp.json`:

```json
{
  "mcpServers": {
    "gridviewspec-mcp": {
      "command": "gridviewspec-mcp",
      "args": []
    }
  }
}
```

If the client does not inherit your shell `PATH`, use the full path from `which gridviewspec-mcp`.
Template: [`.mcp.json.example`](https://github.com/ContextUnity/grid-view-spec/blob/main/.mcp.json.example) in the repository root.

Optional policy flags in `args`, described in the [policy reference](../grid-view-spec.mcp):

```json
"args": ["--policy-allow-trusted-css-vars", "--policy-strict-unknown-config"]
```

Fallback when only a venv Python is available:

```json
{
  "command": "/path/to/venv/bin/python",
  "args": ["-m", "grid_view_spec.mcp"]
}
```

Tool names are prefixed with `gridview_`.

The server works with clients of both protocol generations: `2024-11-05` to `2025-11-25`, which open
with `initialize`, and `2026-07-28`, which sends its version with every request.

## Typical workflow

1. `gridview_catalog` — block types, layout rules, accepted values (`enums`), diagnostic codes, **host backends**, **`GridViewHost` protocol**, **HTTP routes** (prefs/export)
2. `gridview_examples` — start from a fixture (`minimal_valid_spec`, …)  
3. Draft or patch a spec  
4. `gridview_validate` — fix until `ok: true`  
5. `gridview_normalize` — stable field order before commit  
6. `gridview_apply_patch` — small edits to a valid spec

Human-readable host contract: [Host contract](../integration/host-contract.md).

## Tools

| Tool | Purpose |
|------|---------|
| `gridview_catalog` | Blocks, area types, registries, `integration_docs`, rules, `enums`, `diagnostic_codes`, `host_backends`, `host_protocol`, `http_routes`, `table_backends` |
| `gridview_schema` | JSON Schema for `GridViewSpec` or a `$defs` target (`GridViewTable`, `GridViewColumn`, `GridViewEditor`, `KpiSpec`, …) |
| `gridview_validate` | Structural and policy validation; an unknown block type or enum value answers `INVALID_WIRE` with the path of the field |
| `gridview_normalize` | Defaults and ordering |
| `gridview_examples` | Fixture specs |
| `gridview_a2ui_catalog` | A2UI projection catalog |
| `gridview_apply_patch` | Apply atomic patch operations |

Every tool returns the same envelope: `{ ok, tool, data, diagnostics }`.

## Patch operations

`gridview_apply_patch` takes `spec` and `patch`, a list of operations applied in order:

| `op` | Fields | Effect |
|------|--------|--------|
| `add_block` | `block`, optional `area_id`, `after` | Adds a block; its id comes from `block.id`. With `area_id` it is placed there, else place it with `place_block` |
| `update_block` | `block_id`, `set` | Shallow merge of `set` into the block |
| `remove_block` | `block_id` | Removes the block |
| `place_block`, `move_block` | `block_id`, `area_id`, optional `after` | Puts the block into an area behind the block id in `after`; appends when `after` is absent or unknown |
| `unplace_block` | `block_id`, `area_id` | Takes the block out of the area |

```json
[
  { "op": "add_block", "block": { "type": "content", "id": "note", "role": "callout", "body": "Draft data" } },
  { "op": "place_block", "block_id": "note", "area_id": "root" },
  { "op": "update_block", "block_id": "orders", "set": { "search_mode": "toolbar" } }
]
```

Each operation reads the spec that the earlier operations produced. The patch is atomic: when an
operation fails or the patched spec has errors, the answer carries the input spec and the diagnostics.

`gridview_validate`, `gridview_normalize`, and `gridview_apply_patch` answer `POLICY_DENIED` unless
the matching flag allows the content:

| Content | Flag |
|---|---|
| `mode="raw"` template block | `--policy-allow-raw-html` |
| `config.assets` or block `assets` | `--policy-allow-template-assets` |
| Any endpoint for data, options, forms, or saving with a scheme or a host | `--policy-allow-external-endpoints` |

The `policy` argument of `gridview_normalize` can only refuse more than these flags allow.

Full request/response shapes: [grid-view-spec.mcp](../grid-view-spec.mcp) in the repository.

## Upgrade

```bash
pip install --upgrade grid-view-spec
```

Editable installs pick up code changes immediately; re-run `./scripts/install-mcp-cli.sh` only after
dependency or entry-point changes in `pyproject.toml`.

## Host-specific wrappers

Applications may wrap this server (for example with local page examples). The generic tools stay
schema-only so they work across different host codebases.
