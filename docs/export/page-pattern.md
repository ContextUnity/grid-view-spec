# Host app: page loader → HTML / PDF / XLSX

**grid-view-spec** owns rendering and export HTTP views. Your app owns **domain data** and should expose **one loader per screen** so HTML, PDF, and XLSX never diverge.

The steps below use Django. The loader and the builder read only a mapping of query parameters, so they are
the same in FastAPI and Starlette: there the page passes `request.query_params`, `GridView(app, guard=…)` opens
the routes, and the builder is registered before the application starts. See
[`demo/fastapi/app.py`](https://github.com/ContextUnity/grid-view-spec/blob/main/demo/fastapi/app.py).

## Responsibility split

| Layer | Host app | Package |
|-------|----------|---------|
| ORM / filters / rows | `load_*_page(query)` | — |
| `GridViewSpec` + rows | build in loader | types, validate, render |
| HTTP export routes | mount `grid_view_spec.backends.django.urls` (or explicit views) | views + registry |
| Builder registration | `AppConfig.ready()` | `register_pdf_export`, `register_xlsx_export` |
| Export links in spec | `GridViewExportAction` blocks | pipeline |
| AG Grid data API | host JSON endpoint | helpers in `grid_view_spec.backends.django.ag_grid` |

## Recommended module layout

```
myapp/dashboard/entities/
  page_data.py      # load_entity_page(query) -> EntityPageData
  export.py         # register_*_exports()
  views.py          # render HTML only
```

Register once in `apps.py`:

```python
def ready(self):
    from myapp.dashboard.entities.export import register_entity_exports
    register_entity_exports()
```

## Step 1 — Frozen page dataclass

```python
from collections.abc import Mapping
from dataclasses import dataclass

from grid_view_spec import GridViewSpec

@dataclass(frozen=True, slots=True)
class EntityListPage:
    spec: GridViewSpec
    rows: tuple[dict[str, object], ...]
    export_title: str

def load_entity_list_page(query: Mapping[str, str]) -> EntityListPage:
    rows, category = query_entities(query)
    spec = build_entity_list_spec(category)  # GridViewTable + filters in spec
    return EntityListPage(
        spec=spec,
        rows=tuple(rows),
        export_title=f"Entities — {category}",
    )
```

Parse the **query only in the loader**. Export and HTML both call `load_*_page(query)`. If the rows depend on
the user, pass the user too: a builder finds the request in `ctx.request`.

## Step 2 — HTML view

```python
def entities_list(request):
    page = load_entity_list_page(request.GET.dict())
    return render(request, "entities/list.html", {
        "spec": page.spec,
        "rows": page.rows,
    })
```

```django
{% load grid_view_spec %}
{% render_grid_view_spec spec rows %}
```

## Step 3 — Export builders

Builders receive `(host, ctx)` and return **`GridViewExportJob`**:

```python
from grid_view_spec.export.registry import (
    GridViewExportJob,
    register_pdf_export,
    register_xlsx_export,
)

def _entity_list_job(host, ctx):
    page = load_entity_list_page(ctx.query)
    return GridViewExportJob(
        spec=page.spec,
        rows=page.rows,
        table_id="entities_table",
    )

def register_entity_exports():
    register_pdf_export("entities_list", _entity_list_job)
    register_xlsx_export("entities_list", _entity_list_job)
```

Optional custom filenames:

```python
def pdf_filename(host, ctx, payload):
    return f"entities_{payload.spec.id}.pdf"

register_pdf_export("entities_list", _entity_list_job, filename_fn=pdf_filename)
```

## Step 4 — Export links in the spec

Prefer declarative actions on the page spec:

```python
from grid_view_spec.types.actions import GridViewExportAction, GridViewActions

GridViewActions(
    id="exports",
    items=(
        GridViewExportAction(
            id="xlsx",
            label="Excel",
            format="xlsx",
            target="entities_table",
            params={"builder": "entities_list"},
        ),
    ),
)
```

`format` is `pdf`, `xlsx`, or `csv`; `csv` has no bundled route and needs an `endpoint`.
Without a `builder` parameter the link uses `spec.id` as the key. `include_state=True`
(default) carries the current search and filter parameters into the link.

Or build URLs in Python:

```python
from grid_view_spec.backends.django.host import DjangoGridViewHost

href = DjangoGridViewHost(request).url_for(
    "export_xlsx", builder="entities_list", q=request.GET.get("q", "")
)
```

## Rows of an export

`GridViewExportJob.rows` takes one of these:

| Rows | What the package does |
|------|-----------------------|
| A list or tuple of all rows | Applies the search, column filters, and sort of the address |
| `QuerySource(queryset, columns, row)` on Django | The same in the database, then reads all rows that match |
| `RowPage(rows, total)` | Nothing: the project has done it, also the footer row |

```python
from grid_view_spec.backends.django.search import ColumnSource, QuerySource

def _entity_row(entity):
    return {"name": entity.name, "city": entity.city.name}

def _entity_list_job(host, ctx):
    rows = QuerySource(
        Entity.objects.select_related("city"),
        {"name": ColumnSource("name"), "city": ColumnSource("city__name")},
        _entity_row,
    )
    return GridViewExportJob(spec=entity_list_spec(), rows=rows, table_id="entities_table")
```

For a queryset with `values()`, `row=dict` is enough. [Querysets](../filtering/server.md#querysets) explains the
columns.

An export of a `QuerySource` holds at most 1,000,000 rows; a sheet of Excel holds 1,048,576. A larger one is
answered with status 400 before a row is read. `GRID_VIEW_SPEC_MAX_ROWS` in Django or
`GridViewHostConfig(max_rows=…)` sets another limit, and `None` switches it off. The rows are held in memory:
200,000 rows with ten columns take about 220 MiB, so a small server needs a lower limit. The limit does not hold
for a list, which your code has read already.

`RowPage` comes from `grid_view_spec.search`. With fewer rows than its `total` the export fails, because a file
with a part of the rows would look complete.

## AG Grid export

The export pipeline prints only tables with `backend="simple"`. For an AG Grid page, the builder
returns a spec with a simple table that reuses the same columns, and applies the filters of the grid itself:

```python
from dataclasses import replace

from grid_view_spec.backends.django.ag_grid import parse_infinite_params
from grid_view_spec.backends.django.search import QuerySource, select_queryset

def _stock_job(host, ctx):
    page = load_stock_page(ctx.request)
    plan = parse_infinite_params(ctx.request, STOCK_GRID).plan
    stock = select_queryset(Stock.objects.all(), plan, STOCK_SOURCES)
    export_table = replace(STOCK_GRID, backend="simple", datasource=None)
    return GridViewExportJob(
        spec=replace(page.spec, blocks=(export_table,)),
        rows=QuerySource(stock, STOCK_SOURCES, stock_row),
        table_id="stock",
    )
```

Without a simple table, XLSX export fails with `ExportTableNotFoundError` (HTTP 400 in the Django
view) and the PDF report cannot use the
table's columns. Replay filters from `ctx.request`: the AG Grid runtime adds its `filters` and
`sort` JSON to the export link, and `parse_infinite_params` reads them. The optional
`export_cols` parameter selects visible columns — see [AG Grid integration](../tables/ag-grid.md).

## Invariants

1. **Never put row data in URLs** — rebuild from ORM in the loader.
2. **One builder key per screen** — matches `?builder=` in export URLs.
3. **One loader** — HTML and export call the same `load_*_page`.
4. **Filter params in GET** — the loader reads the same `q` and filter ids for HTML and export; the pipeline applies `q`, `col_q`, and `export_cols`.

## Related

- [PDF export](pdf.md)
- [XLSX export](xlsx.md)
- [Getting started](../getting-started.md)
- [Host contract](../integration/host-contract.md)
