# GridViewSpec demo

A responsive Django host for [GridViewSpec](https://github.com/ContextUnity/grid-view-spec) ([Documentation](https://gridviewspec.contextunity.com/docs/)).
It demonstrates the contract boundary directly: the host owns rows, filters,
JSON endpoints, and export registration; GridViewSpec owns validated structure,
renderers, and the browser runtime.

![GridViewSpec Simple Table in the dark theme](docs/assets/simple-table-dark.png)

## Run

```bash
git clone https://github.com/ContextUnity/grid-view-spec.git
cd grid-view-spec/demo
uv sync --all-groups
make live
```

The `make` targets run the demo against the package source in the parent directory. `make deploy` uses the
`grid-view-spec` release locked in `uv.lock`.

Open http://127.0.0.1:8383/

`make live` runs Django system checks and starts the server on port `8383`.
The demo has no database-backed sample data, so no migration command is needed.

Debug mode is on only with `DEMO_DEBUG=1`; `make live` sets it. The first run creates the cookie
signing key in `.secret_key`.

`make deploy HOST=user@server` collects the static files, copies the project, and restarts
the service.

## FastAPI example

`fastapi/app.py` is a separate application in one file: an orders page with search, a filter, a chart,
editing, Excel export, and saved views in SQLite. It is not deployed. Run it from the repository root:

```bash
uv run demo/fastapi/app.py  # http://127.0.0.1:8384/
```

## Verification

```bash
make build  # Django system checks
make test   # Django routes and spec contracts
make test TESTS=demo.test_browser  # browser interactions
```

## Pages

Every page reads one deterministic sample dataset (`demo/data.py`): a fictional
outdoor-gear wholesaler with 2,400 orders, 36 products, and 22 customers.

- `/` — overview: a spec builder's source next to its live output
- `/example/` — sales dashboard: filters with facet counts drive KPI cards, four charts, and a paginated order list; PDF/XLSX export of the filtered slice
- `/data-grid/` — orders grid on AG Grid: infinite datasource over all orders, server-side sort, set filters, smart search, export, browser-local PageState with named presets
- `/simple/` — server-rendered product table: smart search, filters, pagination, column settings, export
- `/filters/` — faceted filters: option counts recomputed on the server, HTMX fragment swaps
- `/workflows/` — inline status editing with host-validated transitions and rollback on rejection
- `/editing/` — every inline editor type (text, number, select, checkbox, date) on the HTML table and AG Grid, saved through one endpoint
- `/products/` — master–detail: product table with a host-rendered detail panel
- `/product-tree/` — tree navigation with drag-and-drop moves accepted or rejected by the server
- `/collections/` — batch assignment: multi-row selection, row drag onto collections, confirm and toasts
- `/composition/` — tabs and split layouts declared as one layout tree
- `/formatters/` — per-column date/time locales, timezones, and currencies
- `/elements/<slug>/` — component catalog: live preview, Python spec, wire JSON, and ownership for each block type
- `/schema/` — wire JSON playground: edit a document, validate it, and render it
- `/mcp/` — MCP server tools and client configuration
- `/install/` — installation for Django and Starlette (`/integration/` redirects here)

State that visitors change (workflow statuses, tree moves, collection assignments)
lives in a signed session cookie; each page has a reset link. No database rows are written.

## Development notes

- Edit `demo/data.py` for sample rows; all showcases share it.
- `demo/nav.py` declares the sidebar; `demo/templates/demo/info.html` is the shared showcase page.
- `demo/static/demo/demo.css` holds the host colour tokens (`--cm-*`) and shared components; page styles live in `demo/static/demo/pages/`.
- Edit `demo/showcases/*.py` to change specs; each builder asserts `validate_spec(...).ok`.
- Loaders live in showcases and are reused by the HTML and export paths.
- The column-settings runtime persists only browser-local state in `localStorage`.
- `/data-grid/` demonstrates `GridView.PageState.forRoot(...)` and `PageStateHooks`: table and inspector state stay browser-local, while named view presets can also capture and restore the host inspector's open state and width. This does not create a Django model, session, or API endpoint.

This demo follows the [GridViewSpec documentation](https://gridviewspec.contextunity.com/docs/),
including the page-pattern and Django integration guides.

## Documentation

Repository-specific architecture, runbooks, and testing documentation live in the [`docs/`](docs/README.md) directory:

- [Host Architecture & Boundaries](docs/architecture/README.md)
- [Development & Local Operations](docs/runbooks/development.md)
- [Testing & Verification Strategy](docs/testing/README.md)
- [Design Audit Plans & Proposals](docs/plans/README.md)
