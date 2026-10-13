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
`grid-view-spec` from `../grid-view-spec` and requires version `2.1.1` or newer.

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
- `/formatters/` — explicit date/time locales and timezones, per-row currency formatting, and Simple Table server rendering
- `/data-grid/` — AG Grid with a Django JSON datasource, locale-aware dates and escaped invalid-value fallback, browser-local PageState, and named presets that restore host inspector state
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
session cookie. Its `GridViewNav` declares `extra.drop_action` and per-level
drag/drop rules. The host registers that named action with
`GridView.registerDrop`; the handler sends the move to Django and returns
`true` only after the server accepts it. The package leaves the tree unchanged
when the handler rejects the move. No database migration is needed for this
example. See the package's `docs/blocks/header-nav.md` for the integration
contract.

Exports work through the mounted package routes and reuse the same page loader
with `ctx.request`. Collections assignments change shared in-memory sample rows only;
they reset when the demo process restarts. No user records or durable preferences are stored.

## Development notes

- Edit `demo/data.py` for sample rows.
- Edit `demo/showcases/*.py` to change specs; each builder asserts `validate_spec(...).ok`.
- Loaders live in showcases and are reused by the HTML and export paths.
- The column-settings runtime persists only browser-local state in `localStorage`.
- `/data-grid/` demonstrates `GridView.PageState.forRoot(...)` and `PageStateHooks`: table and inspector state stay browser-local, while named view presets can also capture and restore the host inspector's open state and width. This does not create a Django model, session, or API endpoint.

This demo follows the [GridViewSpec documentation](https://alpiua.github.io/grid-view-spec/),
including the page-pattern and Django integration guides.
