# GridViewSpec demo

A responsive Django host for [GridViewSpec](https://github.com/alpiua/grid-view-spec) ([Documentation](https://alpiua.github.io/grid-view-spec/)).
It demonstrates the contract boundary directly: the host owns rows, filters,
JSON endpoints, and export registration; GridViewSpec owns validated structure,
renderers, and the browser runtime.

![GridViewSpec Simple Table in the dark theme](docs/assets/simple-table-dark.png)

## Run

```bash
git clone https://github.com/alpiua/grid-view-spec.git
git clone https://github.com/alpiua/grid-view-spec-demo.git
cd grid-view-spec-demo
uv sync --all-groups
make live
```

Keep the package checkout beside the demo checkout: `pyproject.toml` resolves
`grid-view-spec` from `../grid-view-spec` and requires version `2.1.0` or newer.

Open http://127.0.0.1:8383/

`make live` runs Django system checks and starts the server on port `8383`.
The demo has no database-backed sample data, so no migration command is needed.

## Verification

```bash
make build  # Django system checks
make test   # Django routes and spec contracts
uv run python manage.py test demo.test_browser  # browser interactions
```

## Pages

- `/` — overview and quick start
- `/elements/<slug>/` — individual component documentation and live examples
- `/simple/` — Simple Table: pagination, search, filters, export, settings
- `/data-grid/` — AG Grid with a Django JSON datasource, infinite scrolling, and browser-local PageState for both table and host layout
- `/filters/` — server-recomputed facets, single-select, and debounced multiselect filters
- `/collections/` — AG Grid multi-row selection and drag-and-drop batch assignment
- `/example/` — complete analytics dashboard example
- `/workflows/` — inline cell/row editing with validated commit endpoints
- `/composition/` — tabbed multi-area composition and asymmetric splits
- `/products/` — product catalog with filters and adjacent row details
- `/product-tree/` — product navigation tree with drag-and-drop category moves and adjacent details
- `/schema/` — wire JSON → validation → renderer → runtime example
- `/mcp/` — Model Context Protocol (MCP) server integration & tool references
- `/install/` — package installation for Django and Starlette
- `/integration/` — redirect to the `/install/` host integration guide

The product tree stores its category assignments and order in a signed browser
session cookie. The package emits `cm:nav-item-drop`; the Django host validates
and saves each move. No database migration is needed for this example.

Exports work through the mounted package routes and reuse the same page loader
with `ctx.request`. Collections assignments change shared in-memory sample rows only;
they reset when the demo process restarts. No user records or durable preferences are stored.

## Development notes

- Edit `demo/data.py` for sample rows.
- Edit `demo/showcases/*.py` to change specs; each builder asserts `validate_spec(...).ok`.
- Loaders live in showcases and are reused by the HTML and export paths.
- The column-settings runtime persists only browser-local state in `localStorage`.
- `/data-grid/` also demonstrates `GridView.PageState.forRoot(...)`: table state is automatic, while a host-owned inspector stores its open state and width under the same spec root. It does not create a Django model, session, or API endpoint.

This demo follows the [GridViewSpec documentation](https://alpiua.github.io/grid-view-spec/),
including the page-pattern and Django integration guides.
