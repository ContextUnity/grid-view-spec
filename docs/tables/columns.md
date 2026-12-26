# Columns and renderers

```python
from grid_view_spec.types import (
    GridViewColumn,
    GridViewFilter,
    GridViewFilterOption,
)

GridViewColumn(
    id="status",
    label="Status",
    field="status",
    type="text",
    renderer="badge",
    align="center",
    filter=GridViewFilter(
        id="status",
        label="Status",
        param="status",
        type="set",
        options=(
            GridViewFilterOption(value="open", label="Open"),
            GridViewFilterOption(value="closed", label="Closed"),
        ),
    ),
    extra={
        "badges": {"open": "badge-green", "closed": "badge-slate"},
        "badge_labels": {"open": "Open", "closed": "Closed"},
    },
)
```

## Column fields

| Field | Default | Meaning |
|-------|---------|---------|
| `id` | required | Stable column id: settings, filters, export, page state |
| `label` | required | Header text |
| `field` | `""` | Row key; empty means `id` |
| `type` | `text` | `text`, `number`, `currency`, `date`, `datetime`, `boolean`, `link` |
| `renderer` | `""` | Renderer id; empty renders by `type` |
| `width`, `min_width` | `""` | CSS width; the simple table uses `width` only, AG Grid reads the leading integer as pixels |
| `align` | `""` | `left`, `center`, `right`; simple table |
| `sortable` | `True` | Sort control in the header |
| `searchable` | `True` | Included in server-side row search; `False` without a `filter` also removes the column filter |
| `exportable` | `True` | Included in PDF and XLSX |
| `hidden` | `False` | Hidden until the user shows it in the column settings |
| `pinned` | `""` | `left` or `right`; AG Grid |
| `menu_group` | `""` | Group label in the column settings |
| `editable`, `editor` | `False`, `None` | See [Inline editing](editing.md) |
| `filter` | `None` | Column filter; see below |
| `currency_formatter`, `date_time_formatter` | `None` | See [Formatters](#currency) |
| `extra` | `{}` | Renderer and backend options |

`wrap` is part of the wire shape; the renderers do not read it.

## Built-in renderers

The two backends support different renderer ids. `validate_spec` reports `UNKNOWN_RENDERER` when an
AG Grid column uses a simple-table renderer (`tag`, `progress`, `chip`, `period_pills`, `select`)
that the policy does not list in `registered_renderers`.

| Id | Simple table | AG Grid | `extra` keys |
|----|--------------|---------|--------------|
| `badge` | yes | yes | `badges` (value to CSS class), `badge_labels` (value to text); AG Grid also `label_field` (row key with the text) |
| `link` | yes | yes | `action`, `confirm`; simple table also `link_target`; AG Grid also `record_key` |
| `button` | yes | yes | `action`, `label`, `label_from_field`, `button_class`, `record_key` (default `id`), `confirm` |
| `chip` | yes | — | `chip_key` (default `chip`), `display_key` (default `name`), `chips` (key to CSS class) |
| `period_pills` | yes | — | `tone`, `pill_class`, `url_field` (default `url`) |
| `select` | yes | — | Row-selection checkbox with a select-all header |
| `money` | by `type="currency"` | yes | `css_class` |
| `date` | by `type="date"` | yes | — |
| `image`, `thumbnail` | — | yes | — |

`tag` and `progress` are accepted ids without a dedicated renderer: the simple table renders the
cell by its `type`. The same holds for `money`, `date`, `image`, and `thumbnail` there.

The value of a `chip` column is a list of objects. The value of a `period_pills` column is a list of
`{"label", "count", "url"}` objects. The value of an AG Grid `image` column is the image URL.

A `link` column takes its URL from the row key `<field>__url`.

`button` label: the simple table shows `label`, or the cell value when `label_from_field` is set.
AG Grid shows `label`, then the row value named by `label_from_field`, then the cell value.

Register AG Grid renderers in host JavaScript with `GridView.registerRenderer(name, fn)`. An id
without a registered renderer shows plain text.

Built-in renderers treat row values as text. A registered renderer's string is inserted as HTML, so
it must escape every row value itself, in element content and in quoted attributes (`&`, `<`, `>`,
`"`, `'`). Returning a DOM element with `textContent` avoids the need.

## Row companion keys

A row can carry extra keys next to `<field>`:

| Key | Effect |
|-----|--------|
| `<field>_currency` | Currency code of this cell |
| `<field>__url` | Link target of a `link` column |
| `<field>__sort_val` | Value for sorting and number comparisons; text search and checklists use the cell |
| `<field>__value_color` | Tone of this cell, as in `extra["value_color"]`; simple table |
| `__row_url__` | Row link when the table has no `row_action`; simple table |
| `__section__`, `section_label` | [Section row](simple-table.md#section-rows) |

## Backend options in `extra`

| Backend | Key | Effect |
|---------|-----|--------|
| simple | `css_class` | CSS class of the cell |
| simple | `value_color` | `signed` colors positive and negative numbers; any other value is a `cm-val-*` tone |
| ag_grid | `ag_filter` | `none` removes the column filter, `smart` forces the checklist |
| ag_grid | `checkbox_selection`, `header_checkbox_selection` | Row selection checkboxes |
| ag_grid | `row_drag`, `dnd_source` | Row dragging |
| ag_grid | `flex`, `resizable`, `suppress_size_to_fit` | Sizing |
| ag_grid | `cell_class` | CSS class of the cell |
| ag_grid | `tooltips` (`False`), `suppressTooltips` (`True`) | Turn off the cell tooltip |

In AG Grid the whole `extra` object also reaches the renderer as `cellRendererParams`.

## Column filters

`GridViewColumn.filter` selects the filter in the column header:

| `filter` | Simple table | AG Grid |
|----------|--------------|---------|
| `None`, `searchable=True` | Expression input, `numeric` profile in a `number` or `currency` column, else `default` | Expression input |
| `None`, `searchable=False` | No filter | Expression input; use `extra={"ag_filter": "none"}` to remove it |
| `type="set"` | Value checklist | Value checklist; `options` supply the labels |
| `type="number"` | Expression input, `numeric` profile | Expression input |
| `type="text"` | Expression input, `text` profile | Expression input |
| Other types | Expression input, `default` profile | Expression input |

An AG Grid expression filter is numeric when the column `type` is `number` or `currency`.
`GridViewTable.search_mode` of `toolbar` or `disabled` removes every column filter. Syntax:
[Filter semantics](../filtering/semantics.md).

## Currency

For a currency column, `currency_formatter` defines the locale, fallback currency, precision, empty
value, and strict amount parsing.

```python
from grid_view_spec import CurrencyFormatter
from grid_view_spec.types import GridViewColumn

GridViewColumn(
    id="price",
    label="Price",
    field="price",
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

| Field | Default | Meaning |
|-------|---------|---------|
| `currency` | `UAH` | Three-letter code used when the row has none |
| `locale` | `uk-UA` | `uk-UA`, `de-DE`, `pl-PL`, `fr-FR`, `en-US`, `en-GB`, `ja-JP` |
| `precision` | `2` | Decimal places, 0 to 6 |
| `show_symbol` | `True` | Show the currency symbol |
| `empty_value` | `—` | Text for an empty or invalid amount |
| `strict` | `False` | Do not parse amounts given as strings |
| `symbol_colors` | `{}` | Hex color of the symbol per currency |
| `precision_by_currency` | `{}` | Precision per currency |

A row may provide `<field>_currency` (for example `price_currency: "USD"`) to select that cell's
currency without changing its raw numeric `price`. Missing row metadata uses the configured
currency; invalid explicit metadata renders `empty_value`. AG Grid and the simple table use the same
row convention; sort and export use the raw amount.

A column without its own formatter uses `GridViewConfig.currency_formatter` when the spec sets one.
Without any formatter both table types use `<field>_currency` or `UAH`. The simple table writes the
amount in the host's `default_locale`, with no decimals for `UAH` and two for other currencies, and
shows a value that is not a number as it is. How text becomes a number:
[Numbers in cells](../filtering/semantics.md#numbers-in-cells).

Custom AG Grid renderers can call `GridView.formatCurrencyParts(value, formatterConfig, rowCurrency)`
to obtain plain-text `[prefix, symbol, suffix, color]` parts and must escape them before placing them
in HTML.

## Date and time

`date_time_formatter` formats `date` and `datetime` columns in both backends:

```python
from grid_view_spec import DateTimeFormatter
from grid_view_spec.types import GridViewColumn

GridViewColumn(
    id="created",
    label="Created",
    field="created",
    type="datetime",
    date_time_formatter=DateTimeFormatter(
        format="datetime",  # date | datetime | time | iso
        locale="uk-UA",  # uk-UA | en-US
        timezone="Europe/Kyiv",  # default: UTC
    ),
)
```

Values are ISO strings, native date values, or Unix timestamps. Without a formatter the simple table
shows a `date` or `datetime` in the host's `default_locale`, in the time zone that the value has, and
other text as it is. Exports keep the raw value. See [Date and time formatting](../reference/python-types.md#date-and-time-formatting).

## Dynamic columns

AG Grid tables load extra columns from an endpoint:

```python
from grid_view_spec.types import GridViewColumn, GridViewColumnSource, GridViewTable

GridViewTable(
    id="prices",
    backend="ag_grid",
    columns=(GridViewColumn(id="base_price", label="Base price", type="currency"),),
    column_source=GridViewColumnSource(
        endpoint="/api/columns/price-tiers/",
        depends_on=("region",),
        anchor="base_price",
    ),
)
```

The endpoint returns `{"columns": [{"id": "tier_retail", "label": "Retail", "field": "retail"}]}`.
Column objects use the runtime keys: `id`, `label`, `field`, `type`, `renderer`, `hidden`, `width`,
`minWidth`, `sortable`, `pinned`, `menuGroup`, `agFilter`, `extra`.

Values in `depends_on` are copied from the page URL and filters into the request query; the request
is sent only when every one of them has a value. `params` adds constant query values. `method` is
`get` (default) or `post`; both send the values in the query string. `anchor` inserts the returned
columns after the named base column; when the anchor is absent, the columns are appended.

Dynamic column ids must be **stable** so presets survive filter changes. On refresh, the
runtime retains live width, visibility, pin, and order state for surviving ids, inserts
new ids in the refreshed definition order, and drops ids no longer returned. The host
owns the endpoint and its data authorization.

## Column groups

```python
from grid_view_spec.types import (
    GridViewColumn,
    GridViewColumnGroup,
    GridViewTable,
    GridViewTableHeader,
)

GridViewTable(
    id="quarters",
    columns=(
        GridViewColumn(id="jan", label="January"),
        GridViewColumn(id="feb", label="February"),
        GridViewColumn(id="mar", label="March"),
    ),
    header=GridViewTableHeader(
        groups=(GridViewColumnGroup(id="q1", label="Q1", columns=("jan", "feb", "mar")),),
        groups_order=("Q1",),
    ),
    settings=("modal",),
)
```

Column settings of a simple table treat each group as one unit for show, hide, and reorder. The
table header keeps one row of column labels. `groups_order` lists group **labels**; without it the
groups keep their declared order. AG Grid columns group by `GridViewColumn.menu_group`, and
`groups_order` orders those labels.
