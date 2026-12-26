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

Django finds the templates and the `grid_view_spec` tag library in the app (`APP_DIRS`, on by default in a new
project). To replace a template of `grid_view/assets/`, put your own file under the same name in a
`DIRS` folder or in an app listed before the package.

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

**Your own paths.** Keep the names and the namespace:

```python
from django.urls import include, path
from grid_view_spec.backends.django.views import (
    column_filter_dictionary,
    export_pdf,
    export_xlsx,
    load_lazy_block,
    save_grid_prefs,
)

grid_routes = [
    path("columns/", save_grid_prefs, name="grid_prefs"),
    path("pdf/", export_pdf, name="export_pdf"),
    path("xlsx/", export_xlsx, name="export_xlsx"),
    path("block/", load_lazy_block, name="lazy"),
    path("values/", column_filter_dictionary, name="filter_dictionary"),
]
urlpatterns = [path("api/grid/", include((grid_routes, "grid_view_spec")))]
```

The package builds every address from these names, and so can you:
`reverse("grid_view_spec:export_pdf")` or `{% url 'grid_view_spec:export_pdf' %}`.

Leave out a route that you do not need. Without `grid_prefs`, the browser still keeps named presets,
but saved toolbar searches last only until the page is reloaded. A page that needs another missing route raises `ImproperlyConfigured`.

If the routes are inside another namespace, name the whole path:

```python
GRID_VIEW_SPEC_URL_NAMESPACE = "shop:grid_view_spec"
```

Include the package list once. A second include gives the warning `urls.W005`, and `reverse()` finds
only one of them.

### Access

`GRID_VIEW_SPEC_GUARD` names a function that decides on every request to these views, also in your
own URL list:

```python
# settings.py
GRID_VIEW_SPEC_GUARD = "myapp.access.grid_guard"

# myapp/access.py
def grid_guard(request):
    return request.user.is_authenticated and request.user.is_staff
```

A request passes only if the guard returns `True`. A response that the guard returns, such as a
redirect to the sign-in page, is sent as the refusal. Any other result gives `403`, and an exception
also refuses. The guard must be synchronous. `manage.py check` reports a name that cannot be
imported and an asynchronous guard.

Without the setting, the export, lazy, and filter-dictionary views answer `403` and the log says why.
The preferences view stays open, because it only touches the values of the signed-in user.

> [!WARNING]
> `"grid_view_spec.hosts.guard.allow_all"` makes every registered builder, loader, and facet source
> public.

The guard does not cover your own views, also when they call `render_lazy_block_response`. Error
answers of the package are plain text, but JSON when preferences are saved. Its answers have `Cache-Control: private, no-store`.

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

## Rows for AG Grid

`parse_infinite_params(request, table)` from `grid_view_spec.backends.django.ag_grid` reads the
range, search, filters, and sort of a row request; see [AG Grid rows](../tables/ag-grid.md#python-rows-from-a-queryset). It raises `BadRequest`, which Django answers with `400`,
for a negative or reversed range, for more than 1000 rows, for an `endRow` above 2147483647, and for
invalid filter or sort JSON. `max_page_size` changes the row limit. Code
that needs all rows, such as an export, must not send a range through this parser.

## Settings

`manage.py check` reports a setting that has a new name, an unknown engine, and a wrong row limit.

| Setting | Default | Purpose |
|---------|---------|---------|
| `GRID_VIEW_SPEC_GUARD` | none: data views closed | [Access](#access) to the package views |
| `GRID_VIEW_SPEC_EXPORT_LIMIT_KEY` | user, session, or address | Function that names a visitor for the [export limit](../export/pdf.md#export-limit) |
| `GRID_VIEW_SPEC_URL_NAMESPACE` | `"grid_view_spec"` | Namespace of the [package routes](#urls-host-mounted) |
| `GRID_VIEW_SPEC_AG_GRID_CDN_URL` | vendored file | AG Grid script URL |
| `GRID_VIEW_SPEC_AG_GRID_CSS_URL`, `GRID_VIEW_SPEC_AG_GRID_THEME_CSS_URL` | vendored files | AG Grid stylesheets |
| `GRID_VIEW_SPEC_AG_GRID_VERSION` | `"31.3.4"` | Version in the default stylesheet URLs when a CDN script URL is set; does not change the script |
| `GRID_VIEW_SPEC_ECHARTS_CDN_URL` | jsDelivr | ECharts script URL |
| `GRID_VIEW_SPEC_ECHARTS_VERSION` | `"5.5.1"` | Version in the default ECharts URL |
| `GRID_VIEW_SPEC_MAX_ROWS` | `1000000` | Most rows that an [export](../export/page-pattern.md#rows-of-an-export) reads from a queryset; `None` for no limit |
| `GRID_VIEW_SPEC_PDF_ENGINE` | `"weasyprint"` | [PDF export](../export/pdf.md) engine |
| `GRID_VIEW_SPEC_XLSX_ENGINE` | `"xlsxwriter"` | [XLSX export](../export/xlsx.md) engine; `"openpyxl"` is the alternative |

Static assets ship under `grid_view_spec/static/grid_view_spec/` (`gridviewspec.min.js`, vendor AG-Grid, …).

## Faceted filtering

Faceted filters recompute each filter's options + counts on the currently filtered table
(exclude-own). Two surfaces share one `FacetSource` registry and one counting core:

- **AG-Grid column set filter** → package route `GET /grid/filter-dictionary/?grid=<grid_id>&field=<col_id>` (mounted by `include("grid_view_spec.backends.django.urls")` as `grid_view_spec:filter_dictionary`). The [guard](#access) decides who can read it. An unknown grid answers `404`, and a field that the source does not declare answers `400`.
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
                column_field=DOCTOR_FIELD_MAP,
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
