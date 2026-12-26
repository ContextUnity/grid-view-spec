# Faceted filtering

Faceted filters recompute each filter's available options and row counts against the
**currently filtered** table. A facet narrows every other facet, but you can still broaden
a multiselect facet you just changed (exclude-own semantics). Counts stay in sync with
search and every other active filter.

```mermaid
flowchart LR
  REQ[GET page / filter-dictionary] --> SRC[FacetSource registry]
  SRC --> EXC[apply_filters ctx, exclude]
  EXC -->|all facets + search except own| DATA[(rows / queryset)]
  DATA --> COUNT[count distinct values]
  COUNT --> OPTS[options + count + disabled]
  OPTS --> RENDER[filter bar / AG-Grid set filter]
```

## When to use

| Surface | Mechanism | Trigger |
|---------|----------|---------|
| `GridViewFilters` bar or drawer | `facets=True` + server refresh | Filter or search change re-renders the spec, or only the filter controls |
| AG-Grid column set filter | `FacetSource` registry + `/grid/filter-dictionary/` | SmartFilter opens / types — fetches JSON `{values:[{value,count}]}` |

Both share one counting core. The dictionary endpoint reads the `FacetSource` registry; the filter bar
handler calls the core directly. Only facetable filter types are counted: `select`, `multiselect`, `set`.

## Exclude-own semantics

`apply_filters(exclude)` must return the row subset (or queryset) filtered by **every active
facet + search except `exclude`**. The host already owns that filtering logic — the package
only counts and rebuilds options.

```python
def apply_filters(request, exclude):
    qs = Doctor.objects.all()
    for param, value in active_filters(request):
        if param == exclude:
            continue  # keep this facet's own selection out of its own counts
        qs = apply_one(qs, param, value)
    qs = apply_queryset_search(qs, request.GET.get("q", ""), fields=SEARCH_FIELDS)
    return qs
```

Effect: with `department_type=adult` selected, the `care` facet counts rows in the adult
slice; the `department_type` facet itself still shows counts for the full slice (you can add
another `department_type`), while zero-count options are dimmed (`disabled=True`).

## Counting core

`compute_facets(schema, apply_filters=…, count_values=…)` in `grid_view_spec.search.facets` counts any
source. Two adapters supply `count_values`:

| Adapter | Source | Use when |
|---------|--------|----------|
| `grid_view_spec.search.facets.compute_row_facets` | in-memory `Sequence[RowDict]` | Starlette, FastAPI, small materialized rows |
| `grid_view_spec.backends.django.facets.compute_queryset_facets` | Django `QuerySet` | ORM-backed hosts (one grouped `values(field).annotate(Count)` per facet) |

All three accept `field_for` and `keep_zero` and return `dict[param, tuple[GridViewFilterOption, ...]]` with `count` and `disabled` set.
Apply them to the schema with `apply_faceted_options(schema, facets)` (uses
`dataclasses.replace`, leaving non-faceted filters untouched).

### Static vs dynamic options

- **Static options** (declared on the filter) keep their order and labels; each gets
  `count` and `disabled=(count == 0)`. The layout is stable.
- **Dynamic facets** (no declared `options`) derive options from observed values, sorted by
  label. A value without rows is not observed, so it has no option; `keep_zero=False` also drops zero
  counts that a custom `count_values` returns.

### `field_for_filter`

The data field a facet counts. Defaults to `filter.param`; override per-option via
`GridViewFilterOption.meta={"field": "brand_name"}` when the param name differs from the
data path (common with ORM lookups like `brand__name`).

### Predicate facets

When a facet's values are not a groupable column (date periods, computed classes), use
`faceted_options_by_predicate(filter_def, count_value)` — the host supplies
`count_value(value)` returning the row count when that single option is applied on top of
the other-facets-filtered source. Each declared option gets `count` + `disabled`.

## FacetSource registry

`grid_view_spec.search.facet_registry` resolves a grid's faceting inputs at request time.
A host registers, per grid id, how to obtain the schema and the filtered source:

```python
from grid_view_spec.search.facet_registry import FacetSource, register_facet_source

register_facet_source(
    "doctors",
    FacetSource(
        schema=doctors_facet_schema,  # (ctx) -> Sequence[GridViewFilter]
        apply_filters=doctors_facet_queryset,  # (ctx, exclude) -> QuerySet or rows
        column_field=DOCTOR_FIELD_MAP,  # AG-Grid colId → ORM lookup
    ),
)
```

A registered source is a `FacetSource[object]`: the registry is shared by every host, so
`ctx` is typed `object`. A callback that needs a concrete request type narrows it with
`isinstance(ctx, HttpRequest)`.

