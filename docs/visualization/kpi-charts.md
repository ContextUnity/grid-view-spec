# KPI and charts

Values come from the page rows through aggregation, or from an explicit `value` in `KpiSpec`.

## GridViewKpi

### Row Aggregation Mode
Computes metrics from the rows passed at render time:
```python
from grid_view_spec.types import ColumnFormat, GridViewKpi, KpiAggregate, KpiSpec

GridViewKpi(
    id="summary_kpi",
    items=(
        KpiSpec(
            label="Total Revenue",
            column_key="amount",
            aggregate=KpiAggregate.SUM,
            format=ColumnFormat.CURRENCY,
        ),
        KpiSpec(label="Order Count", aggregate=KpiAggregate.COUNT),
    ),
    presentation="strip",  # strip | cards | compact
)
```

The rows are those of the first simple table after its URL filters, or all page rows.

### Explicit Server-Side Value Mode
For paginated or server-side grids (e.g. AG Grid infinite scroll) where stats are precomputed in SQL:
```python
GridViewKpi(
    id="stats_kpi",
    items=(
        KpiSpec(label="Total Products", value=4797, icon="📦"),
        KpiSpec(label="Warehouse Stock", value=44412, icon="🏭"),
        KpiSpec(label="Pending Matches", value=128, icon="⚡", tone="warning"),
    ),
    presentation="strip",
)
```
When `value` is provided, it is formatted using `format` and rendered directly without iterating over `rows`.

### KpiSpec fields

| Field | Default | Values |
|-------|---------|--------|
| `label` | required | Text |
| `format` | `number` | `text`, `number`, `currency`, `percent` (`ColumnFormat`) |
| `aggregate` | `count` | `count`, `sum`, `avg`, `min`, `max` (`KpiAggregate`) |
| `column_key` | `None` | Row key to aggregate |
| `tone` | `default` | `default`, `muted`, `success`, `warning`, `danger` |
| `icon` | `None` | Text or emoji |
| `value` | `None` | Precomputed value; overrides `aggregate` |
| `currency_formatter` | `None` | See below |

### Currency symbol and locale
`format=ColumnFormat.CURRENCY` renders a grouped whole number. Set `currency_formatter` to add the symbol and locale rules, the same formatter a currency column uses:
```python
from grid_view_spec import CurrencyFormatter

KpiSpec(
    label="Total Revenue",
    column_key="amount",
    aggregate=KpiAggregate.SUM,
    format=ColumnFormat.CURRENCY,
    currency_formatter=CurrencyFormatter(currency="USD", locale="en-US", precision=0),
)
```
To set one currency for the whole spec, put the formatter on the config. Currency columns and KPI items without their own `currency_formatter` use it:
```python
GridViewConfig(
    currency_formatter=CurrencyFormatter(currency="USD", locale="en-US", precision=0),
)
```
Pass it as `GridViewSpec(config=...)`. The formatter applies to KPI blocks rendered on the server. A strip bound in the browser with `GridView.bindGridKpis` keeps the grouped number.

## GridViewCharts

```python
from grid_view_spec.types import GridViewChart, GridViewCharts

GridViewCharts(
    id="trend_charts",
    charts=(
        GridViewChart(
            id="monthly",
            type="bar",
            title="By month",
            x="month",
            y=("amount",),
            data=({"month": "January", "amount": 120}, {"month": "February", "amount": 95}),
            options={"height": 320, "y_axis_format": "symbol", "y_axis_symbol": " USD"},
        ),
    ),
    presentation="grid",  # grid | stack | tabs | single
    filters=None,  # or the id of a GridViewFilters block
)
```

`x` is the category key and `y` lists the series keys. `type` is `bar`, `line`, `area`, `pie`, `donut`,
or `scatter`; `scatter` draws bars.

A chart with `data` shows those rows. A chart without `data` shows the rows of the first simple table
and follows that table's filters in the browser; without such a table it shows the page rows. The
`filters` reference documents intent: the host still supplies filtered `data`.

### Chart options

| `options` key | Default | Meaning |
|---------------|---------|---------|
| `series` | from `y` | List of `{"key", "label", "color", "series_type"}`; replaces `y` |
| `group_by` | — | Row key; one category or slice per value |
| `aggregate` | `sum` | `count`, `sum`, `avg`, `min`, `max` of each `group_by` group; pie and donut support only `sum` |
| `label_key`, `value_key` | `label`, `value` | Slice label and value of `pie` and `donut`; `value_key` also feeds a chart without series |
| `height` | `300` | Height in pixels |
| `orientation` | vertical | `horizontal` for horizontal bars |
| `stacked` | `False` | Stack the series |
| `y_axis_format`, `y_axis_symbol` | `number` | `number`, `percent`, or `symbol` with the suffix `y_axis_symbol` |
| `pie_variant` | — | `center-total` shows the total inside the ring |
| `overlay` | — | `{"title", "value", "tone"}` text inside a pie or donut; `tone` is `red`, `green`, or `purple` |
| `tooltip_kind` | — | `packages` shows the package-tariff tooltip |
| `echarts_theme` | `auto` | `auto` follows the page theme; `light` or `dark` fixes it |
| `data_source` | `static` | `grid_filtered` waits for `GridView.bindGridFilteredCharts` |

`pie` and `donut` skip zero and negative values, and a row `color` key colors its slice. An unknown
`aggregate`, `data_source`, `pie_variant`, `tooltip_kind`, or `y_axis_format`, or a pie or donut `aggregate`
other than `sum`, is `INVALID_CHART_OPTION_VALUE`; with `GridViewPolicy(strict_unknown_config=True)` an
unknown key is `UNKNOWN_CHART_OPTION`.

### ECharts

`{% grid_view_spec_assets part='js' %}` adds ECharts and the charts bundle on pages with a charts
block. A base template that loads ECharts itself uses the template tag:

```django
{% load grid_view_spec %}
<script src="{% echarts_cdn_url %}"></script>
```

Version and URL settings: [Script and style sources](../tables/ag-grid.md#script-and-style-sources).

## Bind to AG Grid rows

KPI strips and charts can follow the filtered rows of a live AG Grid:

```javascript
document.addEventListener("cm-grid-ready", (event) => {
  if (event.detail.gridId !== "products") return;
  const { gridApi } = GridView.byId.get("products");
  const adapter = GridView.createAgGridAdapter(gridApi);
  GridView.bindGridKpis({ gridAdapter: adapter });
  GridView.bindGridFilteredCharts(document, adapter);
});
```

`bindGridFilteredCharts` binds charts with `options={"data_source": "grid_filtered"}`.
`bindGridKpis` binds host markup, not the `GridViewKpi` block:

```html
<div data-cm-grid-kpi
     data-cm-kpi-columns="2"
     data-cm-grid-kpi-specs='[{"label": "Rows", "aggregate": "count"},
                              {"label": "Stock", "aggregate": "sum", "column_key": "stock"}]'></div>
```

The adapter reads the rows loaded in the browser. With the infinite model that is only the loaded
blocks; compute totals on the server and pass them as `value`.
