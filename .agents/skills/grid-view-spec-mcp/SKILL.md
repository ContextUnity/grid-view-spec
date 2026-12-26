---
name: grid-view-spec-mcp
description: Use GridViewSpec MCP tools when authoring dashboard pages to grid-view-spec v2. Start with gridview_catalog, then gridview_validate before any render change.
---

# gridviewspec-mcp

MCP server CLI: **`gridviewspec-mcp`** → `grid_view_spec.mcp` (no Django runtime).

Install: `pip install grid-view-spec` or `./scripts/install-mcp-cli.sh` — see [mcp-server.md](../../../docs/tools/mcp-server.md).

## When to use

- Authoring `GridViewSpec` JSON or Python dataclasses for a new dashboard page
- LLM/chat output that must become a valid spec before merge
- Choosing Django vs Starlette wiring, prefs POST, or export mount — read catalog host sections first

## Workflow (strict order)

1. **`gridview_catalog`** — blocks, area types, rules, **`enums`**, **`diagnostic_codes`**, **`host_backends`**, **`host_protocol`**, **`http_routes`**
2. **`gridview_examples`** — `minimal_valid_spec` or rich fixture as a starting skeleton
3. **`gridview_schema`** — field-level JSON Schema for a block or a nested shape (`GridViewColumn`, `GridViewEditor`, `GridViewTableEdit`, `KpiSpec`, `GridViewChart`)
4. Build spec in host `page_data` (Python) or wire JSON
5. **`gridview_validate`** — stop until `ok: true` (no error diagnostics)
6. **`gridview_normalize`** — apply before committing wire JSON
7. **`gridview_apply_patch`** — small incremental edits only; `add_block` needs a following `place_block`; op shapes in [grid-view-spec.mcp](../../../docs/grid-view-spec.mcp)

## Host integration (from catalog)

| Topic | Catalog key | Human doc |
|-------|-------------|-----------|
| Render backends | `host_backends` | [host-contract.md](../../../docs/integration/host-contract.md) |
| `GridViewHost` methods | `host_protocol` | same |
| Prefs / export URLs | `http_routes` | [django.md](../../../docs/integration/django.md), [preferences.md](../../../docs/persistence/preferences.md) |
| Table `simple` vs `ag_grid` | `table_backends` | [tables/index.md](../../../docs/tables/index.md) |

### Django checklist (after spec validates)

1. `INSTALLED_APPS += "grid_view_spec.backends.django"` + `migrate grid_view_spec_django`
2. Mount routes: `include("grid_view_spec.backends.django.urls")` or your own paths, with the names of the package in the namespace `grid_view_spec`
3. Export (optional): `register_pdf_export` / `register_xlsx_export` in `AppConfig.ready()`; the guard below opens the views
4. Template: `{% load grid_view_spec %}` + `{% grid_view_spec_assets %}` + `{% render_grid_view_spec %}`

### Starlette / FastAPI

1. `grid = GridView(app, guard=…)` from `grid_view_spec.backends.fastapi` or `.starlette`
2. Return `grid.page(request, spec=…, rows=…)` from the route
3. Export (optional): `register_pdf_export` / `register_xlsx_export` at startup; `GridView` serves the routes
4. Preferences (optional): `preferences=` (a store with `get` and `save`) and `current_user=`

On every host the export, lazy, and filter-dictionary routes answer `403` until a guard opens them. Django
names it in `GRID_VIEW_SPEC_GUARD`. `grid_view_spec.hosts.guard.allow_all` opens them to everyone.

## Do not

- Render HTML via MCP (non-goal)
- Skip validate because “it looks fine”
- Use `action.target` as export builder key — use `params.builder` or `spec.id`
- Mount export views without host authorization
- Rely on the server to reject template blocks — `--policy-allow-raw-html` and `--policy-disallow-template-file` do not affect tool results
- Guess an enum value — an unknown `search_mode` or `editor.type` answers `INVALID_WIRE`; read catalog `enums`
- Put ORM, callables, or request objects in spec JSON

## Coexist with host MCP

Use the host application's own MCP server for its domain data;
**`gridviewspec-mcp`** covers grid page structure and the host HTTP contract only.
