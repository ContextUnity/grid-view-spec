# Host backends

Two different “backend” concepts appear in docs — do not mix them.

**Full contract:** [Host contract — backends, GridViewHost, HTTP routes](../integration/host-contract.md)
(MCP: `gridview_catalog` → `host_backends`, `host_protocol`, `http_routes`).

## Render backends (HTTP / framework)

| Backend | Install | Render entry | Prefs | Export HTTP |
|---------|---------|--------------|-------|-------------|
| **Django** | `[django]` + `INSTALLED_APPS` | `{% render_grid_view_spec %}` | ORM `GridPreference`; save route in `backends.django.urls` | `export_pdf` / `export_xlsx` in `backends.django.urls` + builder registry |
| **Jinja2** | `grid-view-spec` core | `grid_view_spec.backends.jinja2.renderer.render_html(spec, rows, host=…)` | Host `GridViewHost` | Host |
| **Starlette / FastAPI** | `[starlette]` / `[fastapi]` | `GridView(app)` from `backends.starlette` or `backends.fastapi`, then `grid.page(request, spec=…, rows=…)` | Host store with `get` and `save`; save route included | Included + builder registry; protect it with `guard` |
| **Fragment** | `grid-view-spec` core | `backends.fragment.html.render_block_fragment` (one block for a lazy or HTMX swap) | Host `GridViewHost` | N/A |
| **Wire / MCP** | `[mcp]` | `spec_to_wire`, `gridview_validate` | N/A | N/A |

Django is one integration path. The spec contract is framework-agnostic.

`grid.page(…, template="page.html")` renders your own Jinja2 layout; see
[Host contract](../integration/host-contract.md).

`render_grid_view_spec(spec, rows, host=…)` returns HTML by default. `backend="context"` returns the
resolved `GridViewRenderContext`, and `backend="json"` returns that context as a JSON object.

## Table backends (`GridViewTable.backend`)

| Value | Meaning |
|-------|---------|
| `simple` | Server-rendered HTML `<table>`; client sort/search/filters |
| `ag_grid` | AG Grid Community + optional infinite datasource |

See [Tables overview](../tables/index.md).

## Optional extras

| Extra | Purpose |
|-------|---------|
| `[django]` | Django host adapter |
| `[pdf]` | WeasyPrint PDF export |
| `[xlsx]` | XlsxWriter Excel export |
| `[xlsx-all]` | XlsxWriter and openpyxl |
| `[static-charts]` | Matplotlib chart images for export |
| `[mcp]` | `gridviewspec-mcp` CLI |
| `[starlette]` / `[fastapi]` | `GridView` for ASGI applications |
