---
title: "Python types — public import map"
doc_type: api
---

# Python types — public import map

Import from **`grid_view_spec`** at host boundaries. Do not copy type trees locally.

The package root exports `GridViewSpec`, `GridViewBlock`, `GridViewTable`, `GridViewToolbar`,
`CurrencyFormatter`, `DateTimeFormatter`, `format_datetime_value`, `normalize_spec`,
`validate_spec`, `spec_from_wire`, `spec_to_wire`, and `__version__`. Everything else comes from the
modules below.

## Core spec

```python
from grid_view_spec import CurrencyFormatter, GridViewSpec, validate_spec
from grid_view_spec.types import (
    GridViewActions,
    GridViewArea,
    GridViewCard,
    GridViewCards,
    GridViewChart,
    GridViewCharts,
    GridViewColumn,
    GridViewColumnGroup,
    GridViewConfig,
    GridViewContent,
    GridViewCounter,
    GridViewExportAction,
    GridViewField,
    GridViewFilter,
    GridViewFilters,
    GridViewForm,
    GridViewGallery,
    GridViewHeader,
    GridViewImage,
    GridViewImageSource,
    GridViewKpi,
    GridViewLayout,
    GridViewNav,
    GridViewOverlay,
    GridViewSearch,
    GridViewTable,
    GridViewTabs,
    GridViewToolbar,
    JsonScalar,
    JsonValue,
    RowDict,
)
```

`GridViewCardGroups` and `GridViewCardGroup` are not re-exported; import them from
`grid_view_spec.types.content`.

## Other `grid_view_spec.types` exports

| Topic | Names |
|-------|-------|
| Actions | `GridViewAction`, `GridViewButtonAction`, `GridViewLinkAction`, `GridViewMenuAction`, `GridViewOverlayAction`, `GridViewSelectAction`, `GridViewSelectOption`, `GridViewConfirmConfig`, `GridViewConfirmTone` |
| Tables | `GridViewColumnSource`, `GridViewDataSource`, `GridViewEditor`, `GridViewSort`, `GridViewSortState`, `GridViewTableEdit`, `GridViewTableFooter`, `GridViewTableHeader`, `GridViewTableSettings` |
| Filters | `GridViewFilterOption`, `GridViewFilterState`, `GridViewFilterValue`, `GridViewFilterDrawerPanel`, `GridViewFilterDrawerSection`, `GridViewSetPresets`, `SetFilterModel` |
| Forms | `GridViewFieldset`, `GridViewFieldCondition`, `GridViewValidator`, `GridViewLocale`, `GridViewTranslationEnvelope` |
| Header, navigation, tabs | `GridViewEntity`, `GridViewFact`, `GridViewNavItem`, `GridViewNavLevel`, `GridViewTab` |
| Content and media | `GridViewTemplate`, `GridViewTemplateAsset`, `GridViewImageVariant` |
| KPI and charts | `KpiSpec`, `KpiAggregate`, `ChartType`, `ChartDataSource`, `ColumnFormat`, `CHART_PALETTE`, `chart_palette_color` |
| Layout and page | `GridViewStyle`, `GridViewTrustedStyle`, `GridViewMeta`, `GridViewBlock`, `GridViewBlockBase`, `GridViewBlockType`, `BlockType` |
| Lazy blocks | `GridViewLazyBlock`, `GridViewLazyDefaults`, `GridViewLazyResponse` |
| Host | `GridViewHost`, `GridViewHostConfig`, `GridPrefs` |
| Validation | `GridViewResult`, `GridViewDiagnostic`, `GridViewPolicy` |
| Wire shapes | `ChartSpecWire`, `ChartOverlayWire`, `SeriesSpecWire`, `ColumnSpecWire`, `KpiSpecWire` |
| A2UI | `A2UICatalog`, `A2UIIntent`, `A2UIPatch`, `A2UIPatchOp`, `A2UISurface` |

## Validation and wire

```python
from grid_view_spec import normalize_spec, spec_from_wire, spec_to_wire, validate_spec

result = validate_spec(spec)
result.ok, result.diagnostics
```

`validate_spec` and `spec_from_wire` return `GridViewResult`. See [JSON Schema](json-schema.md).

## Export

```python
from grid_view_spec.export.registry import (
    GridViewExportJob,
    register_pdf_export,
    register_xlsx_export,
)
from grid_view_spec.export.xlsx import XlsxReport, XlsxSheet
```

Builders: `(GridViewHost, ExportContextLike) → GridViewExportJob`. Under `GridView(app)`, a builder can
also be asynchronous.

`grid_view_spec.export` re-exports these names and adds:

