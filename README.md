# GridViewSpec demo

A responsive Django host for [GridViewSpec](https://github.com/alpiua/grid-view-spec) ([Documentation](https://alpiua.github.io/grid-view-spec/)).
It demonstrates the contract boundary directly: the host owns rows, filters,
JSON endpoints, and export registration; GridViewSpec owns validated structure,
renderers, and the browser runtime.

![GridViewSpec Simple Table in the dark theme](docs/assets/simple-table-dark.png)

## Run

```bash
git clone git@github.com:alpiua/grid-view-spec-demo.git
cd grid-view-spec-demo
uv sync --all-groups
make live
```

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
- `/example/` — complete analytics dashboard example
- `/workflows/` — resettable sample form and inline editing workflow
- `/composition/` — tabbed multi-area composition and asymmetric splits
- `/schema/` — wire JSON → validation → renderer → runtime example
- `/mcp/` — Model Context Protocol (MCP) server integration & tool references
- `/install/` — package installation for Django and Starlette

Exports work through the mounted package routes and reuse the same page loader
with `ctx.request`; no demo user records or server-side preferences are stored.

## Development notes

- Edit `demo/data.py` for sample rows.
- Edit `demo/showcases/*.py` to change specs; each builder asserts `validate_spec(...).ok`.
- Loaders live in showcases and are reused by the HTML and export paths.
- The column-settings runtime persists only browser-local state in `localStorage`.
- `/data-grid/` also demonstrates `GridView.PageState.forRoot(...)`: table state is automatic, while a host-owned inspector stores its open state and width under the same spec root. It does not create a Django model, session, or API endpoint.

This demo follows the [GridViewSpec documentation](https://alpiua.github.io/grid-view-spec/),
including the page-pattern and Django integration guides.
