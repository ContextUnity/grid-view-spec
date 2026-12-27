# GridViewSpec

[![PyPI](https://img.shields.io/pypi/v/grid-view-spec.svg?label=PyPI)](https://pypi.org/project/grid-view-spec/)
[![Python](https://img.shields.io/pypi/pyversions/grid-view-spec.svg)](https://pypi.org/project/grid-view-spec/)
[![CI](https://github.com/ContextUnity/grid-view-spec/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/ContextUnity/grid-view-spec/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](https://github.com/ContextUnity/grid-view-spec/blob/main/LICENSE)

**Describe a dashboard page as one typed Python object: tables, filters, KPIs, charts, forms, and exports.**

The package validates it, renders the HTML, and runs it in the browser. Your application keeps the queries,
permissions, and endpoints.

```bash
pip install "grid-view-spec[django]"   # Django
pip install "grid-view-spec[fastapi]"  # FastAPI
```

**[Quickstart](https://gridviewspec.contextunity.com/docs/getting-started/quickstart/)** · **[Documentation](https://gridviewspec.contextunity.com/docs/)** · **[Live demo](https://gridviewspec-demo.contextunity.com/)** ·
**[Changelog](https://github.com/ContextUnity/grid-view-spec/blob/main/CHANGELOG.md)**

## Write the structure, get the page

Three blocks and one layout area. Totals and chart values come from the rows you pass in.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/ContextUnity/grid-view-spec/main/docs/assets/example-dark.png">
  <img alt="Revenue total, bar chart, and table rendered from the spec" src="https://raw.githubusercontent.com/ContextUnity/grid-view-spec/main/docs/assets/example-light.png">
</picture>

```python
# sales.py
from grid_view_spec import GridViewSpec
from grid_view_spec.types import (
    CurrencyFormatter,
    GridViewArea,
    GridViewChart,
    GridViewCharts,
    GridViewColumn,
    GridViewKpi,
    GridViewLayout,
    GridViewTable,
    KpiSpec,
)

USD = CurrencyFormatter(currency="USD", locale="en-US", precision=0)

rows = [
    {"category": "Tents", "revenue": 48200},
    {"category": "Backpacks", "revenue": 31750},
]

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
            ),
        ),
        GridViewCharts(
            id="chart",
            charts=(
                GridViewChart(id="revenue", type="bar", x="category", y=("revenue",), data=rows),
            ),
        ),
        GridViewTable(
            id="table",
            rows=rows,
            columns=(
                GridViewColumn(id="category", label="Category", field="category"),
                GridViewColumn(
                    id="revenue",
                    label="Revenue",
                    field="revenue",
                    type="currency",
                    currency_formatter=USD,
                ),
            ),
        ),
    ),
    layout=GridViewLayout(
        root=GridViewArea(id="root", blocks=("totals", "chart", "table")),
    ),
)
```

## Structure in the spec, data in your application

| Your application owns the data and the rules | GridViewSpec owns the page and its behaviour |
|---|---|
| **Rows:** plain dicts from any query or service | **Blocks:** tables, toolbars, KPIs, charts, forms, tabs, overlays |
| **Access:** who sees a page and what they may change | **Layout:** a tree of areas, from a stack to split views and modals |
| **Endpoints:** filtering, paging, and saving edits | **Browser runtime:** search, sorting, column settings, inline editing |
| **Numbers:** KPI and chart values come from your queries | **Theme:** light and dark CSS tokens that you can override |

[Data vs spec →](https://gridviewspec.contextunity.com/docs/concepts/data-vs-spec/)

## Everything a data page needs

<table>
<tr>
<td width="33%" valign="top">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/ContextUnity/grid-view-spec/main/website/static/landing/tabs-dark.webp">
  <img alt="Tabs" src="https://raw.githubusercontent.com/ContextUnity/grid-view-spec/main/website/static/landing/tabs-light.webp">
</picture>

**Tabs**

Put any blocks in a tab, show a counter on it, and link straight to the open tab.

</td>
<td width="33%" valign="top">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/ContextUnity/grid-view-spec/main/website/static/landing/split-dark.webp">
  <img alt="Split layout" src="https://raw.githubusercontent.com/ContextUnity/grid-view-spec/main/website/static/landing/split-light.webp">
</picture>

**Split layout**

Place areas side by side. On a narrow screen they stack in one column.

</td>
<td width="33%" valign="top">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/ContextUnity/grid-view-spec/main/website/static/landing/tree-dark.webp">
  <img alt="Tree navigation" src="https://raw.githubusercontent.com/ContextUnity/grid-view-spec/main/website/static/landing/tree-light.webp">
</picture>

**Tree navigation**

A collapsible tree with counters. Your server decides whether a dragged item may move.

</td>
</tr>
</table>

[Tabs and overlays →](https://gridviewspec.contextunity.com/docs/blocks/overlays-tabs/) · [Layout →](https://gridviewspec.contextunity.com/docs/spec/layout/) · [Navigation →](https://gridviewspec.contextunity.com/docs/blocks/header-nav/)

- **[KPIs and charts](https://gridviewspec.contextunity.com/docs/visualization/kpi-charts/):** metric cards and strips, with bar, line, area, pie,
  donut, and scatter charts drawn by ECharts.
- **[Headers](https://gridviewspec.contextunity.com/docs/blocks/header-nav/) and [toolbars](https://gridviewspec.contextunity.com/docs/blocks/toolbar-filters-actions/):** titles with
  breadcrumbs and badges, section links, search, filters, and action buttons.
- **[Forms](https://gridviewspec.contextunity.com/docs/blocks/forms/):** declared fields with validation, on the page or in a drawer or modal.
- **[Cards and galleries](https://gridviewspec.contextunity.com/docs/visualization/cards-gallery/):** card grids, grouped cards, image galleries with
  a lightbox, callouts, and [your own templates](https://gridviewspec.contextunity.com/docs/blocks/template-content/).

[Block catalog →](https://gridviewspec.contextunity.com/docs/blocks/)

## Two table engines, one column definition

Change `backend` on the table and keep the same columns, renderers, and editors.

| `backend` | Use it for |
|---|---|
| `"simple"` | Server-rendered HTML for up to a few thousand rows. It needs no extra grid library. |
| `"ag_grid"` | Large tables. AG Grid loads rows from your endpoint while the user scrolls. |

[Tables overview →](https://gridviewspec.contextunity.com/docs/tables/)

## Search, filter, arrange, edit, export

### One field that understands conditions

`category:tents+price:>300` finds tents that cost more than 300.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/ContextUnity/grid-view-spec/main/website/static/landing/search-dark.webp">
  <img alt="Smart search with a column condition" src="https://raw.githubusercontent.com/ContextUnity/grid-view-spec/main/website/static/landing/search-light.webp">
</picture>

| Search | Finds |
|---|---|
| `tent,rope` | either word |
| `tent+dome` | both words |
| `-returned` | rows without the word |
| `>100`, `<=20`, `10..20` | numbers by comparison or range |
| `^north`, `bag$` | values that start or end with the text |

[Search syntax →](https://gridviewspec.contextunity.com/docs/filtering/semantics/)

### Filters that show what is left

Every option carries the number of rows it would match, counted with the other filters applied. On the server,
the same search syntax runs as a Django query.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/ContextUnity/grid-view-spec/main/website/static/landing/filters-dark.webp">
  <img alt="Faceted filter with a row count beside every option" src="https://raw.githubusercontent.com/ContextUnity/grid-view-spec/main/website/static/landing/filters-light.webp">
</picture>

[Facets →](https://gridviewspec.contextunity.com/docs/filtering/facets/) · [Server filtering →](https://gridviewspec.contextunity.com/docs/filtering/server/)

### Each user arranges their own table

Drag columns, hide them one by one or in groups, pin them to an edge, and save layouts under a name.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/ContextUnity/grid-view-spec/main/website/static/landing/set-dark.webp">
  <img alt="Column settings window with order, visibility, and pinning" src="https://raw.githubusercontent.com/ContextUnity/grid-view-spec/main/website/static/landing/set-light.webp">
</picture>

[Column settings →](https://gridviewspec.contextunity.com/docs/tables/settings/) · [Saved preferences →](https://gridviewspec.contextunity.com/docs/persistence/preferences/)

### Edit in the table, check on the server

Mark a column as editable and point the table at one endpoint. There are five editors: text, number, select,
checkbox, and date. When your server rejects a change, the old value returns and the user sees your message.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/ContextUnity/grid-view-spec/main/website/static/landing/edit-dark.webp">
  <img alt="Inline editing in a table" src="https://raw.githubusercontent.com/ContextUnity/grid-view-spec/main/website/static/landing/edit-light.webp">
</picture>

[Inline editing →](https://gridviewspec.contextunity.com/docs/tables/editing/)

### PDF and Excel from the same page data

Register one function per page. It returns the spec and rows the page already uses, and the search and visible
columns carry over to the file.

[Export pattern →](https://gridviewspec.contextunity.com/docs/export/page-pattern/) · [PDF →](https://gridviewspec.contextunity.com/docs/export/pdf/) · [XLSX →](https://gridviewspec.contextunity.com/docs/export/xlsx/)

## Notes, notifications, and confirmations in one style

They use the colors of your theme and work in light and dark mode.

<table>
<tr>
<td width="33%" valign="top">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/ContextUnity/grid-view-spec/main/website/static/landing/tones-dark.webp">
  <img alt="Callouts and banners" src="https://raw.githubusercontent.com/ContextUnity/grid-view-spec/main/website/static/landing/tones-light.webp">
</picture>

**Callouts and banners**

Info, success, warning, and danger notes inside the page.

</td>
<td width="33%" valign="top">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/ContextUnity/grid-view-spec/main/website/static/landing/toast-dark.webp">
  <img alt="Notifications" src="https://raw.githubusercontent.com/ContextUnity/grid-view-spec/main/website/static/landing/toast-light.webp">
</picture>

**Notifications**

Short messages from JavaScript or from the server with an HTMX response header.

</td>
<td width="33%" valign="top">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/ContextUnity/grid-view-spec/main/website/static/landing/dialog-dark.webp">
  <img alt="Confirmations" src="https://raw.githubusercontent.com/ContextUnity/grid-view-spec/main/website/static/landing/dialog-light.webp">
</picture>

**Confirmations**

HTMX `hx-confirm` questions open in a styled dialog.

</td>
</tr>
</table>

[Callouts →](https://gridviewspec.contextunity.com/docs/blocks/content-callout/) · [Notifications →](https://gridviewspec.contextunity.com/docs/blocks/dialogs-notifications/#toast-notifications) · [Dialogs →](https://gridviewspec.contextunity.com/docs/blocks/dialogs-notifications/#confirmation-dialogs)

## The same spec in every framework

The core needs Python 3.11 or newer and two small packages, Jinja2 and pyuca.

### Django

Add `"grid_view_spec.backends.django"` to `INSTALLED_APPS`, include `grid_view_spec.backends.django.urls` in your
URLs, and run `python manage.py migrate`. Then pass the spec to a template:

```python
# views.py
from django.shortcuts import render

from sales import rows, spec


def sales_page(request):
    return render(request, "sales.html", {"spec": spec, "rows": rows})
```

```django
{# sales.html #}
{% load grid_view_spec %}
<!DOCTYPE html>
<html lang="en">
<head>{% grid_view_spec_assets part='css' %}</head>
<body>
  {% render_grid_view_spec spec rows %}
  {% grid_view_spec_assets part='js' force_core=True %}
</body>
</html>
```

[Django integration →](https://gridviewspec.contextunity.com/docs/integration/django/)

### FastAPI and Starlette

```python
# main.py
from fastapi import FastAPI, Request
from grid_view_spec.backends.fastapi import GridView

from sales import rows, spec

app = FastAPI()
grid = GridView(app)  # serves the CSS and JavaScript


@app.get("/sales")
async def sales(request: Request):
    return grid.page(request, spec=spec, rows=rows)
```

[Compare backends →](https://gridviewspec.contextunity.com/docs/concepts/backends/)

### Optional extras

| Extra | Adds |
|---|---|
| `django` | Template tags, saved preferences, and export views |
| `fastapi`, `starlette` | Page routes and static files |
| `pdf`, `static-charts` | PDF export with WeasyPrint, and charts inside the PDF |
| `xlsx`, `xlsx-all` | Excel export with XlsxWriter, or with XlsxWriter and openpyxl |

Combine them in one command: `pip install "grid-view-spec[django,pdf,xlsx]"`.

## Pages that an agent can write and your code can check

A spec is also JSON with a published schema, so a model can propose a page without running code.

- **[MCP server](https://gridviewspec.contextunity.com/docs/tools/mcp-server/):** seven tools for coding agents, from the block catalog and schema to
  validation and patches. The package contains the server: set the command to `gridviewspec-mcp`.
- **[Safety](https://gridviewspec.contextunity.com/docs/spec/validation/):** raw HTML, extra scripts, and save addresses on other sites are refused
  in JSON specs unless you allow them.
- **[Context file](https://gridviewspec.contextunity.com/docs/tools/context/):** the main documentation pages as a single Markdown file for a model.
- **[JSON Schema](https://gridviewspec.contextunity.com/docs/reference/json-schema/):** check a spec in an editor, in CI, or in another language.

```python
from grid_view_spec.validate import spec_from_wire

result = spec_from_wire(data)  # decodes, normalizes, and validates JSON
if not result.ok:
    print([(d.code, d.path, d.message) for d in result.diagnostics])
```

## Demo and development

The [live demo](https://gridviewspec-demo.contextunity.com/) shows every component with its Python source. Run it from this repository:

```bash
git clone https://github.com/ContextUnity/grid-view-spec.git
cd grid-view-spec/demo
make live
```

`./scripts/ci-gate.sh` runs on commit: linters, types, package and demo tests, and frontend conformance. `.githooks/pre-push` adds the browser tests, the build checks and the site check. Enable both with `git config core.hooksPath .githooks`.

## License

[MIT](https://github.com/ContextUnity/grid-view-spec/blob/main/LICENSE)
