# Interactive Demo Showcase

Open the live demo at **[gridviewspec-demo.contextunity.com](https://gridviewspec-demo.contextunity.com/)**. Its source is at **[github.com/alpiua/grid-view-spec-demo](https://github.com/alpiua/grid-view-spec-demo)**.

It demonstrates the contract boundary between host applications and GridViewSpec:
the host owns rows, database queries, business endpoints, and export handlers; GridViewSpec owns declarative specification validation, HTML/JSON rendering, and the client runtime.

---

## Quick Start

Run the demo locally with `uv`:

```bash
git clone https://github.com/ContextUnity/grid-view-spec.git
git clone https://github.com/alpiua/grid-view-spec-demo.git
cd grid-view-spec-demo
uv sync --all-groups
make live-local
```

`make live-local` runs the demo against the `../grid-view-spec` checkout, so keep both checkouts as siblings.
`make live` uses the `grid-view-spec` release locked in the demo's `uv.lock` instead.

Open **`http://127.0.0.1:8383/`** in your browser.

> [!NOTE]
> The sample data is generated in memory from a fixed seed (`demo/data.py`): 2,400 orders, 36 products, and
> 22 customers of a fictional outdoor-gear wholesaler. The demo needs no migration.

---

## Showcase Pages

| Path | Showcase | What it demonstrates |
| :--- | :--- | :--- |
| `/` | **Overview** | A spec builder's source next to its live output |
| `/install/` | **Install** | Copy-ready setup for Django and Starlette hosts |
| `/example/` | **Sales dashboard** | Facet filters that drive KPI cards, four charts, and a paginated order list; PDF and XLSX export of the filtered slice |
| `/data-grid/` | **Orders grid** | AG Grid with an infinite datasource, server-side sort, set filters, smart search, export, and browser-local `PageState` |
| `/simple/` | **Product table** | Server-rendered table with smart search, filters, pagination, column settings, and export |
| `/filters/` | **Faceted filters** | Option counts recomputed on the server and HTMX swaps of the spec |
| `/workflows/` | **Inline editing** | Status editing with transitions that the host validates, and rollback on rejection |
| `/editing/` | **Editor types** | Text, number, select, checkbox, and date editors on the HTML table and AG Grid |
| `/products/` | **Master–detail** | Product table with a host-rendered detail panel |
| `/product-tree/` | **Tree navigation** | Drag-and-drop moves that the server accepts or rejects |
| `/collections/` | **Batch assignment** | Multi-row selection, row drag onto collections, confirmation, and toasts |
| `/composition/` | **Tabs & split layouts** | Tab panes and split rows declared as one layout tree |
| `/formatters/` | **Dates & currencies** | Per-column locales, time zones, and currencies |
| `/elements/<slug>/` | **Component catalog** | Live preview, Python spec, and wire JSON for each component; start at `/elements/tables/` |
| `/schema/` | **Wire JSON renderer** | Edit a wire document, read its diagnostics, and render it |
| `/mcp/` | **MCP server** | Tool list, a sample `gridview_validate` answer, and client configuration |

`/integration/` redirects to `/install/`. The remaining routes return rows, fragments, or edit results for these
pages.

The inline editing pages use table editing, not `GridViewForm`. Form submissions need a host request handler, as
described in [Forms](blocks/forms.md).

Status edits, tree moves, and collection assignments are stored in a signed cookie of the visitor's browser. Each
of these pages has a reset link. The demo writes no database rows.

---

## Patterns to look for

### Browser-local page state

`/data-grid/` uses `GridView.PageState.forRoot(...)`. The table layout and the open state of a host-owned inspector
persist in `localStorage` under the spec root, and a named view preset captures both. This needs no model, session,
or API endpoint. See [Browser page state](persistence/page-state.md).

### Two table backends

- **`backend="simple"`**: server-rendered HTML table enhanced by the core bundle (`/simple/`).
- **`backend="ag_grid"`**: AG Grid Community with an infinite datasource (`/data-grid/`).

`/editing/` uses one save endpoint for both. See [Tables overview](tables/index.md).

### Narrow viewports

`split` areas stack into one column at `768px` and below. Toolbars move filters into a panel and secondary
actions into a menu.