| Purpose | Names |
|---------|-------|
| Registry | `get_pdf_export`, `get_xlsx_export`, `clear_pdf_exports`, `clear_xlsx_exports`, `register_export_template_dir` |
| Pipeline | `ExportRequestContext`, `GridViewExportPayload`, `ResolvedExportTable`, `build_export_payload`, `resolve_export_table`, `render_pdf_html`, `render_xlsx_report`, `spec_to_html` |
| Workbook layout | `XlsxCell`, `XlsxRow`, `XlsxColWidth`, `XlsxMergeRange` |

## Django backend

```python
from grid_view_spec.backends.django.host import DjangoGridViewHost
from grid_view_spec.backends.django.export import DjangoExportContext
from grid_view_spec.backends.django.ag_grid import (
    InfiniteGridParams,
    parse_infinite_params,
    apply_grid_filters,
    apply_grid_sort,
    parse_active_col_ids,
    resolve_export_columns,
)
from grid_view_spec.backends.django.facets import compute_queryset_facets
from grid_view_spec.backends.django.lazy import register_lazy_page_loader
from grid_view_spec.types.ag_grid import AgGridColumnSpec, AgGridPageSpec
from grid_view_spec.backends.django.hrefs import export_pdf_href, export_xlsx_href
from grid_view_spec.backends.django.models import GridPreference
```

`grid_view_spec.backends.django` exports `DjangoGridViewHost`, `DjangoOrmPrefs`, `django_host`, and
the views `export_pdf`, `export_xlsx`, `load_lazy_block`, `render_lazy_block_response`,
`save_grid_prefs`. Import `GridPreference` only after Django has loaded its apps.

## Other hosts

```python
from grid_view_spec.hosts import InMemoryHost, MemoryPrefs
from grid_view_spec.hosts.guard import allow_all
from grid_view_spec.backends.jinja2.renderer import render_html
from grid_view_spec.backends.starlette import GridView, StarletteExportContext
from grid_view_spec.hosts.lazy import register_lazy_page_loader
from grid_view_spec.backends.fragment.html import render_block_fragment, render_filter_bar_oob
```

`GridView` serves pages and data routes for Starlette and FastAPI; `grid_view_spec.backends.fastapi`
exports it too. Lazy loaders are `(GridViewHost, request) → (spec, rows, default_block_id)`.
See [Host contract](../integration/host-contract.md).

## Search (ORM)

```python
from grid_view_spec.backends.django.search import (
    apply_queryset_search,
    parse_column_filters_from_request,
)
from grid_view_spec.backends.django.queryset_search import apply_smart_queryset_search
from grid_view_spec.search.smart import parse_smart_query
from grid_view_spec.search.column import parse_column_filters
from grid_view_spec.search.facet_registry import FacetSource, register_facet_source
from grid_view_spec.search.facets import apply_faceted_options, compute_row_facets
```

## Render

```python
from grid_view_spec.render import render_grid_view_spec, build_render_context

html = render_grid_view_spec(spec, rows, host=host)
```

`backend="context"` returns the `GridViewRenderContext` and `backend="json"` a wire dictionary.
The module also exports the context types `GridViewAssetPlan` and `GridViewResolvedBlock`.

Strict typing: package ships `py.typed`; run `basedpyright --warnings` on host code that constructs specs.

## Currency formatting

Set a `CurrencyFormatter` on a currency column to share locale, precision, and
symbol rules across the Simple Table and AG Grid renderers:

```python
from grid_view_spec import CurrencyFormatter
from grid_view_spec.types import GridViewColumn

total_column = GridViewColumn(
    id="total",
    label="Total",
    field="amount",
    type="currency",
    currency_formatter=CurrencyFormatter(
        currency="UAH",
        locale="uk-UA",
        precision=2,
        precision_by_currency={"JPY": 0},
        symbol_colors={"USD": "#2563eb"},
    ),
)
```

Rows can provide `<field>_currency` (for example, `amount_currency: "USD"`) to
select a currency per cell. See [Columns and renderers](../tables/columns.md).

## Date and time formatting

Use the pure `format_datetime_value` helper to format native date and time
values, ISO strings, or Unix timestamps with an explicit output format, locale,
and timezone:

```python
from grid_view_spec import DateTimeFormatter, format_datetime_value

label = format_datetime_value(
    "2024-03-05T14:05:06Z",
    DateTimeFormatter(format="datetime", locale="uk-UA", timezone="Europe/Kyiv"),
)
```

Naive datetimes are interpreted as UTC. Date-only and time-only values keep
their components; invalid values return `empty_value` unless `strict=True`, in
which case formatting raises `ValueError`.

## Page-state identity

`GridViewConfig.page_state_scope` is an optional string that separates intentional
same-spec contexts in browser-local persistent page state. `GridViewSpec.id` remains
the primary identity.

```python
spec = GridViewSpec(
    id="orders",
    config=GridViewConfig(page_state_scope="comparison"),
    blocks=(...),
)
```

The field changes only the browser page-state identity. It does not configure
`GridPreference`, a server session, or a storage backend. See
[Page state](../persistence/page-state.md).
