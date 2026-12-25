# JavaScript runtime

The core bundle is `gridviewspec.min.js`. It covers simple tables, filters, KPI, column
settings, dialogs, and page boot. Heavier features ship as separate bundles, which
`{% grid_view_spec_assets part='js' %}` or the runtime loads when a page needs them:

| Bundle | Adds |
|--------|------|
| `gridviewspec-charts.min.js` | ECharts rendering |
| `gridviewspec-ag-grid.min.js` | AG Grid host, filters, tooltip |
| `gridviewspec-filter-workspace.min.js` | Filter drawer workspace |

## Boot

The core bundle calls `GridView.bootScope(document)` on `DOMContentLoaded`, in every host. After
HTMX swaps it boots the swapped element itself. Call `GridView.bootScope(root)` only for content
that you insert yourself.

## Key APIs

| API | Purpose |
|-----|---------|
| `GridView.bootScope(root)` | Boot all widgets in scope |
| `GridView.registerRenderer` | Custom AG Grid cell renderer |
| `GridView.registerAction` | Handler for a named row, cell, batch, or keyboard action |
| `GridView.registerCommit` | Edit commit handler |
| `GridView.registerDrop` | Async named tree drop handler; return `true` only after the host persists the move |
| `GridView.confirm` / `GridView.notify` | Confirmation dialog and toast |
| `GridView.AgGrid.createInfiniteDatasource` | AG Grid data blocks |
| `GridView.AgGrid.syncExportHref` | Live export column sync |

Full reference, including events: [JavaScript API](../reference/javascript.md).

## i18n

Package templates call `host.translate("dotted.key")`. `GridView.i18n.t("dotted.key", "fallback")`
reads the catalog of the [page configuration](../reference/javascript.md#page-configuration).

[Internationalization](../guides/i18n.md)
