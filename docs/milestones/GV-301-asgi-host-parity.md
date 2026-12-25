---
id: GV-301
title: One-call FastAPI and Starlette host with the Django feature set
doc_type: contract
status: planned
owners:
- src/grid_view_spec/hosts/
- src/grid_view_spec/backends/django/
- src/grid_view_spec/backends/starlette/
- src/grid_view_spec/backends/fastapi/
- src/grid_view_spec/templates/grid_view/assets/
- src/grid_view_spec/mcp/catalog.py
- tests/
- docs/integration/
- docs/concepts/backends.md
- docs/reference/python-types.md
- docs/maintainers/gridviewspec-architecture.md
- src/grid_view_spec/search/facet_registry.py
- src/grid_view_spec/export/registry.py
- src/grid_view_spec/export/pipeline.py
- docs/llm/grid-view-spec-llm-context.md
- .agents/skills/grid-view-spec-mcp/SKILL.md
- README.md
- demo/demo/templates/demo/
- demo/locale/
- docs/guides/i18n.md
- docs/reference/javascript.md
- docs/reference/template-tags.md
- frontend/src/column-settings/
- frontend/src/globals.d.ts
- src/grid_view_spec/render/block_registry.py
- src/grid_view_spec/render/spec_renderer.py
- src/grid_view_spec/types/host.py
invariants:
- 'INV-HOST-SINGLE-OWNER: Preference payload parsing, lazy block resolution, export dispatch, filter-dictionary counting, and the asset plan each have one framework-free owner in hosts/ or an existing core module. Django and ASGI adapters only translate requests, responses, and errors.'
- 'INV-HOST-LAYERS: hosts/ imports no backend and no web framework. Starlette is imported only under backends/starlette and backends/fastapi; Django only under backends/django.'
- 'INV-DJANGO-UNCHANGED: Django URL names, settings, template tags, public imports, status codes, and response bodies stay the same. The one exception: a preference body that cannot be parsed for any reason gets 400 instead of 500.'
- 'INV-ASGI-NONBLOCKING: Rendering, export builders, and other synchronous host callbacks started by GridView do not run on the event loop.'
- 'INV-HOST-ACCESS: The adapter grants no access of its own. Every data route passes the current request to the host callback, and one guard of the host decides for all of them. Only an explicit approval lets a request through; any other result or an error refuses it. Without a guard, the export, lazy-block, and filter-dictionary routes are closed.'
- 'INV-ASGI-ONE-WAY: GridView is the only public way to use the package in an ASGI application, and grid.page(template=...) is the only way to use an own page layout.'
acceptance_criteria:
- 'AC-1: GIVEN a FastAPI or Starlette app with one GridView(app) call, WHEN a route returns grid.page(request, spec=…, rows=…), THEN the response is a complete HTML page that loads exactly the bundles the spec needs, and every asset URL that the package serves answers 200.'
- 'AC-2: GIVEN a host with its own Jinja2 page, WHEN it renders the page through grid.page(template=...), THEN the functions grid_view and grid_view_assets in that template give the same block markup and asset tags as grid.page.'
- 'AC-3: GIVEN the same registered builders, loaders, and facet sources, WHEN Django, Starlette, and FastAPI receive equivalent export, lazy-block, filter-dictionary, and preference requests, THEN status codes, JSON bodies, block markup, and exported cell values match.'
- 'AC-4: GIVEN no preference store, WHEN a preference save arrives, THEN the answer says local_only and nothing is stored. GIVEN a store and an authenticated subject, THEN a later request reads the saved value, and one subject never reads the value of another.'
- 'AC-5: GIVEN a cross-origin or malformed preference save, WHEN it reaches the ASGI route, THEN it is rejected with a 4xx status and the store is unchanged.'
- 'AC-6: GIVEN the package, WHEN a developer looks for the ASGI entry point, THEN mount_page, page_route, StarletteGridViewHost, and the SortableJS settings no longer exist, and the documentation names their replacement.'
depends_on: []
---

# One-call FastAPI and Starlette host with the Django feature set

## Outcome and purpose

A spec renders the same markup under every host, but only Django ships the services around it.
FastAPI and Starlette applications write their own asset tags, export routes, lazy-block route,
filter-dictionary route, and preference endpoint, and `mount_page` gives the spec and rows no access
to the request. This milestone gives ASGI applications one entry object:

```python
app = FastAPI()
grid = GridView(app)


@app.get("/orders")
async def orders(request: Request):
    page = load_orders(request.query_params)
    return grid.page(request, spec=page.spec, rows=page.rows)
```

## Scope boundaries

- Facet counts and search on ASGI hosts work on the rows that the host passes. Database search for
  SQLAlchemy or another ORM is outside this milestone.
- The package ships no preference tables for ASGI hosts. The host supplies a store with `get` and `save`.
- Authentication stays in the host. The host can pass one function that names the current user for a
  request; without it, the user of Starlette's authentication middleware is used.
- Export throttling stays a Django feature. ASGI hosts limit requests in their own middleware.
- The browser runtime and the wire format stay unchanged.

## Prerequisite

The repository owner adds `fastapi`, `starlette`, and `httpx` to the `dev` dependency group before the
first claim, because `pyproject.toml` and `uv.lock` are protected paths. The current test environment has
no FastAPI, so no test calls `mount_page`.

