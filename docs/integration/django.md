# Django integration

Full backend contract (prefs, export, `GridViewHost`, Starlette comparison):
[Host contract](host-contract.md).

## Install

```bash
pip install "grid-view-spec[django]"
```

```python
INSTALLED_APPS = ["grid_view_spec.backends.django"]
```

```bash
python manage.py migrate grid_view_spec_django
```

The app registers its templates and the `grid_view_spec` tag library; no `TEMPLATES` change is
needed.

The Django app label is **`grid_view_spec_django`**. Saved column presets use ORM table **`grid_view_spec_gridpreference`**.

## URLs (host-mounted)

**Recommended — package defaults:**

```python
from django.urls import include, path

urlpatterns = [
    path("", include("grid_view_spec.backends.django.urls")),
    # → POST /grid/preferences/
    # → GET  /grid/export/pdf/?builder=…
    # → GET  /grid/export/xlsx/?builder=…
    # → GET  /grid/lazy/?page=…&block_id=…
    # → GET  /grid/filter-dictionary/?grid=…&field=…
]
```

**Explicit mount (same URL name contract):**

```python
from django.urls import path
from grid_view_spec.backends.django.views import (
    column_filter_dictionary,
    export_pdf,
    export_xlsx,
    load_lazy_block,
    save_grid_prefs,
)

urlpatterns = [
    path("grid/preferences/", save_grid_prefs, name="api_grid_preferences"),
    path("grid/export/pdf/", export_pdf, name="api_export_pdf"),
    path("grid/export/xlsx/", export_xlsx, name="api_export_xlsx"),
    path("grid/lazy/", load_lazy_block, name="lazy"),
    path(
        "grid/filter-dictionary/",
        column_filter_dictionary,
        name="api_column_filter_dictionary",
    ),
]
```

Paths are yours to choose; the package resolves the URL **names**.

The package does not authenticate these routes. The preferences view stores data only for a
signed-in user. The export, lazy, and filter-dictionary views return host data to any caller, so
protect them with host authentication.

Register PDF/XLSX builders in `AppConfig.ready()` — [Export page pattern](../export/page-pattern.md).

## Template

```django
{% load grid_view_spec %}
{% grid_view_spec_assets part='css' %}
…
{% render_grid_view_spec page.spec page.rows %}
{% block scripts %}{% endblock %}
{% grid_view_spec_assets part='js' force_core=True %}
{% block after_grid_view_js %}{% endblock %}
```

Custom renderers, actions, Alpine refs: [Django host extensions](django-host-extensions.md).

## Page loader

```python
from django.shortcuts import render
from grid_view_spec import validate_spec

def orders_view(request):
    page = load_orders_page(request)  # rows + GridViewSpec
    result = validate_spec(page.spec)
    if not result.ok:
        raise ValueError(result.diagnostics)
    return render(request, "orders.html", {"page": page})
```

Use the **same loader** for HTML and export — [Page pattern](../export/page-pattern.md).

## Lazy blocks

A block with [`GridViewLazyBlock`](htmx-assets.md#lazy-blocks) and an empty `endpoint` loads from
`GET /grid/lazy/?page=<spec.id>&block_id=<block.id>`. Register a loader for the page at startup:

```python
from grid_view_spec.backends.django.lazy import register_lazy_page_loader

def load_orders_lazy(host, request):
    page = load_orders_page(request)
    return page.spec, page.rows, "orders_table"  # default block id

register_lazy_page_loader("orders", load_orders_lazy)
```

The first argument is the spec `id`. The view renders one block as an HTML fragment. It answers
`404` for a page without a loader and `400` for a missing `page` or an unknown `block_id`.

## Settings

URL **names** (not paths) are configurable:

```python
GRID_VIEW_SPEC_EXPORT_PDF_URL = "api_export_pdf"
GRID_VIEW_SPEC_EXPORT_XLSX_URL = "api_export_xlsx"
GRID_VIEW_SPEC_GRID_PREFERENCES_URL = "api_grid_preferences"
GRID_VIEW_SPEC_LAZY_URL = "lazy"
```

Libraries and engines:

| Setting | Default | Purpose |
|---------|---------|---------|
| `GRID_VIEW_SPEC_AG_GRID_CDN_URL` | vendored file | AG Grid script URL |
| `GRID_VIEW_SPEC_AG_GRID_CSS_URL`, `GRID_VIEW_SPEC_AG_GRID_THEME_CSS_URL` | vendored files | AG Grid stylesheets; set both together |
| `GRID_VIEW_SPEC_AG_GRID_VERSION` | `"31.3.4"` | Version in the default stylesheet URLs when a CDN script URL is set; does not change the script |
| `GRID_VIEW_SPEC_ECHARTS_CDN_URL` | jsDelivr | ECharts script URL |
| `GRID_VIEW_SPEC_ECHARTS_VERSION` | `"5.5.1"` | Version in the default ECharts URL |
| `GRID_VIEW_SPEC_SORTABLE_CDN_URL` | jsDelivr | SortableJS script URL |
| `GRID_VIEW_SPEC_SORTABLE_VERSION` | `"1.15.2"` | Version in the default SortableJS URL |
| `GRID_VIEW_PDF_BACKEND` | `"weasyprint"` | [PDF export](../export/pdf.md) backend |
| `GRID_VIEW_XLSX_ENGINE` | `"xlsxwriter"` | [XLSX export](../export/xlsx.md) engine; `"openpyxl"` is the alternative |

Python helpers: `grid_view_spec.backends.django.conf` — `ag_grid_cdn_url()`, `echarts_cdn_url()`, `sortable_cdn_url()`.

Static assets ship under `grid_view_spec/static/grid_view_spec/` (`gridviewspec.min.js`, vendor AG-Grid, …).

## Faceted filtering

Faceted filters recompute each filter's options + counts on the currently filtered table
(exclude-own). Two surfaces share one `FacetSource` registry and one counting core:

- **AG-Grid column set filter** → package route `GET /grid/filter-dictionary/?grid=<grid_id>&field=<col_id>` (mounted by `include("grid_view_spec.backends.django.urls")` as `api_column_filter_dictionary`). This route is **not** authenticated by the package — mount it behind host auth/middleware, like the export routes, because it reflects filtered ORM values. An unknown grid or field returns `{"values": []}`.
- **Toolbar `GridViewFilters` bar** → host HTMX fragment endpoint (`GridViewFilters.facets=True` + `fragment_endpoint`) that re-renders the spec with counted options.

Register a `FacetSource` per grid at startup (e.g. in `AppConfig.ready()`):

```python
from django.apps import AppConfig
from grid_view_spec.search.facet_registry import FacetSource, register_facet_source

class DashboardConfig(AppConfig):
    name = "myapp.dashboard"

    def ready(self):
        register_facet_source(
            "doctors",
            FacetSource(
                schema=lambda req: doctors_facet_schema(req),
                apply_filters=lambda req, exclude: doctors_facet_queryset(req, exclude),
                column_field=lambda field: DOCTOR_FIELD_MAP.get(field, field),
            ),
        )
```

`apply_filters(req, exclude)` returns the queryset filtered by every active facet + search
**except** `exclude`. The dictionary view and the toolbar fragment handler both use it via
`grid_view_spec.backends.django.facets.compute_queryset_facets`. Full callback contract and an
example: [Faceted filtering](../filtering/facets.md).

## Theming

Both `simple` and `ag_grid` tables read one set of CSS tokens (`--cm-*` base palette →
`--cm-table-*` → AG-Grid `--ag-*` bridge). Override the base tokens once to unify table styling
across backends, dark mode, and scoped grids: [Theming with CSS tokens](theming.md).