| `FacetSource` field | Role |
|---------------------|------|
| `schema(ctx)` | The grid's `GridViewFilter` schema for this request |
| `apply_filters(ctx, exclude)` | Source filtered by every active filter + search except `exclude` (Django `QuerySet` or row `Sequence`) |
| `field_for(filter)` | Data field to count (default `field_for_filter`) |
| `column_field` | Mapping of an AG-Grid column field id to the value path used for counting (`"brand"` → `"brand__name"`). List every column with a set filter, also when id and path are equal |

`exclude_for_field(source, schema, field)` resolves the `exclude` token for a column: if a
toolbar facet maps to the same data field, exclude that facet's `param` (toolbar and column
views agree); otherwise exclude the raw field (column filter).

## AG-Grid column set filter (dictionary endpoint)

The package ships the JSON endpoint backing AG-Grid SmartFilter facets:

```
GET /grid/filter-dictionary/?grid=<grid_id>&field=<col_id>&<current filter/search params>
→ { "values": [{"value": "Adult", "count": 42}, …] }
```

`grid_view_spec.backends.django.urls` mounts it as `grid_view_spec:filter_dictionary`; its
[guard](../integration/django.md#access) decides who can read it. The view:

1. Resolves `FacetSource` via `get_facet_source(grid)`; an unknown or missing `grid` answers `404`.
2. Accepts `field` only if it is a key of `column_field` or the data field of a filter in `schema(ctx)`; any other field answers `400` before a query runs. The path itself (`brand__name`) is not accepted.
3. Computes `exclude = exclude_for_field(source, schema, field)`.
4. Counts `apply_filters(req, exclude)` by the value path of the field: `count_row_values` for a row `Sequence`, `queryset_value_counts` for a queryset. A row counts once for each of its values, and empty cells do not count. The texts are those that a value list compares, so a chosen one finds its rows.

The values are sorted by name. Wire it on the table (see [AG-Grid](../tables/ag-grid.md)):

```python
GridViewTable(
    id="doctors",
    backend="ag_grid",
    datasource=GridViewDataSource(endpoint="/api/doctors/"),
    columns=(...),
    extra={"dictionary_url": "/grid/filter-dictionary/"},
)
```

A hand-wired grid sets `gridOptions.context.dictionaryUrl` to the same URL.

## Toolbar FilterBar facets

For the page filter bar, set `facets=True` on `GridViewFilters` and provide a fragment
endpoint that re-renders the spec (bar + table) with counted options:

```python
GridViewFilters(
    id="page_filters",
    target="records_table",
    presentation="panel",
    schema=(department_type_filter, care_filter),
    facets=True,
    facets_refresh_mode="spec",
    fragment_endpoint="/doctors/fragment/filters/",
    fragment_target="#block-records_table",
    fragment_swap="outerHTML",
    auto_apply=False,
)
```

The frontend detects `data-cm-facets="1"` and, on any filter/search change, refreshes the
whole spec by default so option counts recompute. The fragment handler rebuilds the filter
schema with counts and returns the re-rendered spec/HTML:

```python
from grid_view_spec.search.facets import apply_faceted_options
from grid_view_spec.backends.django.facets import compute_queryset_facets


def doctors_filters_fragment(request):
    schema = doctors_facet_schema(request)
    facets = compute_queryset_facets(
        schema,
        apply_filters=lambda exclude: doctors_facet_queryset(request, exclude),
        field_for=lambda filter_def: DOCTOR_FIELD_MAP[filter_def.param],
    )
    faceted_schema = apply_faceted_options(schema, facets)
    page = build_doctors_page(request, filters_schema=faceted_schema)
    return render(request, "doctors/_spec_fragment.html", {"page": page})
```

Hosts can opt into `facets_refresh_mode="in_place"` when a page needs the filter workspace
to keep its current drawer, cards, option-list, search inputs, and scroll state while the
server recomputes dependent facets. The host returns either its authoritative full-spec HTML
or, when `facets_endpoint` is set, a lightweight HTML fragment containing the filter drawer or
bar. `facet_params` declares which URL parameters trigger facet recomputation; when only
non-facet parameters (including display settings) change, GVS updates the URL and triggers
one table reload directly without fetching facet HTML. After reconciliation, the current URL
supplies dynamic column state and the existing AG-Grid path refreshes rows once. Filter
changes and Reset push one URL entry; Back and Forward refresh from their current URL without
pushing another entry.

```python
GridViewFilters(
    id="stock_filters",
    target="offers_table",
    presentation="drawer",
    drawer_layout="workspace",
    schema=stock_filters,
    facets=True,
    facets_refresh_mode="in_place",
    facet_params=("dealer", "brand"),
    facets_endpoint="/stock/filters-fragment/",
)
```

`in_place`, `facet_params`, and `facets_endpoint` require `facets=True`; the constructor raises
`ValueError` otherwise. A failed request, invalid response, or failed control
reconciliation navigates to the current URL before applying partial facet state. `spec` is
the default refresh mode.

## Domain facet via callback

A doctors grid, faceted by `department_type` (adult/child) and `care` (ambulatory/stationary),
backed by a Django queryset. One `apply_filters` callback serves both the AG-Grid dictionary
endpoint and the toolbar fragment.

```python
# dashboard/doctors/facets.py
from django.db.models import QuerySet
from django.http import HttpRequest

from grid_view_spec.backends.django.search import apply_queryset_search
from grid_view_spec.search.facet_registry import FacetSource, register_facet_source
from grid_view_spec.types import GridViewFilter

from .models import Doctor

SEARCH_FIELDS = ("last_name", "first_name", "specialty__name")

# AG-Grid colId → ORM lookup path used for counting
DOCTOR_FIELD_MAP = {
    "department_type": "department__type__code",
    "care": "care",
    "specialty": "specialty__name",
}


def doctors_facet_queryset(ctx: object, exclude: str | None) -> QuerySet[Doctor]:
    """QuerySet filtered by every active facet + search except `exclude`."""
    if not isinstance(ctx, HttpRequest):
        raise TypeError("doctors facets need an HttpRequest")
    qs = Doctor.objects.select_related("department__type", "specialty")
    for param in ("department_type", "care", "specialty"):
        if param == exclude:
            continue
        values = [v for v in ctx.GET.get(param, "").split(",") if v]
        if values:
            qs = qs.filter(**{f"{DOCTOR_FIELD_MAP[param]}__in": values})
    qs = apply_queryset_search(qs, ctx.GET.get("q", ""), fields=SEARCH_FIELDS)
    return qs


def doctors_facet_schema(ctx: object) -> tuple[GridViewFilter, ...]:
    """Facetable GridViewFilter schema for this request (counts added later)."""
    return (
        GridViewFilter(id="department_type", label="Department type", param="department_type",
                       type="multiselect", options=DEPARTMENT_TYPE_OPTIONS),
        GridViewFilter(id="care", label="Care", param="care", type="select",
                       options=CARE_OPTIONS),
        GridViewFilter(id="specialty", label="Specialty", param="specialty", type="select"),
    )


def register_doctors_facets() -> None:
    register_facet_source(
        "doctors",
        FacetSource(
            schema=doctors_facet_schema,
            apply_filters=doctors_facet_queryset,
            column_field=DOCTOR_FIELD_MAP,
        ),
    )
```

Register once at startup (e.g. `AppConfig.ready()`):

```python
# dashboard/apps.py
from django.apps import AppConfig


class DashboardConfig(AppConfig):
    name = "dashboard"

    def ready(self):
        from .doctors.facets import register_doctors_facets
        register_doctors_facets()
```

Mount the dictionary route and set `facets=True` on the filter bar:

```python
# urls.py
from django.urls import include, path

urlpatterns = [
    path("", include("grid_view_spec.backends.django.urls")),  # includes /grid/filter-dictionary/
]
```

```python
# page_data.py — filter bar block
GridViewFilters(
    id="doctors_filters",
    target="doctors_table",
    presentation="panel",
    schema=faceted_schema,          # rebuilt with counts in the fragment handler
    facets=True,
    fragment_endpoint="/doctors/fragment/filters/",
)
```

Result: selecting `department_type=adult` dims any `care` option with zero adult doctors,
the `specialty` facet counts only adult doctors, and the `department_type` facet itself
still lets you add `child` (exclude-own). Counts refresh on every search and facet change.

## Wire round-trip

`GridViewFilterOption.count` (`int | None`) and `disabled` (`bool`) are part of the wire
shape — a spec with counted options round-trips through `spec_to_wire` / `decode_spec`
unchanged. `GridViewFilters.facets` is boolean (default `False`).

```python
from grid_view_spec.validate import spec_to_wire
from grid_view_spec.wire_decode import decode_spec

decoded = decode_spec(spec_to_wire(spec))
assert decoded.blocks[0].facets is True
assert decoded.blocks[0].schema[0].options[1].disabled is True
```

## Validation

`gridview_validate` accepts faceted specs. The `facets` flag and option `count`/`disabled`
are schema-declared (`GridViewFilterOption`, `GridViewFilters` in `grid-view-spec.v2.json`).
A spec authored with `facets=True` and static options validates as `ok: true`; counts are
runtime-computed by the host, not required to author a valid spec.

## Related

- [Filter semantics](semantics.md) — search/column matching contract
- [Server filtering](server.md) — single loader for HTML + export
- [AG-Grid](../tables/ag-grid.md) — `dictionaryUrl`, set-filter wiring
- [Django integration](../integration/django.md) — mounting routes, `AppConfig.ready()`
- [Theming with CSS tokens](../integration/theming.md) — unified table styling