## Current consumers

| Surface | Consumers that stay compatible |
|---|---|
| `register_lazy_page_loader` | nszu `doctors_list.py`, the demo, `test_gridviewspec_django_views.py` |
| `DjangoExportContext` | the demo, nszu tests, `test_gridviewspec_export.py` |
| `build_assets_context` | Django template tags |
| `mount_page`, `page_route`, `grid_static_mount`, `StarletteGridViewHost` (removed) | ContextUnity Forge, `mcp/catalog.py`, `README.md`, the MCP skill, host documentation, the demo install page |

## Tasks in this milestone

### task: shared-host-services

Move the framework-free logic out of the Django views. Follow the existing split between
`export/pipeline.py` (core) and `backends/django/export.py` (request adapter).

Edge cases:

- invalid preference JSON, or a payload without `grid_id` -> the same 400 answers as today
- a preference payload with only `searches` -> stored column presets stay
- unknown export builder or lazy page -> 404; missing or unknown `block_id` -> 400
- unknown facet source, or an empty `field` -> an empty value list with status 200

```yaml
task_ref: shared-host-services
target: |
  Give preference payload handling, lazy-loader registration and resolution, export dispatch, filter-dictionary counting, and the asset plan one framework-free owner each, and make the Django backend their first consumer with unchanged behavior and import paths.
scope:
- src/grid_view_spec/hosts/**
- src/grid_view_spec/backends/django/**
- src/grid_view_spec/search/facet_registry.py
- src/grid_view_spec/templates/grid_view/assets/**
- tests/test_gridviewspec_django_views.py
- tests/test_gridviewspec_export.py
- tests/test_facets.py
- docs/maintainers/gridviewspec-architecture.md
depends_on: []
```

### task: asgi-pages-and-assets

Deliver `GridView`, `page`, and the static mount.

Edge cases:

- the app is mounted under a prefix or behind a proxy with `root_path` -> asset and route URLs keep the prefix
- several specs on one page -> each bundle is emitted once
- a spec with charts or an AG Grid table -> the bundles load without extra host code
- `GridView` is called twice for one app -> a clear error at start-up
- the host supplies a translation function -> block and runtime labels use it
- a template block that names a host file -> rendered with the host's Jinja2 templates; without them, or with
  an unknown name, a clear error and never a blank block

```yaml
task_ref: asgi-pages-and-assets
target: |
  Add a GridView entry object for Starlette and FastAPI that serves the bundles, renders a full page or a fragment for the current request, and registers Jinja2 functions for host templates. Keep mount_page, page_route, and grid_static_mount working.
scope:
- src/grid_view_spec/backends/starlette/**
- src/grid_view_spec/backends/fastapi/**
- src/grid_view_spec/hosts/**
- tests/test_gridviewspec_asgi.py
depends_on:
- shared-host-services
```

### task: asgi-service-routes

Edge cases:

- PDF or XLSX extra is not installed -> the answer names the missing extra, and other routes keep working
- an async export builder or page loader -> awaited; a sync one -> run off the event loop
- repeated query parameters, such as `status=new&status=paid` -> both values reach the builder
- an anonymous preference save -> `local_only`, no store call
- the guard returns false, returns an unexpected value, or raises -> the request is refused
- no guard -> 403 for data routes, and a log message that says how to open them; preferences keep working
- a synchronous or asynchronous preference store -> loaded before rendering, so that no render thread waits
- a page with several specs -> the preferences of all of them are loaded
- a lazy loader raises `ValueError` -> 400, as in Django
- the host names the user through its own function, sync or async -> that user's preferences are read and saved
- no function and no authentication middleware -> anonymous, not an error
- a file name with non-ASCII characters -> a valid `Content-Disposition` header
- a stored preference of the current user -> `grid.page`, `grid.fragment`, and the template functions render with
  it, saved searches included

```yaml
task_ref: asgi-service-routes
target: |
  Serve export, lazy-block, filter-dictionary, and preference routes from GridView through the shared host services, with a host-supplied preference store and one optional guard for all routes. Run one table of host scenarios against Django, Starlette, and FastAPI.
scope:
- src/grid_view_spec/backends/starlette/**
- src/grid_view_spec/backends/fastapi/**
- src/grid_view_spec/hosts/lazy.py
- src/grid_view_spec/hosts/export.py
- src/grid_view_spec/mcp/catalog.py
- src/grid_view_spec/export/registry.py
- src/grid_view_spec/export/pipeline.py
- docs/llm/grid-view-spec-llm-context.md
- tests/test_gridviewspec_asgi.py
- tests/test_gridviewspec_host_parity.py
- tests/test_gridviewspec_mcp.py
- docs/integration/host-contract.md
- docs/concepts/backends.md
- docs/reference/python-types.md
- .agents/skills/grid-view-spec-mcp/SKILL.md
- README.md
- demo/demo/templates/demo/**
- demo/locale/**
- docs/guides/i18n.md
- docs/reference/javascript.md
- docs/reference/template-tags.md
- frontend/src/column-settings/**
- frontend/src/globals.d.ts
- src/grid_view_spec/render/block_registry.py
- src/grid_view_spec/render/spec_renderer.py
- src/grid_view_spec/types/host.py
depends_on:
- asgi-pages-and-assets
```
