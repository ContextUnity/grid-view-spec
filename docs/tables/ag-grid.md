# AG-Grid integration

`GridViewTable(backend="ag_grid")` renders an [AG Grid Community](https://www.ag-grid.com/) 31.x
table: toolbar, browser-local page state, infinite-model HTTP contract, server XLSX sync.

| Component | Owner |
|-----------|-------|
| `GridViewTable` spec, or `columnDefs` for a hand-wired grid | Host |
| JSON data API, ORM field maps, row serialization | Host |
| `AgGridPageSpec`, XLSX column resolution | Host (spec) + package (helpers) |
| Boot, `GridView.AgGrid.Host`, filters, toolbar, column settings | Package |
| `grid_view_spec.backends.django.ag_grid` | Package |
| `GridPreference` (named presets, saved searches) | Package model; host mounts save URL |

## Declare the table

```python
from grid_view_spec.types import GridViewColumn, GridViewDataSource, GridViewTable

GridViewTable(
    id="products",
    backend="ag_grid",
    columns=(
        GridViewColumn(id="sku", label="SKU"),
        GridViewColumn(id="name", label="Name"),
        GridViewColumn(id="cost", label="Cost", type="currency", hidden=True),
    ),
    datasource=GridViewDataSource(endpoint="/api/products/"),
    settings=("modal",),
    extra={"cache_block_size": 100, "row_height": 48},
)
```

The render emits the container `#cm-ag-grid-container-<id>` and a JSON boot config; the runtime
loads the AG Grid assets and creates the grid. With a `datasource` the grid uses the infinite row
model, reads the endpoint with `GET`, and needs an `id` in every row.

Without a `datasource` the grid shows the rows of the table, or else those given to the render function, and
searches, filters, and sorts them in the browser. The page then contains these rows, but only the fields that a
column reads: its `field`, `<field>_currency`, `<field>__…`, and fields that its `extra` names. A renderer that
needs another field needs a hidden column for it. Without rows, and for a table with `columns_var` or a
`column_source`, the page supplies them with `GridView.byId.get(id).setRowData(rows)`.

The page address keeps the search as `q` and the filters as `filters`. In a spec with several tables an AG Grid
table uses `<table id>.q` and `<table id>.filters`, so that each table keeps its own. Requests for data,
filter values, exports, and facets that refresh in place always use the plain names; a request for the page itself
has the names of the page address. An export action outside a toolbar needs `target="<table id>"` for this.

| `GridViewTable.extra` key | Default | Effect |
|---------------------------|---------|--------|
| `sync_url_state` | `True` | Mirror search and filters to the page URL |
| `url_page_state_keys` | `()` | URL parameters sent with every data request |
| `filters_selector` | `""` | CSS selector of the filter bars whose values are sent with every data request |
| `row_count_selector` | `""` | Element that receives the total row count |
| `xlsx_export_selector` | `""` | Export link kept in sync with the grid |
| `cache_block_size` | `100` | Rows per block |
| `dictionary_url` | — | Set-filter endpoint; see [Faceted set filter](#faceted-set-filter-package-dictionary-endpoint) |
| `columns_var` | — | Global JavaScript path of host `columnDefs`; replaces `columns` |
| `row_selection` | — | AG Grid `rowSelection` |
| `row_click_selection` | — | `"toggle"` toggles a row on click |
| `row_drag_entire_row`, `row_drag_multi_row` | `False` | Row dragging |
| `fit_columns` | `False` | Fit the columns to the grid width |
| `row_height` | `60` | Row height in pixels |

Column options: [Columns and renderers](columns.md#backend-options-in-extra).

## Script and style sources

The package ships AG Grid 31.3.4 as static files under `grid_view_spec/vendor/`, so AG Grid pages
work without a CDN. ECharts loads from jsDelivr on pages with charts. Django settings replace the
sources:

| Setting | Default | Purpose |
|---------|---------|---------|
| `GRID_VIEW_SPEC_AG_GRID_CDN_URL` | bundled file | AG Grid script URL |
| `GRID_VIEW_SPEC_AG_GRID_CSS_URL`, `GRID_VIEW_SPEC_AG_GRID_THEME_CSS_URL` | bundled files | AG Grid stylesheet URLs |
| `GRID_VIEW_SPEC_AG_GRID_VERSION` | `31.3.4` | Version of the jsDelivr stylesheets used when only the script URL is replaced |
| `GRID_VIEW_SPEC_ECHARTS_VERSION` | `5.5.1` | ECharts version |
| `GRID_VIEW_SPEC_ECHARTS_CDN_URL` | *(built from version)* | ECharts script URL |

```python
# settings.py — optional overrides
GRID_VIEW_SPEC_AG_GRID_CDN_URL = "https://static.myapp.example/vendor/ag-grid-community.min.js"
GRID_VIEW_SPEC_AG_GRID_CSS_URL = "https://static.myapp.example/vendor/ag-grid.css"
GRID_VIEW_SPEC_AG_GRID_THEME_CSS_URL = "https://static.myapp.example/vendor/ag-theme-quartz.css"
GRID_VIEW_SPEC_ECHARTS_VERSION = "5.5.1"
```

`{% grid_view_spec_assets %}` emits the tags.

## Architecture

```mermaid
flowchart TB
  subgraph browser
    AG[gridApi infinite model]
    MGR[GridView.AgGrid.Host]
    AJS[GridView.AgGrid]
    LS[(GridView.PageState)]
  end

  subgraph host_django
    COL[GridViewTable spec]
    VIEW[page view]
    API[GET data API]
    XLSX[GET export/xlsx builder]
    SPEC[AgGridPageSpec]
  end

  subgraph package
    PY[ag_grid.server]
    PREF[GridPreference]
  end

  VIEW --> MGR
  COL --> AG
  MGR --> AG
  MGR --> LS
  MGR --> PREF
  AJS --> AG
  AJS -->|startRow endRow filters sort q| API
  API --> PY
  AJS -->|export_cols q filters| XLSX
  SPEC --> XLSX
```

## Infinite data API contract

### Response

```json
{
  "data": [
    { "id": 1, "sku": "ABC-001", "customer": "Ada" }
  ],
  "lastRow": 45000
}
```

| Field | Type | Rule |
|-------|------|------|
| `data` | `object[]` | One object per row; keys = column `field` |
| `lastRow` | `int`, optional | Total row count after server filters (not page size); without it the grid keeps asking for blocks |
| `totalCount` | `int`, optional | Count shown in the toolbar counters instead of `lastRow` |

Empty keys may be omitted in sparse rows; export uses `AgGridPageSpec` column order, not `Object.keys(row)`.

### Request query parameters

| Param | Source | Type | Purpose |
|-------|--------|------|---------|
| `startRow` | `createInfiniteDatasource` | int | Block start (0-based) |
| `endRow` | `createInfiniteDatasource` | int | Block end (exclusive) |
| `filters` | AG Grid `filterModel` | JSON object | Server-side column filters |
| `sort` | AG Grid sort model | JSON array | Server-side sort |
| `q` | Toolbar search, else URL `q` | string | Quick search |
| `cols` | Visible columns | comma-separated | Multi-column search scope |
| `export_cols` | `syncExportHref` only | comma-separated | XLSX column ids (not sent on infinite fetch) |
| `action` | Host | string | e.g. `dictionary` for set-filter values |
| `field` | Host | string | Column id when `action=dictionary` |

Host-specific params (period, tab, …) come from `url_page_state_keys` and `filters_selector`, or from
`getExtraParams` in a hand-wired grid, and replay in export builders.

### Filter JSON (`filters` param)

Set filter:

```json
{ "status": { "values": ["Active", "Pending"] } }
```

Expression filter, the default column filter. `numeric` is `true` for `number` and `currency` columns:

```json
{ "cost": { "filterType": "cm-expr", "expr": ">10", "numeric": true } }
```

Empty and non-empty cells:

```json
{ "cost": { "mode": "empty", "numeric": true } }
```

Text filter of a host-defined column:

```json
{ "sku": { "filterType": "text", "type": "contains", "filter": "abc" } }
```

Supported text `type` values: `contains`, `notContains`, `equals`, `notEqual`, `startsWith`, `endsWith`.

An expression has the [toolbar syntax](../filtering/semantics.md#toolbar-search-q) without `label:term`. On the
server the type of the column decides whether it is a number; the server does not read `numeric`.

### Sort JSON (`sort` param)

```json
[{ "colId": "registered_esoz", "sort": "desc" }, { "colId": "name", "sort": "asc" }]
```

Every entry applies, in this order. Empty cells are last in both directions.

### Dictionary action

A host endpoint can serve set-filter values itself, for example under `action=dictionary`:

```
GET /api/products/?action=dictionary&field=record_match_status
→ { "values": ["…", "…"] }
```

Set `extra={"dictionary_url": "/api/products/?action=dictionary"}`. The grid requests it with `field`,
`grid`, the current page parameters, and `q`. Without a dictionary URL the checklist lists the loaded
rows.

### Faceted set filter (package dictionary endpoint)

For counts that stay in sync with every other filter and search (exclude-own), use the
package-provided `grid_view_spec:filter_dictionary` route plus a registered `FacetSource`:

```
GET /grid/filter-dictionary/?grid=<grid_id>&field=<col_id>&<current params>
→ { "values": [{"value": "Adult", "count": 42}, …] }
```

```python
extra={"dictionary_url": "/grid/filter-dictionary/"}
```

Register a `FacetSource` per grid at startup so the endpoint can resolve the filtered
source and count distinct values — see [Faceted filtering](../filtering/facets.md) for the
full callback contract and an example. Mount the route via
`include("grid_view_spec.backends.django.urls")` — [Django integration](../integration/django.md).

### Python: rows from a queryset

```python
from django.http import HttpRequest, JsonResponse

from grid_view_spec.backends.django.ag_grid import parse_infinite_params
from grid_view_spec.backends.django.search import ColumnSource, select_queryset
from grid_view_spec.types import GridViewColumn, GridViewDataSource, GridViewTable

PRODUCTS = GridViewTable(
    id="products",
    backend="ag_grid",
    datasource=GridViewDataSource(endpoint="/api/products/"),
    columns=(
        GridViewColumn(id="sku", label="SKU"),
        GridViewColumn(id="name", label="Name"),
        GridViewColumn(id="cost", label="Cost", type="currency"),
    ),
)
SOURCES = {name: ColumnSource(name) for name in ("sku", "name", "cost")}


def products_data(request: HttpRequest) -> JsonResponse:
    params = parse_infinite_params(request, PRODUCTS)  # at most max_page_size=1000 rows
    qs = select_queryset(Product.objects.all(), params.plan, SOURCES)
    page = qs[params.start_row : params.end_row]
    return JsonResponse({
        "data": list(page.values("id", "sku", "name", "cost")),
        "lastRow": qs.count(),
    })
```

`params.plan` holds the search, the column filters, and the sort; the search box searches the columns in `cols`.
[Querysets](../filtering/server.md#querysets) explains `ColumnSource`, its labels for stored codes, and the
errors. `params.plan.without("sku")` leaves out the filter of one column, for a dictionary answer:
`queryset_value_counts(qs, SOURCES["sku"])` from `grid_view_spec.backends.django.facets` counts its values.

`params` also has `visible_cols`, `action`, and `action_field`. Malformed JSON in `filters` or `sort`
raises `BadRequest`, which Django answers with status 400.

## AgGridPageSpec contract

```python
from grid_view_spec.types.ag_grid import AgGridColumnSpec, AgGridPageSpec

PRODUCTS_PAGE_SPEC = AgGridPageSpec(
    grid_id="products",
    columns=(
        AgGridColumnSpec("sku", "SKU"),
        AgGridColumnSpec("name", "Name"),
        AgGridColumnSpec("cost", "Cost", hide=True),
    ),
)
```

| `AgGridColumnSpec` field | Default | Meaning |
|--------------------------|---------|---------|
| `col_id` | — | AG Grid `colId` / row key |
| `label` | — | XLSX header, UI labels |
| `hide` | `False` | Default visibility when no live grid snapshot |
| `exportable` | `True` | Included in export resolution |
| `column_filter` | `default` | Column filter kind |

| `resolve_export_columns(spec, request)` input | Result |
|-----------------------------------------------|--------|
| `export_cols=a,b,c` (subset of exportable ids) | Those ids in request order |
| `export_cols` absent, empty, or without any exportable id | All columns with `exportable=True` and `hide=False` |

Constant: `EXPORT_COLS_PARAM = "export_cols"`.

## JavaScript contract

Load assets once per page (base template, outside HTMX swaps):

```django
{% load grid_view_spec %}
{% grid_view_spec_assets part='css' %}
{% grid_view_spec_assets part='js' force_core=True %}
```

`render_grid_view_spec` marks the assets a page needs, so AG Grid files load only on AG Grid pages.

### Boot sequence

```mermaid
sequenceDiagram
  participant T as GridView boot
  participant M as AgGrid.Host
  participant G as gridApi
  participant A as GridView.AgGrid
  participant S as data API

  T->>M: initGrid()
  M->>M: resolve page state and native initialState
  M->>G: createGrid(initialState)
  Note over G: restored columns are present before first paint
  G->>G: setGridOption columnDefs when a dynamic source resolves
  G->>A: setGridOption datasource
  A->>S: GET startRow endRow filters sort q
  S-->>A: data lastRow
  A->>G: successCallback
```

```javascript
// A later update by host code, after the grid is created.
const host = GridView.byId.get("products");
host.gridApi.setGridOption("columnDefs", ProductColumns);
host.gridApi.setGridOption(
  "datasource",
  GridView.AgGrid.createInfiniteDatasource({
    url: "/api/products-data/",
    gridId: "products",
    getExtraParams: () => ({ period: "2025-01" }),
    onLastRow: (count) => { /* toolbar counter */ },
  })
);
```

Refreshing definitions keeps live width, visibility, pin, and order state for retained
column ids; newly returned ids follow the refreshed definition order and removed ids
disappear. Do not reapply startup `PageState` after a runtime refresh. See
[Dynamic columns](columns.md#dynamic-columns) for the source and anchor contract.

### `gridOptions.context`

A rendered spec fills the context itself. A hand-wired grid sets it:

| Key | Default | Contract |
|-----|---------|----------|
| `gridId` | — | Equals the block id and `GridPreference.grid_id` |
| `syncUrlState` | `true` | `history.replaceState` for `q`, `filters`, `urlPageStateKeys` |
| `urlPageStateKeys` | keys from `getPageState()` | Domain params mirrored to URL |
| `getPageState()` | — | Returns `{ period: ["2024-01"], … }` for filter bar |
| `applyPageState(state, opts)` | — | Restores domain filter bar |
| `onFilterChange(host)` or `onFilterChanged(host)` | — | Hook after AG filter change (export sync) |
| `onDataReload(host)` | — | Hook after manual search reload; otherwise export links are synced automatically |
| `dictionaryUrl` | — | Base URL for set-filter dictionary fetch |

`document` receives `cm-grid-ready` after the grid is created and `cm-grid-state-change` when its
state changes, both with `detail.gridId`.

The rendered spec identity and optional `GridViewConfig.page_state_scope` select
browser page state. GridViewSpec does not read renderer-specific browser keys.

### Export href sync

```javascript
GridView.AgGrid.syncExportHref(linkEl, host, {
  getExtraParams: () => ({ period: "2025-01" }),
  exportColumns: true,  // writes export_cols (default true)
});
```

`syncExportHref` accepts either a runtime handle or a grid id string. `syncExportLinks`
updates every `[data-cm-export-sync][data-cm-grid-id="…"]` link for the grid. Both write the search,
filters, sort, and visible columns of the grid.

```javascript
GridView.AgGrid.syncExportHref(linkEl, "products", {
  getExtraParams: () => ({ period: "2025-01" }),
});
GridView.AgGrid.syncExportLinks("products");
```

Toolbar export links stay in sync without host code. A host link outside the toolbar calls
`syncExportHref` on first load and after filter, column, and search changes.

| `syncExportHref` option | Default | Effect |
|-------------------------|---------|--------|
| `exportColumns` | `true` | Visible column ids → `export_cols` |
| `includeVisibleCols` | `false` | Also set `cols` on export URL |

## Page wiring

### Template

```django
{% load grid_view_spec %}
{% render_grid_view_spec page.spec page.rows %}
```

Render the spec before the asset tags run, or call
`grid_view_spec.backends.django.assets.mark_assets_from_spec(request, spec)` in the view when the
styles are emitted in `<head>`. `{% grid_view_spec_assets part='ag_grid' %}` adds only the AG Grid
scripts; use it when the page shell already emitted the core bundle.

### Saved presets and searches

`DjangoGridViewHost` loads the presets and searches of the signed-in user for the block id and passes
them to the grid. The view does not add them to the template context.

### Save preferences URL (host-mounted)

Include `grid_view_spec.backends.django.urls`, or give the views
[your own paths](../integration/django.md#urls-host-mounted).

### XLSX link

```django
<a href="{% url 'grid_view_spec:export_xlsx' %}?builder=products&amp;period={{ period_filter|urlencode }}"
   data-cm-export-sync data-cm-grid-id="products">XLSX</a>
```

```python
from grid_view_spec.export import register_xlsx_export

register_xlsx_export("products", build_products_xlsx_job)
```

See [XLSX export](../export/xlsx.md) for the builder contract.

## Persistence

Column settings live in the core bundle (`GridView.createColumnSettings`). The grid host binds them
after it creates the grid; the simple table uses the DOM adapter. See [Column settings](settings.md).

AG Grid uses two persistence mechanisms:

| Mechanism | Identity | Contents |
|-----------|----------|----------|
| Browser-local `GridView.PageState` | `spec.id` + optional scope + namespace | `grid.<block-id>.columns`, `grid.<block-id>.ag_grid`, and `grid.<block-id>.presets` |
| Named `GridPreference` | Authenticated user + `grid_id` | User-named column presets and saved search bookmarks |

The URL is not a persistence mechanism. It carries shareable request state. URL
`q`, filters, and host URL values override browser-local fallback values.

`GridView.PageState` stores shared column layout in `grid.<block-id>.columns` and
AG-Grid-specific state in `grid.<block-id>.ag_grid`. It keeps the last browser-local
layout without writing it to Django. Named presets and searches use
the `grid_prefs` route when the host provides that endpoint.

### Restore precedence

| State | Source order |
|-------|--------------|
| Quick search | URL `?q=`, or `?<table id>.q=` in a spec with several tables → browser-local page state |
| AG filters | URL `?filters=` → browser-local page state |
| Host URL state | Host URL value → host page-state namespace |

See [Page state](../persistence/page-state.md) for namespaces.
See [Saved preferences](../persistence/preferences.md) for the named-preference API.

## Integration checklist

| # | Requirement |
|---|-------------|
| 1 | `{% grid_view_spec_assets part='css' %}` and `part='js' force_core=True` once per page |
| 2 | Block id = `GridPreference.grid_id` = facet source id |
| 3 | `include("grid_view_spec.backends.django.urls")`; `migrate grid_view_spec_django` |
| 4 | Data API: `{ data, lastRow }` + `parse_infinite_params` |
| 5 | XLSX: `AgGridPageSpec` + `resolve_export_columns` + a registered builder |

## Runtime constraints

| Rule | Detail |
|------|--------|
| HTMX | The core bundle loads outside swapped fragments; it loads AG Grid on demand after a swap |
| Search | Infinite model uses server `q`; not `quickFilterText` |
| Export | Server XLSX via registered builder — [XLSX export](../export/xlsx.md) |
| License | AG Grid Community 31.x APIs only |

## KPI and charts on grid rows

`GridView.createAgGridAdapter(gridApi)` exposes the filtered rows of a grid to KPI strips and charts.
See [KPI and charts](../visualization/kpi-charts.md#bind-to-ag-grid-rows).

## API reference

- [Python types](../reference/python-types.md)
- [JavaScript API](../reference/javascript.md)
- [Template tags](../reference/template-tags.md)
- [Saved preferences](../persistence/preferences.md)
