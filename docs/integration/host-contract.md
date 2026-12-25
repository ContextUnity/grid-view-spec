# Host contract — backends, `GridViewHost`, HTTP routes

GridViewSpec is **framework-agnostic**. The spec describes layout and blocks only. Every runtime
needs a **host adapter** (`GridViewHost`) plus optional **HTTP routes** for persistence, export, and
lazy fragments.

This document is the integration contract for Django, Starlette, FastAPI, and headless renderers.
The same facts are exposed in MCP via `gridview_catalog` → `host_backends`, `host_protocol`,
`http_routes`.

---

## Two “backend” concepts

| Concept | Where | Examples |
|---------|-------|----------|
| **Render backend** | HTTP / framework adapter | Django templates, Jinja2, Starlette, FastAPI, JSON wire |
| **Table backend** | `GridViewTable.backend` field | `simple` (server HTML), `ag_grid` (AG Grid + datasource) |

Do not mix them. A Django app can render `backend="ag_grid"` tables; a Starlette app can render
`backend="simple"` tables.

---

## `GridViewHost` protocol

Defined in `grid_view_spec.types.host.GridViewHost`. **Not part of the spec JSON** — no callables
in wire payloads.

| Method | Responsibility |
|--------|----------------|
| `translate(key)` | i18n for package templates / JS catalog |
| `url_for(route, **params)` | Resolve logical route names (see below) |
| `template_exists(name)` | Host-owned `GridViewTemplate` files |
| `render_host_template(name, context)` | Render host template blocks |
| `get_grid_prefs(subject_id, grid_id)` | Load named column presets + saved searches |
| `save_grid_prefs(subject_id, grid_id, prefs)` | Persist prefs (optional per host) |
| `filter_state_from_request(spec)` | Read filter selection from request (no ORM) |
| `current_subject_id()` | Opaque user/subject id (`user pk`, token subject, …) |

**Host rules (renderer):**

- Domain **rows** come from host `page_data` — the renderer does not query ORM for table bodies.
- **Permissions** are resolved by the host before building the spec; the package does not call Brain
  or tenant APIs.
- Authenticated `subject_id` values must match the authenticated subject when saving prefs; the
  bundled Django save endpoint accepts anonymous requests as `local_only` and does not persist
  server-side preferences.

### Logical route names (`url_for`)

Constants for these ids are in `grid_view_spec.hosts` (`ROUTE_GRID_PREFS`, `ROUTE_EXPORT_PDF`,
`ROUTE_EXPORT_XLSX`, `ROUTE_LAZY`):

| Route id | Purpose |
|----------|---------|
| `grid_prefs` | POST save named presets / searches |
| `export_pdf` | GET PDF export |
| `export_xlsx` | GET XLSX export |
| `lazy` | Lazy block fragment, fetched by the runtime |

Django maps these to URL **names** via `GRID_VIEW_SPEC_*` settings. When a route is not mounted,
the bundled hosts return `/<route id>`. `GridViewHostConfig.default_locale` sets the PDF language.

---

## Render backends

### Django (`grid_view_spec.backends.django`)

| Piece | Module / entry |
|-------|----------------|
| Host | `DjangoGridViewHost` |
| Prefs storage | `DjangoOrmPrefs` → `grid_view_spec.backends.django.models.GridPreference` |
| Render tag | `{% render_grid_view_spec %}` (`grid_view_spec.backends.django.templatetags`) |
| Views | `save_grid_prefs`, `export_pdf`, `export_xlsx`, `load_lazy_block`, `column_filter_dictionary` |

**Install:** `pip install "grid-view-spec[django]"`, `INSTALLED_APPS += ["grid_view_spec.backends.django"]`,
`python manage.py migrate grid_view_spec_django`.

**Default HTTP routes** (optional include):

```python
path("", include("grid_view_spec.backends.django.urls"))
# → POST /grid/preferences/     (name api_grid_preferences)
# → GET  /grid/export/pdf/      (name api_export_pdf)
# → GET  /grid/export/xlsx/     (name api_export_xlsx)
# → GET  /grid/lazy/            (name lazy)
# → GET  /grid/filter-dictionary/ (name api_column_filter_dictionary)
```

