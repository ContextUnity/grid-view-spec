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
| **Wire / MCP** | `grid-view-spec` core | `spec_to_wire`, `gridview_validate` | N/A | N/A |

Django is one integration path. The spec contract is framework-agnostic.

### Hosts compared

| Feature | Django | FastAPI and Starlette |
|---------|--------|-----------------------|
| Page | `{% render_grid_view_spec spec rows %}` in your template | `grid.page(request, spec=…, rows=…)`, with your own template if you name one |
| CSS and JavaScript | Tag `{% grid_view_spec_assets %}` and `staticfiles` | Served by `GridView(app)` |
| Search, filters, sort in the browser | Yes | Yes |
| The same search over rows in Python | `grid_view_spec.search.select_rows` | `grid_view_spec.search.select_rows` |
| The same search in the database | `select_queryset` on the ORM | No: write the query yourself, or select from loaded rows |
| Facet counts | Rows, or `compute_queryset_facets` on the ORM | Rows |
| PDF and XLSX export | Yes, 5 files in 60 seconds for each visitor, format, and builder | Yes, without a limit: add your own |
| Lazy blocks, filter dictionary | Yes | Yes |
| Access to these routes | `GRID_VIEW_SPEC_GUARD` | `GridView(app, guard=…)` |
| Saved views and searches | ORM model, after `migrate` | Your store with two methods; [SQLite and PostgreSQL examples](../integration/host-contract.md#preference-store) |
| Inline editing | Your endpoint, with the CSRF token of Django | Your endpoint |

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
| `[starlette]` / `[fastapi]` | `GridView` for ASGI applications |
