# Getting started

One spec, then the page in Django or in FastAPI. Both give the same orders page. For the differences
see [Hosts compared](concepts/backends.md#hosts-compared).

## The spec

```python
# orders.py
from grid_view_spec import GridViewSpec, validate_spec
from grid_view_spec.types import (
    CurrencyFormatter,
    GridViewArea,
    GridViewColumn,
    GridViewConfig,
    GridViewLayout,
    GridViewTable,
)

SPEC = GridViewSpec(
    id="orders",
    config=GridViewConfig(currency_formatter=CurrencyFormatter(currency="USD", locale="en-US")),
    blocks=(
        GridViewTable(
            id="orders_table",
            columns=(
                GridViewColumn(id="name", label="Customer", sortable=True),
                GridViewColumn(id="amount", label="Amount", type="currency", sortable=True),
            ),
        ),
    ),
    layout=GridViewLayout(root=GridViewArea(id="root", blocks=("orders_table",))),
)
result = validate_spec(SPEC)
assert result.ok, [item.message for item in result.diagnostics]


def load_orders():
    return [{"name": "Ada", "amount": 120}, {"name": "Bob", "amount": 85}]  # your query
```

`GridViewConfig.currency_formatter` is the default for every currency column and KPI item that sets
no formatter of its own. A bare `CurrencyFormatter()` formats Ukrainian hryvnia (`UAH`, `uk-UA`).

## Django

```bash
pip install "grid-view-spec[django]"
```

Put `orders.py`, `views.py`, and `urls.py` in the project folder, beside `settings.py`. Add these lines at
the end of the settings:

```python
# settings.py
INSTALLED_APPS += ["grid_view_spec.backends.django"]
TEMPLATES[0]["DIRS"] = [BASE_DIR / "templates"]  # the folder beside manage.py
```

```python
# urls.py
from django.urls import include, path

from .views import orders

urlpatterns = [
    path("orders/", orders),
    path("", include("grid_view_spec.backends.django.urls")),  # saved views, export
]
```

```python
# views.py
from django.shortcuts import render

from .orders import SPEC, load_orders


def orders(request):
    return render(request, "orders.html", {"spec": SPEC, "rows": load_orders()})
```

```django
{# templates/orders.html #}
{% load grid_view_spec %}
<!doctype html>
<html lang="en">
<head><title>Orders</title>{% grid_view_spec_assets part='css' %}</head>
<body>
  {% render_grid_view_spec spec rows %}
  {% grid_view_spec_assets part='js' force_core=True %}
</body>
</html>
```

```bash
python manage.py migrate grid_view_spec_django
python manage.py runserver  # http://127.0.0.1:8000/orders/
```

Put the JavaScript tag after the page content: it adds the chart and AG Grid bundles only when a spec
rendered above it needs them. The template context needs `request` (Django's `request` context
processor). More: [Django integration](integration/django.md).

## FastAPI

```bash
pip install "grid-view-spec[fastapi]" uvicorn
```

```python
# main.py
from fastapi import FastAPI, Request
from grid_view_spec.backends.fastapi import GridView

from orders import SPEC, load_orders

app = FastAPI()
grid = GridView(app)


@app.get("/orders/")
def orders(request: Request):
    return grid.page(request, spec=SPEC, rows=load_orders(), title="Orders")
```

```bash
uvicorn main:app  # http://127.0.0.1:8000/orders/
```

`GridView(app)` serves the CSS and JavaScript itself, and `grid.page` adds the bundles that the spec
needs. Starlette uses the same class from `grid_view_spec.backends.starlette`. More:
[Starlette and FastAPI](integration/host-contract.md#render-backends).

[`demo/fastapi/app.py`](https://github.com/ContextUnity/grid-view-spec/blob/main/demo/fastapi/app.py)
is a complete application in one file: search, a filter, a chart, editing, Excel export, and saved
views in SQLite. In a clone of the repository run `uv run demo/fastapi/app.py`.

## Validate

`validate_spec` never raises. It returns a `GridViewResult` with `ok` and `diagnostics`; see
[Validation and wire format](spec/validation.md).

IDE: [MCP server](tools/mcp-server.md) → `gridview_validate`.

## Imports

| Need | Import |
|------|--------|
| Spec | `from grid_view_spec import GridViewSpec` |
| Render | `from grid_view_spec.render import render_grid_view_spec` |
| Blocks and columns | `from grid_view_spec.types import GridViewTable, GridViewColumn, …` |
| Validate, wire | `from grid_view_spec import validate_spec, spec_to_wire, spec_from_wire` |
| Django host | `from grid_view_spec.backends.django.host import DjangoGridViewHost` |
| FastAPI or Starlette host | `from grid_view_spec.backends.fastapi import GridView` |

## Next steps

- [Spec contract](spec/index.md)
- [Composer checklist](blocks/composer.md)
- [Page export pattern](export/page-pattern.md)
- [Architecture reference](maintainers/gridviewspec-architecture.md)
