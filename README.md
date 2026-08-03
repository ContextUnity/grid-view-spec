# grid-view-spec demo (v2)

An English, responsive Django host for **GridViewSpec v2**. It demonstrates the
contract boundary directly: the host owns rows, filters, JSON endpoints, and
export registration; GridViewSpec owns validated structure, renderers, and the
browser runtime.

## Features demonstrated

- `/simple/` — simple table, server pagination, client search/sort, settings gear
- `/data-grid/` — AG Grid with a Django JSON datasource
- `/filters/` — client/server filter boundary and HTMX fragment route
- `/analytics/` — KPI, ECharts, and current-slice PDF/XLSX exports
- `/workflows/` — resettable sample validation/edit boundary
- `/composition/` and `/integration/` — composition blocks, lifecycle, tokens, wire/docs links

## Run

```bash
cd projects/grid-view-spec-demo
uv sync
uv run python manage.py migrate grid_view_spec_django
uv run python manage.py runserver
```

Open http://127.0.0.1:8000/

- `/` — index with links
- `/simple/` — simple table
- `/data-grid/` — AG Grid
- `/filters/` — filter examples
- `/analytics/` — analytics + PDF/XLSX

Exports work through the mounted package routes and reuse the same page loader
with `ctx.request`; no demo user records or server-side preferences are stored.

## Development notes

- Edit `demo/data.py` for sample rows.
- Edit `demo/showcases/*.py` to change specs; each builder asserts `validate_spec(...).ok`.
- Loaders live in showcases and are reused by the HTML and export paths.
- The column-settings runtime persists only browser-local state in `localStorage`.

This demo follows the patterns from the main package docs (page-pattern, django integration).
