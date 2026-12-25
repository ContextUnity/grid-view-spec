---
title: GridViewSpec documentation
---

# GridViewSpec documentation

GridViewSpec is a typed specification for dashboard pages and a small browser runtime. Your
application keeps the queries, permissions, and endpoints. The spec declares the structure, and the
package renders it.

You write this:

```python
USD = CurrencyFormatter(currency="USD", locale="en-US", precision=0)

spec = GridViewSpec(
    id="sales",
    blocks=(
        GridViewKpi(
            id="totals",
            presentation="cards",
            items=(
                KpiSpec(
                    label="Revenue",
                    column_key="revenue",
                    aggregate="sum",
                    format="currency",
                    currency_formatter=USD,
                ),
                KpiSpec(label="Orders", column_key="orders", aggregate="sum"),
            ),
        ),
        GridViewCharts(
            id="chart",
            charts=(
                GridViewChart(
                    id="revenue",
                    type="bar",
                    x="category",
                    y=("revenue",),
                    data=rows,
                ),
            ),
        ),
        GridViewTable(id="table", rows=rows, columns=columns),
    ),
    layout=GridViewLayout(
        root=GridViewArea(id="root", blocks=("totals", "chart", "table")),
    ),
)
```

The package renders this:

![KPI cards, a bar chart, and a table rendered from the spec](assets/example-light.png#gh-light-mode-only)
![The same page in the dark theme](assets/example-dark.png#gh-dark-mode-only)

## What it is

**grid-view-spec** describes dashboard pages as a tree of blocks: tables, filters, KPIs, charts,
forms, actions, and layout areas. The Python package `grid_view_spec` validates specs, renders HTML, and
exposes export hooks. Host applications supply **rows and business logic**; the spec describes
**structure only**.

The PyPI distribution is **`grid-view-spec`**. The Python package imports as `grid_view_spec`.
See the live **[Interactive Demo Showcase](https://github.com/alpiua/grid-view-spec-demo)** to explore working multi-backend dashboards.

```bash
pip install "grid-view-spec[django]"
```

## What you build

```python
from grid_view_spec import GridViewSpec, validate_spec
from grid_view_spec.render import render_grid_view_spec

spec = GridViewSpec(id="orders", blocks=(...), layout=...)
assert validate_spec(spec).ok
html = render_grid_view_spec(spec, rows, host=host)
```

```django
{% load grid_view_spec %}
{% render_grid_view_spec page.spec page.rows %}
```

One loader boots the page: `{% grid_view_spec_assets part='js' force_core=True %}` → `GridView.bootScope()`.

![Layer model: rows + GridViewSpec → HTML](assets/layer-model.svg)

KPI and chart **numbers** come from Python `rows` or host-computed values, never from untrusted spec input.

## Backends

| Backend | Use when |
|---------|----------|
| **Django** | Templates, `GridPreference`, export views |
| **Jinja2 / Starlette / FastAPI** | Headless HTML hosts |
| **Wire / MCP** | JSON storage, IDE validation |

[Backends detail](concepts/backends.md)

## Optional extras

| Extra | Purpose |
|-------|---------|
| `[django]` | Django template tags, URL routes, ORM preference model |
| `[fastapi]` / `[starlette]` | ASGI page routes & helper middleware |
| `[mcp]` | `gridviewspec-mcp` CLI & AI assistant tools |
| `[pdf]` | WeasyPrint PDF export pipeline |
| `[xlsx]` | XlsxWriter Excel export pipeline |
| `[xlsx-all]` | XlsxWriter and openpyxl |
| `[static-charts]` | Matplotlib static chart rendering |

## Links

- [PyPI](https://pypi.org/project/grid-view-spec/)
- [GitHub](https://github.com/ContextUnity/grid-view-spec)
- [Changelog](changelog.md)
- [Architecture reference](maintainers/gridviewspec-architecture.md) (maintainers)
