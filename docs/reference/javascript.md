# JavaScript API

Pre-built bundles ship under `grid_view_spec/static/grid_view_spec/`. The main entry is **`gridviewspec.min.js`**
(global `GridView`). Host projects do not need Node at runtime.

## Boot

`{% grid_view_spec_assets part='js' force_core=True %}` loads the core bundle, which boots the page:

| API | Purpose |
|-----|---------|
| `GridView.bootScope(scope?)` | Scan a DOM subtree (default `document`) and boot tables, filters, KPI, charts, column settings, and GridViewSpec roots |
| `GridView.boot(root?)` | Boot one element, or re-run scope boot when omitted |

The core bundle calls `GridView.bootScope(document)` on `DOMContentLoaded` in every host, and boots
elements swapped by HTMX (`htmx:afterSwap`, `htmx:oobAfterSwap`). Call `GridView.bootScope(root)`
only for content that you insert yourself. A repeated script tag of the core bundle does nothing.

## Loading scripts

### GridViewSpec pages

```django
{% load grid_view_spec %}
{% grid_view_spec_assets part='js' force_core=True %}
```

Load order:

1. [Page configuration](#page-configuration), as JSON data
2. AG Grid library, on AG Grid pages
3. `gridviewspec.min.js` — core runtime
4. `gridviewspec-filter-workspace.min.js`, `gridviewspec-ag-grid.min.js`, and ECharts with
   `gridviewspec-charts.min.js`, each only when the page needs it

The tag emits no inline script, so a strict
[Content Security Policy](../integration/htmx-assets.md#content-security-policy) needs no nonce.

Inclusion tags (`render_grid_view_spec`, …) only **mark** which optional bundles a page
needs; the actual ``<script>``/``<link>`` tags are emitted by ``{% grid_view_spec_assets %}``.
Always call it once per page (CSS in ``<head>`` + JS before ``</body>``).

### Page configuration

The runtime reads its settings from one element, `<script type="application/json"
id="grid-view-config">`. All keys are optional:

| Key | Purpose |
|-----|---------|
| `preferencesUrl` | POST URL for named presets and saved searches; empty turns the POST off |
| `i18n` | Translations by dotted key |
| `agGridCdn`, `agGridPlugin`, `agGridCss` | URLs for `GridView.assets.ensureAgGrid()`; `agGridCss` is a list |
| `chartsCdn`, `chartsPlugin` | URLs for `GridView.assets.ensureCharts()` |
| `filterWorkspacePlugin`, `filterWorkspaceCss` | URLs for `GridView.assets.ensureFilterDrawerWorkspace()` |

With the URLs, the runtime loads a bundle that the page did not start with. The Django tag and
`grid_view_assets("js")` of the Starlette and FastAPI host write the element. Another host serializes it with `grid_view_spec.types.json.json_script`, which keeps
text from ending the element.

### Declarative confirmation

GridView actions, cell actions, and links (`<a data-cm-confirm>`) read `data-cm-confirm` as a
JSON string or object. Cancellation prevents the action, while acceptance invokes it once. Plain
buttons and forms are not intercepted by this attribute. The runtime also answers `htmx:confirm`
with the same dialog and shows `window.alert` messages as error toasts. It does not replace
`window.confirm`.

Column drag-reorder is built in; it needs no SortableJS. ECharts and AG Grid load through the asset tag or on demand.

### AG Grid pages

Boot JSON comes from the rendered spec; the host writes no boot script. See
[AG Grid integration](../tables/ag-grid.md).

### Table row updates and removal

Both table backends expose in-place row update/removal helpers so hosts do not need to reload the
entire page after approving, rejecting, or deleting rows:

| Backend | Method | Behaviour |
|---------|--------|-----------|
| `ag_grid` (`GridView.AgGrid.Host`) | `refreshRows({ force?, rowNodes? })` | Calls `refreshInfiniteCache()` (fallback `purgeInfiniteCache()`) on infinite row models; calls `refreshCells({ force: true, rowNodes })` on client-side models |
| `ag_grid` (`GridView.AgGrid.Host`) | `removeRows(rows)` | Calls `applyTransaction({ remove: rows })` on client-side models and returns `true`; falls back to `refreshInfiniteCache()` / `purgeInfiniteCache()` on infinite models and returns `false` |
| `simple` | `removeRows(predicateOrIds)` | Removes matching `.cm-row` DOM elements by predicate or `data-cm-row-id` / `data-row-id` list, calls `refreshRows()`, and returns the removed count |
| `simple` | `refreshRows()` | Re-syncs section visibility, `tr[data-cm-table-empty]`, record counters, footer visibility, and bound charts without reloading |

`simple` keeps `tr[data-cm-table-empty]` hidden when there are no `.cm-row` elements yet (before
initial rows arrive), so it only appears when an active filter hides all loaded rows. Custom Alpine
or HTMX tables should gate empty-state text behind an `initialized && !loading` flag.

## Handlers

Register handlers after the bundle and before `DOMContentLoaded`. In Django use the
[`after_grid_view_js` block](../integration/django-host-extensions.md#asset-and-script-order).

| API | Handler receives | Handler returns |
|-----|------------------|-----------------|
| `GridView.registerRenderer(id, fn)` | AG Grid cell params plus `column.extra` | HTML string or DOM element |
| `GridView.registerAction(id, fn)` | `{ rowId, gridId, params, selectedValue, event, source }`; `source` is `row`, `cell`, `batch`, or `keyboard` | Nothing |
| `GridView.registerCommit(id, fn)` | `{ rowId, gridId, columnId, field, oldValue, newValue, changes }` | `false` or `{ ok, status, message, row }`; may be a promise |
| `GridView.registerDrop(id, fn)` | `{ treeId, sourceId, targetId, sourceType, targetType, position }`; `position` is `inside` or `after` | `true` once the move is saved; may be a promise |

A renderer's string is inserted as HTML: escape every row value in it, quotes included, or return a
DOM element and set `textContent`.

`GridView.invokeAction`, `invokeCommit`, and `invokeDrop` run a registered handler by id.

```javascript
GridView.registerAction("archive_order", async function (ctx) {
  var response = await fetch("/orders/" + encodeURIComponent(ctx.rowId) + "/archive/", {
    method: "POST",
    headers: { "X-CSRFToken": csrfToken },
  });
  GridView.notify(
    response.ok
      ? { message: "Order archived", tone: "success" }
      : { message: "Archive failed", tone: "error" }
  );
});
```

## Dialogs and notifications

`GridView.confirm(options)` returns `Promise<boolean>`. Pass a message string or an object:

| Option | Values |
|--------|--------|
| `title`, `message`, `confirmText`, `cancelText` | Text |
| `tone` | `default`, `primary`, `warning`, `danger` |
| `closeOnBackdrop` | `true` by default |

`GridView.notify(options)` shows a toast and returns `{ id, element, dismiss }`. Pass a message
string or an object:

| Option | Values |
|--------|--------|
| `id`, `title`, `message` | Text |
| `tone` | `info` (default), `success`, `warning`, `error`, `danger` |
| `duration` | Milliseconds, default `4000`; `0` or less keeps the toast open |
| `action` | `{ label, onClick }` |

See [Dialogs and notifications](../blocks/dialogs-notifications.md).

## Events

The runtime dispatches these DOM events:

| Event | Target | `detail` |
|-------|--------|----------|
| `cm-filter-change` | `document`, or the filter bar (bubbles) after a facet refresh | `{ state, bar }`; a facet refresh adds `facetsRefreshComplete: true` |
| `cm-grid-state-change` | `document` | `{ gridId }`, or `{ source: "column-filter" }` for a simple table |
| `cm-grid-ready` | `document` | `{ gridId }`, when an AG Grid table is ready |
| `cm:row-saved` | Simple table (bubbles) | `{ rowId, changes, row }` after an inline edit is saved; AG Grid tables do not dispatch it |
| `cm:nav-item-drop` | Navigation tree (bubbles, cancelable) | `{ treeId, sourceId, targetId, position, sourceNode, targetNode, originalEvent }`; `preventDefault()` cancels the move |
| `gridview:gallery-open`, `gridview:gallery-close` | `document` | `{ galleryId, index, images }` |

The runtime listens for one host event. Dispatch `cm:notify` on `window` with a message string or
`notify` options as `detail` to show a toast without calling the API:

```javascript
window.dispatchEvent(
  new CustomEvent("cm:notify", { detail: { message: "Import finished", tone: "success" } })
);
```

## GridView.init

Used by chat panels and SPAs that receive resolved KPI, chart, and row data:

```javascript
var disconnect = GridView.init({
  root: document,
  artifact: { kpis: kpis, charts: charts, rows: rows },
  gridAdapter: adapter,
});
```

Initializes simple tables, KPI strips, charts, and optional AG Grid bindings. With a `gridAdapter`
it returns a function that removes the adapter's listeners; without one it returns `undefined`.

## AG-Grid infinite model

```javascript
GridView.AgGrid.createInfiniteDatasource({
  url: "/api/my-grid-data/",
  gridId: "my-grid",
  getExtraParams: function () { return { period: "2024-01" }; },
  onLastRow: function (total) { console.log(total); },
});

GridView.AgGrid.syncExportHref(linkEl, "my-grid", { exportColumns: true });
GridView.AgGrid.syncExportLinks("my-grid");
```

Tables rendered from a spec with a `datasource` do this on their own. Call the API directly only
for a grid you create yourself, and register it first with `GridView.byId.register(gridId, handle)`:
without a handle every request fails. The endpoint answers `{ data, lastRow, totalCount }`.

| API | Purpose |
|-----|---------|
| `createInfiniteDatasource(options)` | Wire AG Grid infinite `getRows` to your JSON API |
| `buildInfiniteQueryParams(...)` | Serialize block params, filters, sort, search |
| `syncExportHref(linkEl, gridId, options)` | Copy filters, sort, `q`, `col_q`, `export_cols` into export URL |
| `syncExportLinks(gridId, options)` | Update all `[data-cm-export-sync]` links |
| `GridView.byId.get(gridId)` | Runtime handle (`AgGridHost` or column settings) |
| `GridView.createColumnSettings(gridId, adapter, options)` | Column settings; build the adapter with `createAgGridColumnAdapter` or `createDomTableColumnAdapter` |

Toolbar markup uses `data-cm-grid-id`, `data-cm-col-action`, `data-cm-grid-action`, and
`data-cm-grid-search` — no inline JS required.

AG Grid stores browser-local table state through `GridView.PageState`; URL filter and
search values take precedence. See [AG-Grid — Persistence](../tables/ag-grid.md#persistence).

## Page state

`GridView.PageState` stores opaque browser-local persistent JSON for a rendered
spec root. It does not manage runtime state or render UI.

```javascript
const pageState = GridView.PageState.forRoot(root);

if (pageState) {
  pageState.put("layout.drawer", { open: true, width: 480 });
  const drawer = pageState.get("layout.drawer");
  pageState.remove("layout.drawer");
}
```

`forRoot()` returns `null` outside a connected GridViewSpec root. See
[Page state](../persistence/page-state.md) for identity, scopes, namespaces,
storage failures, and URL precedence.

## AG-Grid adapter (filtered KPI / charts)

```javascript
var adapter = GridView.createAgGridAdapter(gridApi);
GridView.bindGridKpis({ root: document, gridAdapter: adapter });
GridView.bindGridFilteredCharts(document, adapter);
```

| Method | Purpose |
|--------|---------|
| `getRows()` | Visible rows after filter/sort |
| `onChange(cb)` | Subscribe to model updates |

For static rows: `GridView.staticRowsAdapter(rowsArray)`.

## KPI helpers

| API | Purpose |
|-----|---------|
| `GridView.resolveKpis(specs, rows)` | Client-side aggregates |
| `GridView.Kpi.initKpiStrip(root, kpis, columns)` | Render resolved KPI cards |
| `GridView.bindGridKpis({ gridAdapter })` | Wire `[data-cm-grid-kpi]` strips |

## Charts

| API | Purpose |
|-----|---------|
| `GridView.initChart(el, config, rows)` | Mount one ECharts instance |
| `GridView.initAllCharts(scope)` | Scan `[data-cm-chart-config]` |
| `GridView.buildEchartsOption(config, rows)` | Build ECharts option object |
| `GridView.bindGridFilteredCharts(scope, adapter)` | Charts with `data_source="grid_filtered"` |

These calls need ECharts and the chart bundle. Await `GridView.assets.ensureCharts()` first when the
page had no chart at load.

## Simple Table

```javascript
GridView.SimpleTable.initAll(scope);
```

Usually called automatically from `GridView.bootScope()`.

## Search and filters

| API | Purpose |
|-----|---------|
| `GridView.parseSmartQuery(text)` | Parse smart-search syntax |
| `GridView.matchToolbarQuery`, `matchColumnFilter`, `matchAgGridQuickFilter` | Client matching |
| `GridView.buildFilterUrl(baseUrl, state)` | Put filter state into a URL; empty values are removed |
| `GridView.FilterBar.selectedFilterValues(root)` | Read the current values of a filter bar |
| `GridView.initToolbarSearch`, `GridView.ToolbarSearch` | Toolbar search and saved searches |

Client matching must stay aligned with Python search modules. Conformance fixtures live under
`tests/fixtures/`; run `npm run test:conformance` in `frontend/` and pytest filter tests after
behaviour changes. See [Filter semantics](../filtering/semantics.md).

## Gallery

`GridView.bootScope()` boots galleries. Thumbs come from `GridViewGallery` markup
(`data-cm-gallery`). When `lightbox` is true, click opens the package overlay (Escape, arrows,
prev/next). Overlay DOM is created on first open.

Hosts without gallery markup can open the same overlay:

```javascript
GridView.openGallery([{ url: "/media/a.jpg", alt: "A" }], 0);
GridView.closeGallery();
```

Lazy galleries (`data-cm-gallery-src`) fetch JSON and insert thumbs. Hosts may listen:

```javascript
document.addEventListener("gridview:gallery-open", function (event) {
  console.log(event.detail.galleryId, event.detail.index);
});
```

## i18n

```javascript
GridView.i18n.t("search.placeholder", "Search…");
```

Translations ship in `grid_view_spec/locale/`. The JS tag writes them to the
[page configuration](#page-configuration).

## Maintainer build

```bash
cd frontend && npm ci && npm run build
```

Commit regenerated files under `src/grid_view_spec/static/grid_view_spec/`. CI checks for drift.

### Generated wire types

TypeScript wire/authoring types are generated from `schema/grid-view-spec.v2.json` (the single
source of truth). After editing the schema, regenerate and commit the output:

```bash
cd frontend && npm run gen:types   # writes src/types/generated/grid-view-spec.ts
```

Import them from the `frontend/src/types/spec.ts` barrel. Drift is enforced by
`npm run gen:types:check` (also in `scripts/ci-gate.sh`) and `tests/test_ts_schema_parity.py`.