Or register views explicitly (same URL **name** contract). See [Django integration](django.md).

**Export:** register builders in `AppConfig.ready()`. See [Export page pattern](../export/page-pattern.md).

### Jinja2 (`grid_view_spec.backends.jinja2`)

| Piece | Entry |
|-------|-------|
| Render | `grid_view_spec.backends.jinja2.renderer.render_html(spec, rows, host=…)` |
| Host | Any `GridViewHost` implementation (often `InMemoryHost` in tests) |

No Django, no ORM prefs. Host supplies `translate`, templates, and optionally custom prefs storage
behind `get_grid_prefs` / `save_grid_prefs`.

### Starlette / FastAPI (`grid_view_spec.backends.starlette`, `.fastapi`)

| Piece | Entry |
|-------|-------|
| Host | `StarletteGridViewHost` (extends `InMemoryHost`) |
| Page route | `routes.page_route(spec, rows)` → GET HTML |
| Static files | `static.grid_static_mount()` → mounts the bundles at `/static/grid_view_spec` |
| FastAPI helper | `grid_view_spec.backends.fastapi.mount_page(router, path, spec=…, rows=…)` |

`rows` is a sequence or a callable that returns one on each request.

```python
from fastapi import FastAPI
from grid_view_spec.backends.fastapi import mount_page
from grid_view_spec.backends.starlette.static import grid_static_mount

app = FastAPI()
app.router.routes.append(grid_static_mount())
mount_page(app, "/orders", spec=spec, rows=load_rows)
```

The response is the rendered fragment, without `<html>`, stylesheets, or scripts. For a full page,
or for your own `GridViewHost`, call `render_html` in your own route. The helpers always create a
`StarletteGridViewHost`, whose `translate` returns the key itself:

```python
from starlette.responses import HTMLResponse
from grid_view_spec.backends.jinja2.renderer import render_html

ASSETS = "/static/grid_view_spec"

def orders_page(request):
    body = render_html(spec, load_rows(), host=AppGridViewHost(request))
    return HTMLResponse(
        f'<!doctype html><link rel="stylesheet" href="{ASSETS}/gridviewspec.min.css">'
        f'{body}<script src="{ASSETS}/gridviewspec.min.js"></script>'
        "<script>GridView.bootScope()</script>"
    )
```

AG Grid and chart pages also need `window.__GridViewAssets`, or explicit script tags for the
library and its `gridviewspec-*` bundle. Django's `grid_view/assets/js.html` template shows the
full object.

**Identity:** `StarletteGridViewHost.current_subject_id()` returns the authenticated user from
`request.scope["user"]` (Starlette `AuthenticationMiddleware`): its `username` for `SimpleUser`,
else `identity`. An anonymous request, or an app without that middleware, gives `None`.

**Prefs:** no default POST route and no durable storage. All `StarletteGridViewHost` instances share
one in-memory `MemoryPrefs` per process, keyed by subject and grid. It is lost on restart and not
shared between workers. To keep preferences, use a host that implements `get_grid_prefs` and
`save_grid_prefs` (Redis, SQL, file, …), and mount a POST handler that saves them.

**Export:** no bundled ASGI export routes. Host mounts its own GET handlers or generates files
out-of-band.

**Install extras:** `pip install "grid-view-spec[starlette]"` or `"grid-view-spec[fastapi]"`.

### JSON / wire (`grid_view_spec.backends.json`)

`render_context_to_wire(ctx)` serializes a resolved render context: blocks plus their bound rows.
`render_grid_view_spec(spec, rows, host=…, backend="json")` returns the same payload.

The spec alone needs no host: use `spec_to_wire`, `spec_from_wire`, and `validate_spec` from
`grid_view_spec`, or the MCP tools.

### In-memory host (tests & scripts)

`grid_view_spec.hosts.memory.InMemoryHost` + `MemoryPrefs` — full protocol, no HTTP.

---

## Persistent state

GridViewSpec provides two persistence mechanisms:

