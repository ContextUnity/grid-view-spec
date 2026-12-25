# Template tags

Load with `{% load grid_view_spec %}`. The tag library comes with the
`grid_view_spec.backends.django` app.

## Page assets (unified loader)

One tag loads CSS or JS; `render_grid_view_spec` marks AG Grid and chart requirements on the request.

| Tag | Where |
|-----|-------|
| `{% grid_view_spec_assets part='css' %}` | `<head>` |
| `{% grid_view_spec_assets part='js' force_core=True %}` | before `</body>` — loads `gridviewspec.min.js` and, when marked, AG Grid, charts, and the filter workspace |

| Argument | Default | Effect |
|----------|---------|--------|
| `part` | `'js'` | `'css'`, `'js'`, or `'ag_grid'` |
| `force_core` | `False` | Emit the core bundle even when nothing on the request asked for it |
| `force_ag_grid` | `False` | Emit AG Grid assets without the request mark |
| `force_charts` | `False` | Emit ECharts and the chart bundle without the request mark |

Each part is emitted once per request; a repeated call emits nothing.

The CSS tag usually runs before `render_grid_view_spec`, so it cannot see the mark. The runtime
then adds the AG Grid stylesheets at boot. To have them in `<head>`, pass `force_ag_grid=True`,
or call `mark_assets_from_spec(request, spec)` from `grid_view_spec.backends.django.assets` in
the view.

Partial that brings an AG Grid table after the main JS bundle already ran:

```django
{% grid_view_spec_assets part='ag_grid' %}
```

It emits scripts only, no CSS, and only when the request is marked or `force_ag_grid=True` is set.

## GridViewSpec

```django
{% render_grid_view_spec page.spec page.rows %}
```

`page.rows` is optional; AG Grid tables with a datasource do not need it. The tag reads
`request` from the template context, so render with a request and keep the
`django.template.context_processors.request` context processor enabled.

Lazy blocks: `/grid/lazy/` — [Django integration](../integration/django.md#lazy-blocks).

## CDN helpers

| Tag | Purpose |
|-----|---------|
| `{% sortable_cdn_url %}` | SortableJS (column settings) — the host adds this script |
| `{% ag_grid_cdn_url %}` | AG Grid Community; the vendored static file unless a CDN URL is configured |
| `{% echarts_cdn_url %}` | Apache ECharts |

`grid_view_spec_assets` already loads AG Grid and ECharts. Use their URL tags only on pages
that need the libraries on their own.

## Export URLs

| Tag | Purpose |
|-----|---------|
| `{% export_pdf_href builder … %}` | PDF export GET URL |
| `{% export_xlsx_href builder … %}` | XLSX export GET URL |

Keyword arguments become query parameters; empty values are dropped:

```django
<a href="{% export_xlsx_href 'orders' q=request.GET.q %}">Excel</a>
```

Prefer **`GridViewExportAction`** in the spec. Python: `grid_view_spec.backends.django.hrefs`.

## Related

- [Getting started](../getting-started.md)
- [JavaScript reference](javascript.md)
