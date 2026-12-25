---
title: "Django Demo Host Architecture"
doc_type: architecture
---

# Django Demo Host Architecture

This repository implements a Django host application showcasing the capabilities, rendering pipelines, and interaction models of `grid_view_spec`.

## Architectural boundaries

The integration strictly separates host application responsibilities from layout specification semantics.

> [!IMPORTANT]
> Invariant: The Django host retains 100% ownership of database queries, permissions, CSRF validation, and data slicing; `grid_view_spec` validates and renders the structural UI contract.

- **Django Host Ownership**:
  - URL routing in `demo.urls` and HTTP views in `demo.views`.
  - Data retrieval, startRow/endRow query slicing for infinite grids, and export serialization in `demo.export`.
  - Session state for product catalog reordering in `demo.showcases.tree`.
  - Global styling, CSS custom property tokens (`--cm-*`), and base layout templates in `demo/static/demo/demo.css` and `demo/templates/demo/base.html`.
- **GridViewSpec Ownership**:
  - Declarative layout compilation via `GridViewSpec`, `GridViewLayout`, and `GridViewArea`.
  - Typed block specifications: `GridViewTable`, `GridViewNav`, `GridViewActions`.
  - Data formatting rules: `DateTimeFormatter` and `CurrencyFormatter`.
  - Client-side runtime: AG Grid Community mounting, PageState synchronization, and drag-and-drop event contracts.

## PageState and client layout persistence

The host layout pairs with table settings without requiring dedicated server models or API endpoints.

> [!IMPORTANT]
> Invariant: Browser PageState for table column settings and host layout inspectors remains strictly client-side under `GridView.PageState.forRoot` in `localStorage` and never leaks into server models.

- On `/data-grid/`, `demo.views.ag_grid` renders a host-owned inspector alongside the AG Grid community table.
- Both components share state scoped to the spec root.
- `PageStateHooks` allow named presets to capture host inspector visibility and width alongside table column layouts:
  ```javascript
  const settings = window.GridView.byId.get('sales_grid_table')._colSettings;
  settings.setPageStateHooks({
    getPageState: () => ({ inspector: readInspectorState() }),
    applyPageState: ({ inspector }) => applyInspectorState(inspector),
  });
  ```

## Tree navigation and drag-and-drop contract

Interactive tree reordering in `demo.showcases.tree` demonstrates server-validated hierarchy changes.

> [!IMPORTANT]
> Invariant: Product tree drag-and-drop operations delegate persistence to the host via `GridView.registerDrop`, executing `demo.views.product_tree_move` and confirming moves only upon server HTTP 200 acceptance.

- `GridViewNav` defines `levels` with `draggable`, `droppable`, and `accept_drop_types`.
- The frontend registers the action using `window.GridView.registerDrop('demo.product_tree.move', handler)`.
- If `demo.views.product_tree_move` rejects an invalid parent or reordering, the handler returns `false` and the client tree remains unmodified.

## System topology

```
grid-view-spec-demo/
├── config/             # Django project settings, WSGI, ASGI, and root routing
├── demo/               # Showcase application
│   ├── showcases/      # Declarative GridViewSpec builders and mock datasets
│   │   ├── ag_grid.py          # Infinite scroll AG Grid with PageState
│   │   ├── formatters.py       # Explicit date/time and currency formatters
│   │   ├── tree.py             # Product tree with drag-and-drop levels
│   │   ├── simple_table.py     # Simple SSR HTML table with search & filters
│   │   └── collections.py      # Multi-row batch assignment
│   ├── templates/demo/ # Host templates, nav disclosures, and info views
│   ├── static/demo/    # Stylesheet (demo.css) and theme custom properties
│   ├── tests.py        # Route and spec contract unit tests
│   └── test_browser.py # Selenium Chrome browser interaction test suite
└── docs/               # Architecture, runbooks, and testing documentation
```
