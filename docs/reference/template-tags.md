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
| `force_ag_grid` | `False` | Emit AG Grid assets without the request mark, for example for your own grid |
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

It loads AG Grid once per request, also together with `part='js'`. It emits scripts only, no CSS, and only when the request is marked or `force_ag_grid=True` is set.

## GridViewSpec

```django
{% render_grid_view_spec page.spec page.rows %}
```

`page.rows` is optional; AG Grid tables with a datasource do not need it. The tag reads
`request` from the template context, so render with a request and keep the
`django.template.context_processors.request` context processor enabled.

Lazy blocks: `/grid/lazy/` — [Django integration](../integration/django.md#lazy-blocks).

## Export URLs

Prefer **`GridViewExportAction`** in the spec. For your own link, use Django's `url` tag:

```django
<a href="{% url 'grid_view_spec:export_xlsx' %}?builder=orders&amp;q={{ request.GET.q|urlencode }}">Excel</a>
```

## Related

- [Getting started](../getting-started.md)
- [JavaScript reference](javascript.md)
