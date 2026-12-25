# Getting started

Minimal **GridViewSpec** page on Django (same spec API works with Jinja2/Starlette — [Backends](concepts/backends.md)).

## Install

```bash
pip install "grid-view-spec[django]"
```

## Django setup

```python
INSTALLED_APPS = ["grid_view_spec.backends.django"]
```

```bash
python manage.py migrate grid_view_spec_django
```

Mount routes — [Django integration](integration/django.md):

```python
from django.urls import include, path

urlpatterns = [
    path("", include("grid_view_spec.backends.django.urls")),
]
```

## Page assets

```django
{% load grid_view_spec %}
<head>{% grid_view_spec_assets part='css' %}</head>
<body>
  {% block content %}{% endblock %}
  {% grid_view_spec_assets part='js' force_core=True %}
</body>
```

Put the JavaScript tag after the page content. The tag adds the ECharts and charts bundles when a
spec rendered above it contains `GridViewCharts`, and the AG Grid bundles when it contains a
`backend="ag_grid"` table — [AG-Grid](tables/ag-grid.md). The template context needs `request`
(Django's `request` context processor).

## First spec page

**1. View**

```python
from django.shortcuts import render
from grid_view_spec import GridViewSpec, validate_spec
from grid_view_spec.types import (
    CurrencyFormatter,
    GridViewArea,
    GridViewColumn,
    GridViewConfig,
    GridViewLayout,
    GridViewTable,
)

def orders_list(request):
    rows = [{"name": "Ada", "amount": 120}, {"name": "Bob", "amount": 85}]
    spec = GridViewSpec(
        id="orders",
        config=GridViewConfig(currency_formatter=CurrencyFormatter(currency="USD", locale="en-US")),
        blocks=(
            GridViewTable(
                id="orders_table",
                backend="simple",
                columns=(
                    GridViewColumn(id="name", label="Customer", field="name"),
                    GridViewColumn(id="amount", label="Amount", field="amount", type="currency"),
                ),
            ),
        ),
        layout=GridViewLayout(root=GridViewArea(id="root", blocks=("orders_table",))),
    )
    result = validate_spec(spec)
    assert result.ok, [d.message for d in result.diagnostics]
    return render(request, "orders.html", {"spec": spec, "rows": rows})
```

`GridViewConfig.currency_formatter` is the default for every currency column and KPI item that sets
no formatter of its own. A bare `CurrencyFormatter()` formats Ukrainian hryvnia (`UAH`, `uk-UA`).

**2. Template**

```django
{% extends "base.html" %}
{% load grid_view_spec %}
{% block content %}{% render_grid_view_spec spec rows %}{% endblock %}
```

Client sort, search, and column settings run via `gridviewspec.min.js` (`GridView.bootScope`).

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

## Next steps

- [Spec contract](spec/index.md)
- [Composer checklist](blocks/composer.md)
- [Page export pattern](export/page-pattern.md)
- [Architecture reference](maintainers/gridviewspec-architecture.md)