| Mechanism | What | Owner |
|-----------|------|-------|
| `GridView.PageState` | Browser-local persistent UI layout and renderer state | Browser; `spec.id` + optional scope + namespace |
| `GridPreference` | Authenticated user's named presets and saved searches | Django ORM default; any `GridViewHost` persistence adapter |

The URL is authoritative shareable request state, not a persistence mechanism.
`MemoryPrefs` keeps named preferences in memory for tests and scripts that hold on to one
`InMemoryHost`.

`GridView.PageState` needs no host protocol method or HTTP route. It is not a server
session. `window.GridView.preferencesUrl`, emitted by `{% grid_view_spec_assets part='js' %}`,
controls only the named-preferences POST. An empty URL disables that POST while browser
page state continues to work.

**Django save API**

| | |
|---|---|
| Method | `POST` |
| URL name | `api_grid_preferences` (configurable) |
| Auth | Authenticated users write their own `GridPreference`; anonymous requests return `local_only: true` |
| Body | `{ "grid_id", "colPresets", "searches" }`; invalid JSON or a missing `grid_id` returns `400` |

See [Saved preferences](../persistence/preferences.md).

---

## Export — registry and HTTP

Export is **host-owned** at the HTTP layer even though builder functions live in the package.

1. Host registers builders: `register_pdf_export(key, …)`, `register_xlsx_export(key, …)` in
   `AppConfig.ready()` (or equivalent startup).
2. Host mounts GET views via `include("grid_view_spec.backends.django.urls")` or explicit paths.
3. Templates / `GridViewExportAction` pass `?builder=<key>` plus the same filter GET params the
   page loader reads.

**Export routes** ship in `grid_view_spec.backends.django.urls` but require registered builders and
host-side authentication — see table below.

| Concern | Prefs default | Export |
|---------|---------------|--------|
| Auth on view | None needed: anonymous requests return `local_only` and store nothing | Throttle only (5 requests per 60 seconds, then `429`) — host must add auth at URL or middleware |
| Empty registry | Harmless (save own prefs) | 404 until builders registered |
| Data access | User's own JSON | Builder runs host queries → **data dump surface** |
| Optional deps | Django ORM only | `weasyprint`, `xlsxwriter` |

Mounting `/export/pdf` and `/export/xlsx` is fine once builders are registered **and** the host
enforces authentication/authorization on those routes.

See [Export page pattern](../export/page-pattern.md), [PDF](../export/pdf.md), [XLSX](../export/xlsx.md).

---

## Optional Python extras

| Extra | Purpose |
|-------|---------|
| `[django]` | Installs Django for the adapter |
| `[pdf]` | WeasyPrint PDF backend |
| `[xlsx]` | xlsxwriter |
| `[xlsx-all]` | xlsxwriter and openpyxl |
| `[static-charts]` | matplotlib, for charts in PDF exports |
| `[mcp]` | `gridviewspec-mcp` CLI |
| `[starlette]` / `[fastapi]` | ASGI page helpers |

Import laziness: optional PDF/XLSX deps load only when export views run.

---

## Checklist — new Django host page

1. `INSTALLED_APPS` + `migrate grid_view_spec_django`
2. Mount prefs: `include("grid_view_spec.backends.django.urls")` or explicit `api_grid_preferences`
3. `{% grid_view_spec_assets part='css' %}` in `<head>` + `part='js' force_core=True` before `</body>`
4. `page_data` → `GridViewSpec` + rows; `{% render_grid_view_spec page.spec page.rows %}`
5. Optional export: register builders + mount `export_pdf` / `export_xlsx` + auth

---

## Checklist — Starlette / FastAPI host page

1. Mount static files: `grid_static_mount()`
2. Serve the HTML: `mount_page` for a fragment, or `render_html` in your own route for a full page
   or a custom `GridViewHost`
3. Load `gridviewspec.min.css` and `gridviewspec.min.js`, then call `GridView.bootScope()`
4. Optional: POST handler calling `host.save_grid_prefs(subject_id, grid_id, prefs)`
5. Export: custom GET routes or skip server export

---

## MCP discovery

`gridview_catalog` returns `host_backends`, `host_protocol`, and `http_routes` alongside block
types and spec rules. Use it before authoring specs in any host codebase.
