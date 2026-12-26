# GridViewSpec architecture

**Status:** current package reference (maintainer architecture doc)  
**Scope:** `grid_view_spec` package contract, **framework-agnostic renderer**, host backends, schema, A2UI projection  
**Host adapters:** Django (`backends/django/`), Jinja2 (`backends/jinja2/`), Starlette/FastAPI (`backends/starlette/`, `backends/fastapi/`), JSON/headless (`backends/json/`), HTMX fragment (`backends/fragment/`).

> Maintainer design reference. User-facing guides live under `concepts/`, `spec/`, `blocks/`,
> `tables/`, and `integration/`.

## Goal

`GridViewSpec` is the canonical contract for data pages and data fragments:
pages, sections, tables, charts, overlays, tabs, custom template fragments,
lazy content, export actions, settings, and A2UI projection.

The contract is intentionally flat:

- all visible/actionable nodes live in `spec.blocks`;
- layout positions blocks by id;
- config controls renderer behavior;
- meta describes the page or section;
- template is a shell override, not layout.

No `GridViewPage`, `GridViewBody`, or `GridViewFooter`.

No `kind` / `variant` split. Use one discriminator field: `type`.
If a block needs a visual mode, use `presentation`; do not create `*_type` fields.

**Framework posture:** `GridViewSpec` and the renderer core are **host-agnostic**. Django is one host
adapter, not the architectural center. Any Python UI stack may render the same spec through a
`GridViewHost` protocol and a canonical **Jinja2** template tree.

**Package identity:** framework-agnostic **`grid-view-spec`** (dist) / `grid_view_spec` (import).
Wire schema: `grid-view-spec.v2.json`. Django adapter: **`grid_view_spec.backends.django`**.
Optional extras (`[django]`, `[starlette]`, `[fastapi]`, `[static-charts]`, `[pdf]`,
`[xlsx]`, `[xlsx-all]`) gate install surfaces; core runtime depends on `jinja2` only.

## Root Contract

Every value carried by a spec is JSON-serializable. The package defines one leaf alias used across
all contracts (full rules in **Typing Boundaries**):

```python
JsonScalar = str | int | float | bool | None
JsonValue = JsonScalar | Mapping[str, "JsonValue"] | list["JsonValue"] | tuple["JsonValue", ...]
```

Contracts below spell `JsonObject` (`dict[str, JsonValue]`) fields as `Mapping[str, JsonValue]` and
inline the `Literal` aliases of `grid_view_spec.types`.

```python
@dataclass(frozen=True, slots=True)
class GridViewSpec:
    id: str
    title: str = ""
    meta: GridViewMeta = field(default_factory=GridViewMeta)
    config: GridViewConfig = field(default_factory=GridViewConfig)
    blocks: tuple[GridViewBlock, ...] = ()
    layout: GridViewLayout = field(default_factory=GridViewLayout)
```

```python
@dataclass(frozen=True, slots=True)
class GridViewMeta:
    title: str = ""
    subtitle: str = ""
    icon: str = ""
    description: str = ""
```

Title precedence (one rule, no ambiguity):

- `GridViewMeta.title/subtitle/icon` — **document/shell identity** (browser tab, SEO, breadcrumb
  source) for the host shell; the renderer does not print it;
- `GridViewHeader` block — the **visible** page/entity identity rendered in layout;
- `GridViewBlockBase.title` — the renderer prints it for `GridViewHeader` and for callout and banner
  `GridViewContent`; a filter drawer uses it as its label and a table export as the fallback document
  title. Other blocks do not render it: place a `GridViewHeader(presentation="section")` above them;
- when a `GridViewHeader` block exists, it owns the visible page title; `meta.title` stays
  document-level;
- `GridViewSpec.title` — optional **export/report title** (distinct from `GridViewMeta.title`,
  which is document/shell identity); used by export (`export/payload.py`, `export/static_charts.py`)
  as the exported document title, not a visible page heading.

Rules:

- `blocks` are actual visible/actionable nodes;
- `layout` says where blocks go;
- `config` says how renderer behaves;
- `meta` says what page/section is;
- **block ids are globally unique across the whole spec tree, including nested `GridViewOverlay.spec`
  and `GridViewLazyResponse.spec`** — so lazy updates and A2UI patches address any block by a single
  stable id without spec-path qualification;
- layout references block ids only;
- block-to-block references also use ids.
- `spec.id` is the page/spec identity.

## Layout

`GridViewLayout` is an area tree. Areas never embed block objects.

```python
@dataclass(frozen=True, slots=True)
class GridViewLayout:
    root: GridViewArea = field(default_factory=lambda: GridViewArea(id="root"))

@dataclass(frozen=True, slots=True)
class GridViewArea:
    id: str
    type: Literal["stack", "grid", "sidebar", "split", "tabs", "modal", "table-card"] = "stack"
    blocks: tuple[str, ...] = ()
    # `table-card` is a package preset area that visually fuses a toolbar block + a table block into
    # one bordered card (replaces the old embedded-in-table toolbar look); see Toolbar section.
    areas: tuple[GridViewArea, ...] = ()
    style: GridViewStyle = field(default_factory=GridViewStyle)
    extra: Mapping[str, JsonValue] = field(default_factory=dict)  # e.g. grid column count for type=grid
```

```text
GridViewSpec
├── blocks: all definitions
└── layout
    └── area
        ├── blocks: ids only
        └── areas: nested areas
```

## Block Registry

All top-level contracts use `GridView*` names.

```python
GridViewBlock = (
    GridViewHeader
    | GridViewToolbar
    | GridViewFilters
    | GridViewActions
    | GridViewTable
    | GridViewCharts
    | GridViewKpi
    | GridViewCards
    | GridViewCardGroups
    | GridViewGallery
    | GridViewImage
    | GridViewTabs
    | GridViewNav
    | GridViewContent
    | GridViewForm
    | GridViewOverlay
    | GridViewTemplate
)
```

Every block inherits the same base class. Non-block helper contracts such as
`GridViewFilter`, `GridViewFilterOption`, `GridViewTab`, actions, columns, and data-source
objects do not inherit it.

Shared block base:

```python
@dataclass(frozen=True, slots=True, kw_only=True)
class GridViewBlockBase:
    id: str
    type: str
    title: str = ""
    extra: Mapping[str, JsonValue] = field(default_factory=dict)  # rare options with documented keys
    style: GridViewStyle = field(default_factory=GridViewStyle)
    trusted_style: GridViewTrustedStyle | None = None
    lazy: GridViewLazyBlock | None = None
```

The block-level bag is named **`extra`** everywhere (never `config`); `config` is reserved for the
spec-level `GridViewConfig`. All block subclasses and `GridViewColumn` reuse this same `extra`
contract (`Mapping[str, JsonValue]`, documented keys). The validator checks that `extra` values are
serializable; it does not reject unknown `extra` keys.

Rules:

- every member of `GridViewBlock` subclasses `GridViewBlockBase`;
- block subclasses do not redeclare `id`, `title`, `extra`, `style`, `trusted_style`, or `lazy`;
- block subclasses override `type` with a concrete `Literal[...]` default;
- all block dataclasses use `kw_only=True` to avoid dataclass inheritance ordering issues.

## Header, Toolbars, Table Header

Do not mix three different chrome layers:

- `GridViewHeader`: page/section/entity identity.
- `GridViewToolbar`: search, filters, counters, export. **One toolbar contract, always a layout
  block** — there is no embedded-in-table toolbar mode. Placement + `target` carry all semantics:
  - toolbar at the layout **root** with `target=None` → page-wide chrome;
  - toolbar in a `table-card` **area** with `target="<table_id>"` → fused with that table into one
    bordered card.
- `GridViewTableHeader`: `<thead>` column labels/groups only; not a toolbar.

The page/embedded distinction is gone. Visual fusion is a layout/CSS concern (`table-card` area
preset shipped by the package), never a second toolbar type. Behavioral binding is always explicit
via `target` — co-locating a toolbar and a table in one area does **not** auto-bind them.

```python
@dataclass(frozen=True, slots=True, kw_only=True)
class GridViewHeader(GridViewBlockBase):
    type: Literal["header"] = "header"
    presentation: Literal["plain", "entity", "split", "compact", "hero", "section"] = "plain"
    nav: str | None = None
    entity: GridViewEntity | None = None
    content: str | None = None
    subtitle: str = ""
    icon: str = ""
    actions: str | None = None

@dataclass(frozen=True, slots=True)
class GridViewEntity:
    type: str = ""
    id: str = ""
    title: str = ""
    subtitle: str = ""
    facts: tuple[GridViewFact, ...] = ()
    links: tuple[GridViewLinkAction, ...] = ()

@dataclass(frozen=True, slots=True)
class GridViewFact:
    label: str
    value: str
    icon: str = ""
    tone: Literal["", "muted", "success", "warning", "danger"] = ""
```

Entity rules:

- `GridViewEntity.title` / `subtitle` — core identity (doctor name, department name, position);
- `GridViewFact` (`GridViewEntity.facts`) — wire data for simple atomic `label + value` pairs only (code, status, short metadata); no lists,
  no per-row badges, no HTML;
- `GridViewEntity.links` — entity-level actions (`GridViewLinkAction`);
- the bundled header template prints entity `title` and `subtitle` only; `facts`, `links`, and
  `GridViewHeader.actions` travel on the wire and need host markup in the `content` template;
- `GridViewHeader.nav` — back/breadcrumbs via `GridViewNav` block id;
- `GridViewHeader.content` — optional id of a `GridViewTemplate` block for complex aside/split
  chrome (lists, badges, custom host markup); the renderer mounts it, and `nav`, in the entity header
  when `presentation="entity"`; other presentations print `title` and `subtitle`;
- do not model lists (for example doctor departments with type badges) as multiple `GridViewFact`
  rows or raw HTML in `facts.value`; use `content` → `GridViewTemplate(mode="file")`;
- simple pages (department summary title only) use `entity` without `content` and without `facts`.

Doctor page example:

```text
blocks:
  doctor_header  GridViewHeader(presentation="entity", nav="back_nav",
                   entity={title, subtitle}, content="doctor_aside")
  doctor_aside   GridViewTemplate(mode="file", template="dashboard/doctors/_header_aside.html", …)
  back_nav       GridViewNav(presentation="back", items=[…])
```

```python
@dataclass(frozen=True, slots=True, kw_only=True)
class GridViewToolbar(GridViewBlockBase):
    type: Literal["toolbar"] = "toolbar"
    presentation: Literal["default", "compact", "panel"] = "default"  # density only, not placement
    search: GridViewSearch | None = None
    filters: str | None = None
    clear_all: bool = True
    reload: bool = False
    counters: tuple[GridViewCounter, ...] = ()
    actions: str | None = None
    target: str | None = None

@dataclass(frozen=True, slots=True)
class GridViewCounter:
    id: str
    label: str
    value: str | int | float
    tone: Literal["", "muted", "success", "warning", "danger"] = ""
    field: str | None = None
    total: int | None = None
    server_only: bool = False
```

Toolbar rules:

- one contract `GridViewToolbar`, always mounted as a layout block; `presentation` is **density
  only** (`default`/`compact`/`panel`), never placement;
- `filters` references a `GridViewFilters` block id;
- `actions` references a `GridViewActions` block id;
- `target=None` → page-wide: host applies filter/search state to KPI, cards, charts, and tables
  together;
- `target="block_id"` → binds search / preferences / export to that one table (or chart) block;
- to reproduce the old in-table chrome, place the toolbar and its table in a `table-card` area and
  set `target="<table_id>"`; the package preset fuses them into one card;
- **search is single-source per table (XOR):** a table may be the `target`/`bind` of at most one
  toolbar search; the validator raises an **error** (not a warning) on a second search bound to the
  same table;
- co-location in one area is visual only; binding is always explicit via `target`/`bind`.
- `clear_all` toggles the built-in "clear all filters and search" action; `reload` toggles a reload
  action.
- `GridViewCounter.field` is the row-count selector disambiguator for toolbar counters (see
  Django host extensions); `total` is an optional denominator for `n/total` display; `server_only`
  marks counters the host renders (not client-updated).

Multi-table pages:

- a page may contain multiple `GridViewTable` blocks; each table that needs its own chrome gets a
  toolbar in a `table-card` area with `target="<that_table_id>"`;
- `target="table_a"` scopes smart search, saved searches, and export bind to that table only;
  another table on the same page is unaffected unless the host deliberately shares state;
- one fused table:

```text
layout root (stack):
  area table_records (type=table-card):
    blocks = [toolbar_records, records_table]   # toolbar_records.target=records_table
  summary_table                                  # no toolbar → no chrome
```

- two independently scoped tables:

```text
layout root (stack):
  area card_a (type=table-card): [toolbar_a, table_a]   # toolbar_a.target=table_a
  area card_b (type=table-card): [toolbar_b, table_b]   # toolbar_b.target=table_b
```

- page-wide chrome: one root toolbar with `target=None`; host applies its filter/search state to
  every block sharing that loader (typical department summary);
- a table with no chrome at all: simply no toolbar targets it;
- multi-tab pages: each tab area may contain its own `table-card` area (toolbar + table);
- spec does not auto-wire filter propagation; host `page_data` decides whether `table_b` ignores
  `toolbar_a` filter state or reads separate params.

## Filters

### Mental model — three channels

```text
Page filters     GridViewFilters block  →  URL params (?period=…)     →  host filters queryset
Column filters   GridViewColumn.filter  →  col_q JSON                 →  client/server row match
Search           GridViewSearch         →  URL q                      →  NOT a filter (smart/text)
```

`GridViewSpec` describes UI + state shape only. **Host `page_data` applies page filters** to
querysets and passes resulting `rows` / chart `data` into blocks. The renderer draws widgets and
syncs URL; it does not filter ORM data.

### Page filter block — schema + state

`GridViewFilters` is always a separate block in `spec.blocks`. Toolbar references it by id.

- **`schema`** — filter definitions (what widgets exist, their options, types). Built by host at
  render time from ORM/reference data. Stable across requests except when option lists change.
- **`state`** — current user selection. Comes from `request.GET` / host normalization into
  `GridViewFilterState.values`, keyed by `GridViewFilter.id`.

Example (period multiselect on doctor page):

```python
GridViewFilters(
    id="page_filters",
    schema=(
        GridViewFilter(
            id="period",
            label="Period",
            param="period",
            type="multiselect",
            select_all=True,
            options=(
                GridViewFilterOption(value="2024", label="2024", children=(
                    GridViewFilterOption(value="2024-01", label="January"),
                )),
            ),
        ),
    ),
    state=GridViewFilterState(values={"period": ("2024-01", "2024-02")}),
)
```

Mounted in UI via a layout-block `GridViewToolbar(filters="page_filters", target=…)`.

`GridViewFilters.presentation` controls only **where the whole filter bar renders**
(`toolbar`, `inline`, `panel`, `drawer`). This is filter-bar placement, not a `GridViewToolbar`
block type. Individual filters have no `presentation` field; widget comes from `GridViewFilter.type`.

No period-specific fields. No `behavior`. No separate `option_groups`.

```python
GridViewFilterValue = str | int | float | bool | tuple[str, ...] | SetFilterModel  # SetFilterModel for type=set only

@dataclass(frozen=True, slots=True, kw_only=True)
class GridViewFilters(GridViewBlockBase):
    type: Literal["filters"] = "filters"
    presentation: Literal["toolbar", "inline", "panel", "drawer"] = "toolbar"
    schema: tuple[GridViewFilter, ...] = ()
    state: GridViewFilterState = field(default_factory=GridViewFilterState)
    target: str | None = None  # None = page-wide; block id = scoped to that table/chart
    auto_apply: bool = True
    navigate_on_change: bool = True
    fragment_endpoint: str = ""
    fragment_target: str = ""
    fragment_swap: str = "outerHTML"
    facets: bool = False  # True → exclude-own facet recomputation (see filtering/facets.md)
    facets_refresh_mode: Literal["spec", "in_place"] = "spec"
    facet_params: tuple[str, ...] = ()
    facets_endpoint: str = ""
    drawer_layout: Literal["compact", "workspace"] = "compact"
    drawer_sections: tuple[GridViewFilterDrawerSection, ...] = ()
    drawer_search: bool = True

@dataclass(frozen=True, slots=True)
class GridViewFilter:
    id: str
    label: str
    param: str
    type: Literal[
        "text",
        "number",
        "number_range",
        "select",
        "grouped_select",
        "multiselect",
        "set",
        "date",
        "date_range",
        "boolean",
    ]
    scope: Literal["server", "client"] = "server"
    options: tuple[GridViewFilterOption, ...] = ()
    options_endpoint: str = ""
    placeholder: str = ""
    select_all: bool = False
    select_all_label: str = ""
    select_all_value: str = "__all__"
    all_exclusive: bool = False
    presets: GridViewSetPresets = field(default_factory=GridViewSetPresets)
    default: GridViewFilterValue | None = None
    drawer_control: Literal["default", "checklist", "tree", "range", "toggle"] = "default"

@dataclass(frozen=True, slots=True)
class GridViewFilterDrawerSection:
    id: str
    label: str
    filter_ids: tuple[str, ...]
    searchable: bool = False
    list_size: Literal["sm", "md", "lg"] = "md"
    panel: Literal["filters", "settings"] = "filters"

@dataclass(frozen=True, slots=True)
class GridViewFilterOption:
    value: str
    label: str
    children: tuple[GridViewFilterOption, ...] = ()
    exclusive: bool = False
    meta: Mapping[str, JsonValue] = field(default_factory=dict)
    count: int | None = None       # rows matching the option in the filtered table
    disabled: bool = False

@dataclass(frozen=True, slots=True)
class GridViewSetPresets:
    select_all: bool = True
    empty: bool = False
    non_empty: bool = False
    auto_empty: bool = True

@dataclass(frozen=True, slots=True)
class GridViewFilterState:
    values: Mapping[str, GridViewFilterValue] = field(default_factory=dict)
```

`SetFilterModel` is the shared checklist state for `type="set"` (TS: `filter-engine.SetFilterModel`; in Python the
query plan holds it as a `Term`, and a list cell always matches by any of its items):

```python
SetFilterModel = (
    {"mode": Literal["empty", "non_empty"], "match": FilterMatch}
    | {"values": list[str], "match": FilterMatch}
)
```

`GridViewFilters.fragment_*` control HTMX partial refresh of the filter bar/table on change;
`facets=True` enables exclude-own facet recomputation (see [filtering/facets.md](../filtering/facets.md)).

### Filter types — static vs dynamic

| `type` | Options from | State in | Typical use |
|---|---|---|---|
| `select` | host `options` (fixed) | `GridViewFilterState` → `str` | one period year |
| `grouped_select` | host `options` + `children` groups | `GridViewFilterState` → `str` | one value from a grouped list |
| `multiselect` | host `options` + `children` groups | `GridViewFilterState` → `tuple[str,…]` | period checklist in page toolbar |
| `set` | row scan or `options_endpoint` | `col_q` → `SetFilterModel` | column checklist, AG-Grid set filter |
| `text`, `number`, … | n/a | `GridViewFilterState` → scalar | free input in page toolbar |

**Decision rule:**

- options known **before render** from host DB/reference → `select` or `multiselect` inside
  `GridViewFilters.schema`;
- options derived **from cell values** in a table column → `set` on `GridViewColumn.filter`;
- same `GridViewFilter` dataclass in both places; **transport differs** (URL param vs `col_q`).

`select` vs `multiselect`: one value vs many. Both use a fixed host option list. Not the same as
`set` (dynamic values + optional Empty/Non-empty via `GridViewSetPresets`).

`set`-only fields: `presets.select_all`, `presets.empty`, `presets.non_empty`, `presets.auto_empty`,
`options_endpoint`. `select_all` / `all_exclusive` on the filter root apply to `multiselect` page
filters. `GridViewFilterOption.exclusive=True` = solo option. Flat options when `children=()`;
groups/tree when `children` is non-empty.

### Column filter (same schema, different channel)

```python
GridViewColumn(
    id="pkg",
    field="package",
    filter=GridViewFilter(
        id="pkg",
        param="package",  # column key in col_q
        type="set",
        label="Package",
        presets=GridViewSetPresets(select_all=True, empty=True, non_empty=True, auto_empty=True),
    ),
)
```

Renderer uses shared `SetFilterPanel` / `filter-engine` for `type="set"`. State never goes into
`GridViewFilters.state`.

### Wiring — how filters attach to blocks

```text
spec.blocks:
  page_filters     GridViewFilters(schema, state, target=records_table|None)
  page_toolbar     GridViewToolbar(filters="page_filters", target=records_table|None)
  records_table    GridViewTable(columns=[…filter=set…])
  dept_charts      GridViewCharts(filters="page_filters")   # binds chart refresh

spec.layout:
  root area (type=table-card): [page_toolbar, records_table]
```

| Ref | Meaning |
|---|---|
| `toolbar.filters="<filters_block_id>"` | mount that `GridViewFilters` block in this toolbar |
| `charts.filters="<filters_block_id>"` | binds chart client-refresh to that filter block; renderer wires the dependency, host supplies initial `data` |
| `column.filter=GridViewFilter(…)` | per-column widget in `<thead>`, state in `col_q` |
| no ref on table | table does not own page filters; inherits filtered `rows` from host |

Filter scope is **explicit** on `GridViewFilters.target` (`None` = page-wide; block id =
table/chart-bound). Scope is never inherited implicitly from a referencing toolbar. Host `page_data` enforces
the mapping. A `GridViewFilters` block may be mounted via `toolbar.filters` or rendered inline
(`presentation="inline"`); scope comes from `target` either way. If both a toolbar `target` and the
filter block `target` are set, they must agree (validator error on mismatch).

Doctor page: `page_filters.target=records_table`, toolbar `target=records_table`, no toolbar in a
`table-card` area means no in-card chrome unless intended.
Department summary: `page_filters.target=None`; host applies state to KPI/cards/charts/tables.

### Search vs filter (three concerns)

```text
1. Toolbar search    GridViewSearch on a toolbar — q param; one search per table (XOR)
2. Page filters      GridViewFilters (target=None or block id)
3. Column filter     GridViewColumn.filter — col_q
```

`GridViewTable.search_mode` declares the *scope* of the single bound search
(`global`/`toolbar`/`column`/`disabled`), not a second search surface. `global` renders the
bound toolbar search input and the column filter controls, `toolbar` only the search input,
`column` only the column filter controls, `disabled` neither. A table is the search `target`/
`bind` of at most one toolbar (validator **error** otherwise). Search is not a filter.

Search is not a filter:

```python
@dataclass(frozen=True, slots=True)
class GridViewSearch:
    param: str = "q"
    value: str = ""
    placeholder: str = ""
    backend: Literal["server", "ag_grid", "client"] = "server"
    mode: Literal["simple", "smart"] = "smart"
    bind: str | None = None
    saved: bool = True
    compact: bool = True
```

`bind` defaults to `GridViewToolbar.target` when search lives on a toolbar. `backend="client"`
runs filtering in the browser (no server round-trip); `"server"` defers to the host queryset and
`"ag_grid"` delegates to the AG-Grid data source.

## Actions and Table Settings

```python
@dataclass(frozen=True, slots=True, kw_only=True)
class GridViewActions(GridViewBlockBase):
    type: Literal["actions"] = "actions"
    presentation: Literal["inline", "menu", "split", "compact"] = "inline"
    items: tuple[GridViewAction, ...] = ()

@dataclass(frozen=True, slots=True, kw_only=True)
class GridViewActionBase:
    id: str
    type: str
    label: str = ""
    icon: str = ""
    variant: Literal["default", "primary", "ghost", "segment", "soft", "shadow"] = "default"
    tone: GridViewSemanticTone = ""
    target: str = ""
    disabled: bool = False
    reason: str = ""
    params: Mapping[str, JsonValue] = field(default_factory=dict)
    confirm: GridViewConfirmConfig | str | None = None

@dataclass(frozen=True, slots=True, kw_only=True)
class GridViewExportAction(GridViewActionBase):
    type: Literal["export"] = "export"
    format: Literal["pdf", "xlsx", "csv"] = "xlsx"
    endpoint: str = ""
    include_state: bool = True

@dataclass(frozen=True, slots=True, kw_only=True)
class GridViewOverlayAction(GridViewActionBase):
    type: Literal["overlay"] = "overlay"
    overlay: str = ""

@dataclass(frozen=True, slots=True, kw_only=True)
class GridViewLinkAction(GridViewActionBase):
    type: Literal["link"] = "link"
    href: str = ""
    method: Literal["get", "post"] = "get"

@dataclass(frozen=True, slots=True, kw_only=True)
class GridViewButtonAction(GridViewActionBase):
    type: Literal["button"] = "button"
    action: str = ""

@dataclass(frozen=True, slots=True, kw_only=True)
class GridViewSelectAction(GridViewActionBase):
    type: Literal["select"] = "select"
    action: str = ""
    button_label: str = ""
    options: tuple[GridViewSelectOption, ...] = ()   # value + label
    default: str | int | None = None

@dataclass(frozen=True, slots=True, kw_only=True)
class GridViewMenuAction(GridViewActionBase):
    type: Literal["menu"] = "menu"
    items: tuple["GridViewAction", ...] = ()

GridViewAction = (
    GridViewExportAction
    | GridViewOverlayAction
    | GridViewLinkAction
    | GridViewButtonAction
    | GridViewSelectAction
    | GridViewMenuAction
)
```

Concrete action classes keep the `Action` suffix. Passive config objects do not.

Action rules:

- `GridViewExportAction` is the export contract;
- table settings are declared on `GridViewTable.settings`, not as a separate action type;
- the table/table-toolbar renderer shows settings UI when `GridViewTable.settings` is set;
- settings gear placement is renderer-owned; `GridViewButtonAction(action="table_settings")` is not a supported action;
- `GridViewOverlayAction(overlay="overlay_id")` is the trigger for overlays;
- permissions are resolved by the host before spec creation: omit, disable, or explain actions.

## Table

```python
@dataclass(frozen=True, slots=True, kw_only=True)
class GridViewTable(GridViewBlockBase):
    type: Literal["table"] = "table"
    backend: Literal["simple", "ag_grid"] = "simple"
    columns: tuple[GridViewColumn, ...] = ()
    column_source: GridViewColumnSource | None = None   # runtime/dynamic columns
    rows: tuple[Mapping[str, JsonValue], ...] = ()
    datasource: GridViewDataSource | None = None
    header: GridViewTableHeader = field(default_factory=GridViewTableHeader)
    search_mode: Literal["global", "toolbar", "column", "disabled"] = "global"
    sort: GridViewSortState = field(default_factory=GridViewSortState)
    settings: GridViewTableSettings | None = None
    edit: GridViewTableEdit | None = None
    assets: tuple[GridViewTemplateAsset, ...] = ()
    row_action: GridViewAction | None = None
    # promoted simple-table behaviors (typed, not a config bag):
    footer: GridViewTableFooter | None = None
    empty_message: str = ""
    per_page: int = 0
    pagination: GridViewTablePagination | None = None
    striped: bool = False
    hide_sole_section_header: bool = True
    # rare/back-end-specific options use the inherited `extra` bag (documented keys)

@dataclass(frozen=True, slots=True)
class GridViewTablePagination:
    """Server or client paging for simple tables (``backend=simple``)."""

    page: int = 1
    page_size: int = 25
    total: int = 0
    mode: Literal["server", "client", "fragment"] = "server"
    page_param: str = "page"
    page_size_param: str = "page_size"
    fragment_endpoint: str = ""
    fragment_target: str = ""
    fragment_swap: str = "outerHTML"
    page_endpoint: str = ""
    page_size_options: tuple[int, ...] = ()

@dataclass(frozen=True, slots=True)
class GridViewTableFooter:
    row: bool = False
    label: str = ""
    label_span: int = 0

@dataclass(frozen=True, slots=True)
class GridViewSort:
    column: str
    direction: Literal["asc", "desc"] = "asc"

@dataclass(frozen=True, slots=True)
class GridViewSortState:
    by: tuple[GridViewSort, ...] = ()   # multi-sort, URL-synced (?sort=col:asc,col2:desc)

@dataclass(frozen=True, slots=True)
class GridViewColumnSource:
    endpoint: str
    method: Literal["get", "post"] = "get"
    depends_on: tuple[str, ...] = ()    # filter ids that trigger a column refetch
    params: Mapping[str, JsonValue] = field(default_factory=dict)
    anchor: str = ""                    # static column id after which dynamic columns insert

@dataclass(frozen=True, slots=True)
class GridViewTableEdit:
    mode: Literal["cell", "row"] = "cell"
    commit_endpoint: str = ""           # server commit (XOR with commit_callback)
    commit_callback: str = ""           # host-registered JS hook id; package owns the edit UI
    confirm: bool = False               # simple backend, row mode: Edit/Done lifecycle

@dataclass(frozen=True, slots=True)
class GridViewTableHeader:
    groups: tuple[GridViewColumnGroup, ...] = ()
    groups_order: tuple[str, ...] = ()

@dataclass(frozen=True, slots=True)
class GridViewColumnGroup:
    id: str
    label: str
    columns: tuple[str, ...] = ()

@dataclass(frozen=True, slots=True)
class GridViewColumn:
    id: str
    label: str
    field: str = ""
    type: Literal["text", "number", "currency", "date", "datetime", "boolean", "link"] = "text"
    renderer: str = ""                  # built-in (badge/tag/link/money/…) or registered id
    width: str = ""
    min_width: str = ""
    align: Literal["", "left", "center", "right"] = ""
    sortable: bool = True
    searchable: bool = True
    exportable: bool = True
    wrap: bool = False
    menu_group: str = ""
    editable: bool = False              # see GridViewTableEdit
    editor: GridViewEditor | None = None  # text|number|select|checkbox|date; default follows `type`
    filter: GridViewFilter | None = None
    hidden: bool = False
    pinned: Literal["", "left", "right"] = ""
    extra: Mapping[str, JsonValue] = field(default_factory=dict)
    currency_formatter: CurrencyFormatter | None = None    # default: GridViewConfig.currency_formatter
    date_time_formatter: DateTimeFormatter | None = None

@dataclass(frozen=True, slots=True)
class GridViewEditor:
    type: Literal["text", "number", "select", "checkbox", "date"] = "text"
    options: tuple[GridViewSelectOption, ...] = ()   # required for type="select"
    display_field: str = ""
    empty_label: str = ""
    placeholder: str = ""
    validators: tuple[GridViewValidator, ...] = ()

@dataclass(frozen=True, slots=True)
class GridViewDataSource:
    endpoint: str
    method: Literal["get", "post"] = "get"
    params: Mapping[str, JsonValue] = field(default_factory=dict)
    row_id: str = "id"

GridViewTableSettingsSurface = Literal["drawer", "modal"]
GridViewTableSettings = tuple[GridViewTableSettingsSurface, ...]
```

Backends:

- `simple`: server-rendered table;
- `ag_grid`: AG-Grid backend/API.

Table data rules:

- `rows` is inline table data for server/simple render;
- `datasource` describes a table row API for AG-Grid or remote table data;
- `column_source` returns dynamic columns at runtime (e.g. per-tier price columns): renderer
  refetches when a `depends_on` filter changes and merges them at `anchor`. Dynamic columns must use
  **stable ids** so column layouts and presets survive filter changes — unknown/absent ids are
  ignored, never fatal;
- `datasource`/`column_source` are not lazy loading: lazy controls block rendering timing;
- `GridViewTable.settings` selects its explicit column-settings surfaces: `("drawer",)`,
  `("modal",)`, or both. `None` renders no settings surface;
- `header` describes `<thead>` grouping only (`GridViewColumnGroup`); not a toolbar;
- **there is no table-owned toolbar field**; in-card chrome is a `table-card` area with a toolbar
  whose `target=this_table_id` (see Toolbar section);
- `search_mode` declares the scope of the single bound toolbar search
  (`global`/`toolbar`/`column`/`disabled`); it is not a second search surface;
- `sort` is URL-synced multi-sort state, symmetric to `GridViewFilterState`;
- **editing**: set `edit=GridViewTableEdit(...)` and mark `GridViewColumn.editable=True`. The package
  owns the editor widget on both backends (`GridViewColumn.editor`, or derived from `column.type`),
  browser validation, and CSS; the host only validates and persists via `commit_endpoint` (server)
  or `commit_callback` (registered JS hook). One commit covers one row: `mode="cell"` commits one
  column, `mode="row"` commits every changed column of the row, and the host may answer with the
  saved `row`. Both backends commit through `commitRowChanges` in `grid-view/table-edit.ts`; see
  [Inline editing](../tables/editing.md). This replaces passing inline edit JS through
  `GridViewTable.assets` (host-only exception);
- **cell rendering**: `GridViewColumn.renderer` names a built-in package renderer or a host-registered
  renderer id (registry, like editors/validators) — never inline JS. Raw template-per-cell columns
  are deferred; use a `GridViewTemplate` block or `assets` only as a documented domain exception;
- `GridViewColumn.filter` reuses `GridViewFilter` schema; `type="set"` uses `SetFilterModel` in `col_q`;
- `assets` loads host/domain JS/CSS tied to this table context only when no typed contract fits
  (documented exception, not the default);
- promoted behaviors are typed fields (`footer`, `empty_message`, `per_page`, `striped`); rare options
  live in `extra` with documented keys (see Typing Boundaries).

Canonical flow:

```text
GridViewSpec -> renderer/export
```

The renderer resolves a spec into an internal state object (`render/context.py`):

```python
@dataclass(frozen=True, slots=True)
class GridViewRenderContext:
    spec: GridViewSpec
    blocks: Mapping[str, GridViewResolvedBlock]
    assets: GridViewAssetPlan
    tab_panes: Mapping[str, TabPaneState] = field(default_factory=dict)
```

`GridViewRenderContext` is not public page contract.

## Content Blocks

```python
@dataclass(frozen=True, slots=True, kw_only=True)
class GridViewCharts(GridViewBlockBase):
    type: Literal["charts"] = "charts"
    charts: tuple[GridViewChart, ...]
    presentation: Literal["grid", "stack", "tabs", "single"] = "grid"
    filters: str | None = None

@dataclass(frozen=True, slots=True)
class GridViewChart:
    id: str
    type: Literal["bar", "line", "pie", "donut", "area", "scatter"] = "bar"
    title: str = ""
    x: str = ""
    y: tuple[str, ...] = ()
    data: tuple[Mapping[str, JsonValue], ...] = ()
    options: Mapping[str, JsonValue] = field(default_factory=dict)
```

Charts rules:

- `GridViewCharts` has no toolbar block; page controls live in layout `GridViewToolbar`;
- optional `filters` references the same `GridViewFilters` block id as the page toolbar for
  documentation/validation; host still supplies filtered `data` in `page_data`;
- client-side chart refresh follows the same page filter/search state as the spec's first
  simple table. That primary table re-renders sibling static charts from its currently-visible
  rows; later summary tables in the same spec do not overwrite those charts. There is no
  per-chart filter binding.
- `GridViewChart.options` is not an open bag: only the keys below are documented, and the validator
  rejects any other key when `strict_unknown_config=True`.

Documented `GridViewChart.options` keys:

| Key | Type | Notes |
|---|---|---|
| `series` | `list[{key, label?, color?, series_type?}]` | Multi-series bar/line |
| `label_key` | `str` | pie/donut label field |
| `value_key` | `str` | pie/donut value field |
| `group_by` | `str` | Group rows before aggregate; with `series`/`y`, each series is aggregated per group |
| `aggregate` | `KpiAggregate` | `count` \| `sum` \| `avg` \| `min` \| `max`; pie and donut only `sum` |
| `height` | `int` | Chart height px |
| `orientation` | `"vertical"` \| `"horizontal"` | Bar orientation |
| `stacked` | `bool` | Stacked series |
| `data_source` | `"static"` \| `"grid_filtered"` | Bind mode; defaults to `grid_filtered` when the parent `GridViewCharts.filters` is set, else `static`. Explicit value wins. |
| `overlay` | `{title, value, tone?}` | Center annotation |
| `pie_variant` | `"center-total"` | Total inside the ring |
| `tooltip_kind` | `"packages"` | Package-tariff tooltip |
| `y_axis_format` | `str` | `number` \| `percent` \| `symbol` |
| `y_axis_symbol` | `str` | with `y_axis_format=symbol` |
| `echarts_theme` | `str` | runtime default `auto` (follows `<html data-theme>`) |

`ChartRuntimeConfig.bind` is built by renderer from `x`, `y`, `data`, and `options`; never stored in
the public spec.

```python
@dataclass(frozen=True, slots=True, kw_only=True)
class GridViewKpi(GridViewBlockBase):
    type: Literal["kpi"] = "kpi"
    items: tuple[KpiSpec, ...]
    presentation: Literal["strip", "cards", "compact"] = "strip"

@dataclass(frozen=True, slots=True)
class KpiSpec:
    label: str
    format: ColumnFormat = ColumnFormat.NUMBER          # text | number | currency | percent
    aggregate: KpiAggregate = KpiAggregate.COUNT
    column_key: str | None = None
    tone: Literal["default", "muted", "success", "warning", "danger"] = "default"
    icon: str | None = None
    value: str | int | float | None = None              # precomputed value; overrides aggregate
    currency_formatter: CurrencyFormatter | None = None  # default: GridViewConfig.currency_formatter

@dataclass(frozen=True, slots=True, kw_only=True)
class GridViewCards(GridViewBlockBase):
    type: Literal["cards"] = "cards"
    cards: tuple[GridViewCard, ...]
    presentation: Literal["list", "grid", "tiles", "panel"] = "grid"

@dataclass(frozen=True, slots=True)
class GridViewCard:
    id: str
    title: str = ""
    subtitle: str = ""
    value: str = ""
    href: str = ""
    icon: str = ""
    tone: Literal["", "default", "muted", "primary", "success", "warning", "danger"] = ""
    meta: Mapping[str, JsonValue] = field(default_factory=dict)
```

Cards rules:

- `GridViewCard` is a resolved card (title/value/href), not a row-key template;
- `GridViewCards.presentation`: `grid` \| `list` \| `tiles` \| `panel`;
- `GridViewCards` may set `extra.columns` for grid column count;
- host resolves row data into `GridViewCard` instances in `page_data` before spec creation.

### Images and galleries

Two typed blocks plus one built-in cell renderer cover all image needs (product media,
document previews) without falling back to `GridViewTemplate`:

- `GridViewGallery` — a collection of images (carousel/grid/masonry/filmstrip, optional lightbox);
- `GridViewImage` — one standalone image (hero, section banner, logo);
- column `renderer="image"` — a thumbnail inside a table cell (most common case).

```python
@dataclass(frozen=True, slots=True)
class GridViewImageVariant:
    url: str
    width: int = 0
    height: int = 0
    media: str = ""                    # responsive srcset / media-query hint

@dataclass(frozen=True, slots=True)
class GridViewImageSource:
    id: str
    url: str = ""                      # resolved URL — host fills it in page_data
    alt: str = ""
    thumb: str = ""                    # optional separate thumbnail URL
    variants: tuple[GridViewImageVariant, ...] = ()   # responsive srcset
    width: int = 0
    height: int = 0
    href: str = ""                     # click / zoom target
    meta: Mapping[str, JsonValue] = field(default_factory=dict)

@dataclass(frozen=True, slots=True, kw_only=True)
class GridViewGallery(GridViewBlockBase):
    type: Literal["gallery"] = "gallery"
    images: tuple[GridViewImageSource, ...] = ()
    datasource: GridViewDataSource | None = None       # lazy-load images by id
    presentation: Literal["grid", "carousel", "masonry", "filmstrip"] = "grid"
    columns: int = 0                   # 0 = preset-driven
    aspect: str = ""                   # "1/1", "4/3" — token allowlist
    lightbox: bool = True

@dataclass(frozen=True, slots=True, kw_only=True)
class GridViewImage(GridViewBlockBase):
    type: Literal["image"] = "image"
    image: GridViewImageSource
    fit: Literal["cover", "contain", "fill"] = "cover"
    aspect: str = ""                   # token allowlist
```

Image rules:

- **Backend-agnostic, host-builder model.** The spec carries only resolved `url`/`thumb`/`variants`
  (and ids). The image backend (local media, S3, Cloudflare Images, a vendor CDN, thumbor, …) is a
  **host concern**: a host-side builder converts a domain object (e.g. a catalog product) into
  `GridViewImageSource` at `page_data` time. The package never imports a storage backend and the
  contract holds no provider/registry id for images.
- **No callables/ORM/Storage in the spec** — only JSON-serializable URLs, ids, and `meta`.
- **Lazy galleries:** leave `images` empty and set `datasource.endpoint`; the host returns a
  `GridViewImageSource[]` payload (schema known, data lazy — same pattern as tables/charts).
- **Responsive output** comes from `variants` (rendered to `srcset`) or a single `url` + `thumb`.
- `aspect`/`columns` use the token allowlist; gallery/lightbox CSS belongs to the package (`--cm-z-lightbox`), host owns only domain tokens.
- **Lightbox runtime** ships in `gridviewspec.min.js` (`initGalleryBlocks`). `lightbox=True` does not add a pip/npm dependency. Hosts may listen to `gridview:gallery-open` / `gridview:gallery-close`.
- For an in-grid thumbnail use `GridViewColumn(renderer="image")` with `extra` keys
  (`thumb_field`, `size`) instead of a `GridViewGallery` block.

**Pattern A — typed blocks (preferred when structure is regular):**

```text
blocks:
  period_tabs   GridViewTabs(tabs=[
    GridViewTab(id="t1", label="2024", area="area_2024"),
    GridViewTab(id="t2", label="2025", area="area_2025"),
  ])
  cards_2024    GridViewCards(cards=(…resolved from row group…))
  cards_2025    GridViewCards(cards=(…))

layout:
  root.blocks = [period_tabs]
  area_2024.blocks = [cards_2024]
  area_2025.blocks = [cards_2025]
```

Host maps each tab value to a `GridViewTab.area` id and each card group to a `GridViewCards` block.

**Pattern B — template (preferred for dense custom markup):**

```text
blocks:
  card_groups   GridViewTemplate(mode="file", template="…/card_groups.html", context={tabs, groups})
layout:
  root.blocks = [card_groups]
```

**Pattern C — typed `GridViewCardGroups` (grouped KPI / count strips):**

```python
@dataclass(frozen=True, slots=True, kw_only=True)
class GridViewCardGroups(GridViewBlockBase):
    type: Literal["card_groups"] = "card_groups"
    groups: tuple[GridViewCardGroup, ...] = ()

@dataclass(frozen=True, slots=True)
class GridViewCardGroup:
    id: str
    title: str = ""
    tone: KpiTone = "default"
    items: tuple[str, ...] = ()
    count: str | int = 0
    empty_message: str = "—"
```

Use Pattern C when groups are structured label/count/tone strips with a fixed schema. Use Pattern B
when groups contain arbitrary item HTML, counts, or tones that are not worth a generic card
contract.

```python
@dataclass(frozen=True, slots=True, kw_only=True)
class GridViewTabs(GridViewBlockBase):
    type: Literal["tabs"] = "tabs"
    tabs: tuple[GridViewTab, ...]
    presentation: Literal["tabs", "segmented", "pills"] = "tabs"

@dataclass(frozen=True, slots=True)
class GridViewTab:
    id: str
    label: str
    area: str = ""
    block: str = ""
    active: bool = False
    disabled: bool = False
    badge: str = ""
    badge_tone: GridViewSemanticTone = ""

@dataclass(frozen=True, slots=True, kw_only=True)
class GridViewNav(GridViewBlockBase):
    type: Literal["nav"] = "nav"
    presentation: Literal["breadcrumbs", "tabs", "sidebar", "menu", "back", "tree"] = "menu"
    items: tuple[GridViewNavItem, ...] = ()
    levels: tuple[GridViewNavLevel, ...] = ()        # tree only: per-level type, counts, drag and drop
    search_placeholder: str = ""
    allow_create: bool = False
    saved_searches: bool = False

@dataclass(frozen=True, slots=True)
class GridViewNavItem:
    id: str
    label: str
    href: str = ""                      # relative, http, https, mailto, or tel; others fail validation
    icon: str = ""
    active: bool = False
    disabled: bool = False
    count: int | None = None
    type: str = ""
    parent_id: str | None = None
    children: tuple[GridViewNavItem, ...] = ()
    extra: Mapping[str, JsonValue] = field(default_factory=dict)

@dataclass(frozen=True, slots=True, kw_only=True)
class GridViewContent(GridViewBlockBase):
    type: Literal["content"] = "content"
    role: Literal["text", "info", "formula", "empty", "warning", "callout", "banner"] = "text"
    body: str = ""
    tone: GridViewSemanticTone = ""
    dismissible: bool = False
```

Nav rules:

- page back/breadcrumbs use `GridViewNav` referenced by `GridViewHeader.nav` or placed in layout;
- `GridViewNav` is a generic navigation block (back, breadcrumbs, sidebar, menu, tree), not header-only.

Content rules:

- `callout` / `banner` use package `semantic-tones.css` (`cm-callout`, `cm-banner`, `cm-tone-*`);
- `extra.initial_hidden` + `GridViewButtonAction(action="show_content")` = variant A pseudo-toast;
- see [content-callout.md](../blocks/content-callout.md).

Tab rules:

- each tab references exactly one `area` or `block` id, never both;
- validator requires XOR: one of `area`, `block` is non-empty;
- complex tab content should use `area`;
- tabs do not embed blocks inline.

Form rule:

- GET/search/filter controls use `GridViewFilters`, never `GridViewForm`;
- declarative POST/edit forms use `GridViewForm` (below);
- only genuinely bespoke forms (multi-step wizards, host-specific calculators, complex uploads with
  custom UX) stay `GridViewTemplate`. `GridViewForm` and `GridViewTemplate` do not overlap:
  declarative typed form vs page-specific custom logic.

## Form

`GridViewForm` is a declarative, typed POST/edit form. Field widgets reuse the same vocabulary as
filters but the type is independent (`GridViewField`, not `GridViewFilter`). The package renders
accessible native controls, declared fieldsets, locale groups, values, help, and host-authoritative
errors. It does not own drafts, persistence, active-locale browser state, or widget instances.

```python
@dataclass(frozen=True, slots=True, kw_only=True)
class GridViewForm(GridViewBlockBase):
    type: Literal["form"] = "form"
    presentation: Literal["stack", "inline", "grid", "panel"] = "stack"
    fields: tuple[GridViewField, ...] = ()
    fieldsets: tuple[GridViewFieldset, ...] = ()     # optional grouping/layout
    values: Mapping[str, JsonValue] = field(default_factory=dict)
    errors: Mapping[str, tuple[str, ...]] = field(default_factory=dict)  # host-authoritative
    translations: GridViewTranslationEnvelope | None = None
    submit: GridViewAction | None = None
    method: Literal["get", "post"] = "post"
    endpoint: str = ""

@dataclass(frozen=True, slots=True)
class GridViewField:
    name: str
    label: str = ""
    type: Literal[
        "text", "textarea", "number", "select", "multiselect",
        "date", "date_range", "boolean", "file",
    ] = "text"
    localized: bool = False
    widget: str = ""
    options: tuple[GridViewFilterOption, ...] = ()   # reuse option shape
    required: bool = False
    default: JsonValue | None = None
    placeholder: str = ""
    help: str = ""
    validators: tuple[GridViewValidator, ...] = ()
    visible_when: GridViewFieldCondition | None = None  # conditional visibility
    extra: Mapping[str, JsonValue] = field(default_factory=dict)

@dataclass(frozen=True, slots=True)
class GridViewFieldset:
    id: str
    label: str = ""
    fields: tuple[str, ...] = ()        # GridViewField.name refs
    columns: int = 1

@dataclass(frozen=True, slots=True)
class GridViewFieldCondition:
    field: str                          # other field name
    equals: JsonValue | None = None

@dataclass(frozen=True, slots=True)
class GridViewValidator:
    kind: Literal[
        "required", "email", "url", "number", "integer",
        "min", "max", "min_length", "max_length", "pattern", "domain", "custom",
    ]
    value: str | int | float | None = None   # bound (min/max/length); regex (pattern); allowed domains (domain)
    message: str = ""
    name: str = ""                            # server-side verifier id when kind="custom"
```

Form rules:

- validators are **declarative descriptors**, never inlined functions (serializable + LLM-safe);
- `kind="pattern"` carries a regex in `value` — this is the regexp validator (no separate `regexp`);
- `kind="domain"` validates a well-formed domain; optional `value` restricts to allowed domains;
- `kind="custom"` carries a server-side verifier id in `name`; it is metadata, not a browser registry hook;
- compatible validator descriptors map to native attributes (`required`, input type, bounds, length,
  and pattern); `domain` and named `custom` validators remain server-authoritative metadata;
- **host `errors` are authoritative** and the package does not execute validator JavaScript;
- a localized field requires a translation envelope whose declared locales, values, and errors are
  validated explicitly; locale-neutral field names are encoded as bracketed translation names;
- a non-empty `widget` is a safe capability token for one adjacent `data-cm-widget-slot`. The native
  control remains the fallback and the host owns enhancement, value synchronization, failure UI, and
  disposal.

## Template Block

`GridViewTemplate` is first-class trusted custom content.
It supports host template files and trusted raw HTML.

Purpose: it carries **page/host-specific logic and markup** that is deliberately not worth a
generic package contract (custom forms, modal bodies, dense one-off layouts, host JS/CSS hooks).
It is **not** an LLM authoring surface: LLM/A2UI may *reference* an existing `GridViewTemplate`
block by id, but must not author template files or raw HTML unless trusted policy explicitly allows
it. Reducing the amount of UI that escapes into `GridViewTemplate` is a host-refactor concern, not a
constraint on what the contract may express.

```python
@dataclass(frozen=True, slots=True)
class GridViewTemplateAsset:
    id: str = ""
    kind: Literal["script", "style", "module"] = "script"
    src: str = ""
    defer: bool = False
    module: bool = False

@dataclass(frozen=True, slots=True, kw_only=True)
class GridViewTemplate(GridViewBlockBase):
    type: Literal["template"] = "template"
    mode: Literal["file", "raw"] = "file"
    template: str = ""
    context: Mapping[str, JsonValue] = field(default_factory=dict)
    html: str = ""
    assets: tuple[GridViewTemplateAsset, ...] = ()
```

Host asset scopes (same `GridViewTemplateAsset` type, different mount point):

| Scope | Field | When to use |
|---|---|---|
| Whole page | `GridViewConfig.assets` | JS/CSS for the full page shell |
| Table block | `GridViewTable.assets` | behavior around one table (doctor dept inline edit) |
| Template block | `GridViewTemplate.assets` | JS/CSS for a custom fragment/modal body |

The renderer collects `GridViewConfig.assets` and `GridViewTable.assets`, dedupes by `asset.id`, and
emits script/style tags once. It does not emit `GridViewTemplate.assets`: declare the scripts of a
template block in `GridViewConfig.assets`, or load them in the host template. Package bundles still come from the build manifest, not from these fields.

Rules:

- default mode is `file`;
- `mode="file"` requires `template` and treats it as a trusted host template path;
- `mode="raw"` requires `html` and treats it as trusted raw HTML;
- `context` is used by file templates and may be ignored by raw HTML renderers;
- LLM/A2UI may request this capability, but must not invent raw Django templates or raw HTML
  unless policy explicitly allows trusted template/raw content.

Use it for:

- host-specific fragments;
- complex forms;
- existing partials;
- modal bodies;
- one-off content that should not become a generic package contract.

## Overlay

Overlay is behavior shell: modal/drawer/popover, trigger, size, close rules, lazy loading.

```python
@dataclass(frozen=True, slots=True, kw_only=True)
class GridViewOverlay(GridViewBlockBase):
    type: Literal["overlay"] = "overlay"
    presentation: Literal["modal", "drawer", "popover"] = "modal"
    spec: GridViewSpec | None = None
    content: str | None = None
    size: Literal["sm", "md", "lg", "xl", "fullscreen"] = "lg"
    close_on_backdrop: bool = True
    close_on_escape: bool = True
```

Rules:

- set one of `spec` / `content`; the validator rejects both together (`INVALID_OVERLAY`);
- use `content` as the id of a `GridViewTemplate` block from the same `spec.blocks`; the HTML renderer
  mounts it as the overlay body;
- `spec` holds a nested `GridViewSpec`. The validator checks it, and the bundled overlay template
  renders its layout as the dialog body;
- overlays are opened by `GridViewOverlayAction`, not by an embedded trigger contract;
- a lazy overlay replaces its placeholder with the HTML its endpoint returns.

## Style

```python
@dataclass(frozen=True, slots=True)
class GridViewStyle:
    width: Literal["", "auto", "full", "content"] = ""
    min_width: str = ""
    height: str = ""
    min_height: str = ""
    overflow: Literal["", "visible", "hidden", "auto"] = ""
    padding: Literal["", "none", "xs", "sm", "md", "lg"] = ""
    gap: Literal["", "none", "xs", "sm", "md", "lg"] = ""
    tone: Literal["", "default", "muted", "primary", "success", "warning", "danger"] = ""
    surface: Literal["", "none", "plain", "card", "panel"] = ""
    sticky: Literal["", "top", "bottom"] = ""

@dataclass(frozen=True, slots=True)
class GridViewTrustedStyle:
    css_vars: Mapping[str, str] = field(default_factory=dict)
```

Rules:

- area style controls placement/container constraints; the renderer applies `width`, `gap`, `padding`,
  and `surface` of an area as `cm-area-*` classes;
- block style describes block presentation on the wire; the bundled block templates do not read it;
- config is behavior, not sizing;
- style is token-based and LLM-safe;
- `min_width` and `min_height` are allowed because tables, sidebars, charts, and split
  layouts need lower bounds;
- no raw `custom_css` or `class_name` in the base contract;
- `GridViewTrustedStyle.css_vars` is host-only escape hatch, disabled for LLM/A2UI generation
  unless trusted policy allows it;
- host-specific structural styling should prefer `GridViewTemplate`, shell templates, or trusted renderer policy.

## Semantic UI (tones, callouts, actions)

Shared enum **`GridViewSemanticTone`**: `"" | default | info | success | warning | danger` (wire aliases
`error`→`danger`, `warn`→`warning`).

| Surface | Fields |
|---------|--------|
| `GridViewContent` | `role=callout\|banner`, `tone`, `title`, `dismissible` |
| `GridViewTab` | `badge_tone` |
| `GridViewActionBase` | `variant` (`default\|primary\|ghost\|segment\|soft\|shadow`), `tone`, `icon` |
| `GridViewColumn` (`period_pills`) | `extra.tone` |
| `GridViewTabs` | `extra.nav_variant=paired`, `extra.wrap_align` |

Package CSS: `frontend/styles/semantic-tones.css`. Hosts override via `--cm-tone-*` variables only.

Pseudo-toast (variant A): `GridViewContent.extra.initial_hidden` + `show_content` action — not a
fixed toast stack. MCP: `gridview_examples(case="semantic_ui")`.

## Lazy Loading

Lazy loading is not a block type. It is a rendering/loading strategy attached to
any block through `block.lazy`.

Two **separate** types are used — no single dual-role config (one-type-two-semantics is gone):

- `spec.config.lazy` → `GridViewLazyDefaults`: global enable switch + defaults only;
- `block.lazy` → `GridViewLazyBlock`: a real lazy block (endpoint required) + optional overrides.

Renderer ignores `block.lazy` unless `spec.config.lazy.enabled=True`.

```python
@dataclass(frozen=True, slots=True)
class GridViewLazyDefaults:
    enabled: bool = False                                    # global switch
    method: Literal["get", "post"] = "get"
    placeholder: Literal["skeleton", "spinner", "empty"] = "skeleton"
    mode: Literal["replace", "merge", "append"] = "replace"
    timeout_ms: int = 30000

@dataclass(frozen=True, slots=True)
class GridViewLazyBlock:
    endpoint: str                                            # required: presence = block is lazy
    trigger: Literal["load", "visible", "manual"] = "visible"
    params: Mapping[str, JsonValue] = field(default_factory=dict)
    method: Literal["get", "post"] | None = None             # None = inherit defaults
    placeholder: Literal["skeleton", "spinner", "empty"] | None = None
    mode: Literal["replace", "merge", "append"] | None = None
    timeout_ms: int | None = None
```

Field meaning:

- `spec.config.lazy.enabled`: global switch. If false, no lazy requests are made anywhere.
- `GridViewLazyDefaults.method` / `placeholder` / `mode` / `timeout_ms`: defaults inherited by blocks.
- `block.lazy` is `GridViewLazyBlock | None`: **presence** marks the block lazy (no `enabled` flag,
  no dual meaning); `endpoint` is required by the type.
- `block.lazy.method` / `placeholder` / `mode` / `timeout_ms` are `None`-defaulted overrides that fall
  back to `GridViewLazyDefaults`.

Runtime:

```text
render spec
  -> show block shell / placeholder
  -> JS calls the endpoint when the trigger fires (load | visible), with the page query string
  -> endpoint returns an HTML fragment
  -> JS replaces the placeholder with the fragment and boots the widgets in it
```

The runtime sends `method`, applies `timeout_ms`, and marks a failed placeholder with
`cm-lazy-error`. The response becomes page HTML, so the runtime requests only the page's own http(s)
origin and fails on a redirect to another origin. It does not start a `manual` trigger, does not send `params`, and always replaces:
`mode` is a wire field without a runtime effect. Put parameters in the `endpoint` query string.

Django endpoint security is not described by `GridViewSpec`: CSRF, auth, permissions,
and template allowlists live in the host endpoint.

`GridViewLazyResponse` is the typed response shape for headless hosts. The bundled Django view
returns HTML instead of this object, and the browser runtime does not read it.

```python
@dataclass(frozen=True, slots=True)
class GridViewLazyResponse:
    block_id: str
    state: Literal["loaded", "empty", "error"] = "loaded"
    html: str = ""
    block: GridViewBlock | None = None
    spec: GridViewSpec | None = None
    data: Mapping[str, JsonValue] = field(default_factory=dict)
    error: str = ""
    next_cursor: str = ""
```

## Config

```python
@dataclass(frozen=True, slots=True)
class GridViewConfig:
    htmx: bool = True
    template: str = ""
    assets: tuple[GridViewTemplateAsset, ...] = ()
    lazy: GridViewLazyDefaults = field(default_factory=GridViewLazyDefaults)
    page_state_scope: str = ""
    currency_formatter: CurrencyFormatter | None = None  # default for currency columns and KPI items
```

`template` names a host shell for the whole `GridViewSpec`. It is wire metadata for the host: the
package renderer always uses its own `spec.html`. For block-level custom content, use
`GridViewTemplate`.

Config rules:

- `GridViewConfig` controls renderer behavior only;
- package static bundles (`gridviewspec`, `gridviewspec-charts`, `gridviewspec-ag-grid`, …) are
  planned from block types (`render/block_registry.py`), not listed in `config.assets`;
- `config.assets` is for **page-wide** host JS/CSS that is not tied to one block (page init,
  layout helpers, styles spanning header+toolbar+tables);
- export is represented by `GridViewExportAction`;
- settings capabilities live on the target block, currently `GridViewTable.settings`;
- permissions are resolved by the host before the spec is created.
- `page_state_scope` separates intentional same-spec browser contexts; `spec.id`
  remains the primary page-state identity.
- page state is browser-local persistent JSON attached to a rendered spec root; it
  is not part of `GridViewHost`, a request session, or a domain-state contract.
- named user views remain `GridViewHost.get_grid_prefs` / `save_grid_prefs` data;
  URL state remains authoritative when it is present.

## Renderer

The renderer has two layers:

1. **Core (framework-agnostic)** — build `GridViewRenderContext`, resolve blocks, plan assets, run
   search/KPI/chart binders, emit export contexts.
2. **Host backend (pluggable)** — map context to HTML/JSON, resolve URLs, load/save prefs, translate
   strings, mount host `GridViewTemplate` files.

Canonical flow:

```text
host page_data → GridViewSpec + rows → core renderer → GridViewRenderContext
                                                      ↓
                              host backend (jinja2 | django | json | …) → response
```

### GridViewHost protocol

Host responsibilities stay **outside** block rendering. The package defines a protocol; each backend
supplies a concrete adapter.

```python
@dataclass(frozen=True, slots=True)
class GridPrefs:
    col_presets: Mapping[str, JsonValue] = field(default_factory=dict)
    searches: tuple[JsonScalar, ...] = ()

class GridViewHost(Protocol):
    """Framework adapter — not a second page contract."""

    def translate(self, key: str, /) -> str: ...
    def url_for(self, route: str, /, **params: str) -> str: ...
    def template_exists(self, name: str, /) -> bool: ...
    def render_host_template(
        self, name: str, context: Mapping[str, JsonValue], /
    ) -> str: ...
    def get_grid_prefs(self, subject_id: str, grid_id: str, /) -> GridPrefs: ...
    def save_grid_prefs(
        self,
        subject_id: str,
        grid_id: str,
        /,
        *,
        col_presets: JsonObject | None = None,
        searches: Sequence[JsonScalar] | None = None,
    ) -> None: ...  # None keeps the stored part
    def filter_state_from_request(self, spec: object, /) -> Mapping[str, object]: ...
    def current_subject_id(self) -> str | None: ...
    def hidden_form_fields(self) -> Mapping[str, str]: ...
```

Rules:

- `GridViewHost` is a **render-time adapter, not part of the spec contract**. It carries callables, so
  it is **excluded from `grid-view-spec.v2.json`** and from the JSON wire — it never violates the
  "no callables in a spec" Typing Boundary. `types/host.py` defines a Protocol + config dataclasses
  only; the spec stays JSON-serializable.
- `GridViewHost` does not fetch domain rows; host `page_data` supplies `rows` / chart `data`.
- `GridViewHostConfig` and `append_query` (route URL with a stable query order) live in the same module.
- `render_host_template` serves `GridViewTemplate(mode="file")` paths owned by the host app.
- `url_for` takes a route id of `hosts/base.py` (`grid_prefs`, `export_pdf`, `export_xlsx`, `lazy`,
  `filter_dictionary`). `backends/django/urls.py` uses the ids as URL names in the namespace
  `grid_view_spec`. A host never returns the address of a route that it does not serve: a missing
  `grid_prefs` gives an empty address, any other missing route is an error.
- `subject_id` is opaque (`user pk`, `ContextToken` subject, service account, …).
- Permissions and tenant scope are resolved by the host **before** spec creation; the renderer does
  not call ORM or Brain APIs.

### Server-side data ops are host-owned (agnostic split)

Search and filter logic lives on two sides of the framework line:

| Logic | Location | Framework posture |
|---|---|---|
| Query plan, row filter and sort, facet counts | `search/` (`plan`, `rows`, `source`, `facets`) | **agnostic** — operates on `Sequence[RowDict]` |
| KPI/chart bind | `render/` (`bind`, `charts_bind`, `chart_runtime`) | **agnostic** |
| The query plan on a queryset, and facet counts | `backends/django/` (`search.py`, `facets.py`, `ag_grid/server.py` for the parameters of AG Grid) | **Django** — optional `[django]` |

Non-Django hosts (Starlette, FastAPI) run their own server-side filtering and pass resolved
`rows` to the renderer. `GridViewHost.filter_state_from_request` only **reads selection state**; it
does not execute ORM queries. This keeps core import-free of `django.db`.

### i18n is host-provided

Package templates resolve every string through `GridViewHost.translate`.
`grid_view_spec.i18n` owns the JavaScript key list (`JS_I18N_KEYS`), and
`get_js_i18n_catalog(host)` resolves each key through the same method, so the Jinja2/Starlette
path needs no Django translation machinery. `DjangoGridViewHost.translate` calls `gettext`.

`GridViewHostConfig` carries the locale and the library URLs of a non-Django host. The Django
backend reads `GRID_VIEW_SPEC_*` settings through `backends/django/conf.py`.

### Core renderer API

```python
def build_render_context(
    spec: GridViewSpec,
    rows: Sequence[RowDict],
    *,
    host: GridViewHost,
) -> GridViewRenderContext: ...

def render_grid_view_spec(
    spec: GridViewSpec,
    rows: Sequence[RowDict],
    *,
    host: GridViewHost,
    backend: Literal["html", "context", "json"] = "html",
) -> str | GridViewRenderContext | WireObject:
    ...
```

`GridViewRenderContext` is an internal resolved tree (spec, blocks, assets, resolved KPIs/charts).
It is the input for HTML, JSON, and lazy partial responses. Export builds its own
`GridViewExportPayload` from the spec and rows.

Renderer behavior:

1. Build the block index from `spec.blocks`.
2. Read filter state from the host and resolve KPI/chart/table runtimes from `rows`.
3. Render the root shell `templates/grid_view/spec/spec.html`.
4. Render `layout.root` recursively; for each area, render its referenced block ids. An id without a
   block renders nothing.
5. A block may reference other blocks by id: `filters`, `actions`, `nav`, `content`,
   `charts.filters`, `target`, `bind` (there is no `table.toolbar` ref — toolbars bind to tables via
   `target`).

The renderer does not validate. The host calls `validate_spec(spec)` first; duplicate ids and missing
references are its diagnostics.

### Host backends (HTML and headless)

| Backend | Module | Role |
|---|---|---|
| **Jinja2** | `backends/jinja2/` | Canonical HTML renderer; `Environment` + package templates |
| **Django** | `backends/django/` | `{% render_grid_view_spec %}` shim over Jinja2/core; ORM prefs adapter; prefs, export, lazy, and facet views |
| **Starlette** | `backends/starlette/` | `GridView(app)`: pages, bundles, and data routes; `host.py` is the host of one request |
| **FastAPI** | `backends/fastapi/` | Re-exports `GridView` |
| **JSON** | `backends/json/` | Re-exports `render_context_to_wire` (`render/context_wire.py`) for agents and SPA shells |
| **Fragment** | `backends/fragment/` | HTMX partial HTML (one block/area, no full shell) |

**Jinja2 is canonical.** Django and Starlette backends call the same
`backends/jinja2/renderer.py` entrypoint over the `render/jinja.py` environment;
they differ in request lifecycle, prefs storage, bundled routes, and `url_for` wiring.

Primary public surfaces per host:

```python
# Jinja2 / Starlette / FastAPI
html = render_grid_view_spec(spec, rows, host=host)  # backend="html" default
```

```django
{% load grid_view_spec %}
{% render_grid_view_spec spec rows %}
```

Django hosts that add custom renderers, actions, Alpine page refs, or toolbar row counters must
follow [Django host extensions](../integration/django-host-extensions.md) (`scripts` →
`grid_view_spec_assets` → `after_grid_view_js`; `GridViewCounter` + `row_count_selector`; modal
z-index above toolbar search).

```python
# Headless consumers
wire = render_grid_view_spec(spec, rows, host=host, backend="json")
```

### Prefs storage adapters

`GridViewHost.get_grid_prefs` / `save_grid_prefs` hide the storage:

| Adapter | Module | Use case |
|---|---|---|
| `DjangoOrmPrefs` | `backends/django/prefs.py` | `GridPreference` rows of the authenticated user |
| `MemoryPrefs` | `hosts/memory.py` | tests and scripts |

A Starlette or FastAPI application passes its own store to `GridView(app, preferences=…)`; without
one, nothing is stored. An anonymous visitor has no subject (`current_subject_id()` returns `None`).

### Optional install extras

```toml
[project.optional-dependencies]
django = ["django>=4.2,<6.0"]
mcp = []
starlette = ["starlette>=0.40"]
fastapi = ["fastapi>=0.115", "starlette>=0.40"]
static-charts = ["matplotlib>=3.8"]
pdf = ["weasyprint>=68", "jinja2>=3.1"]
xlsx = ["xlsxwriter>=3.2.0"]
xlsx-all = ["xlsxwriter>=3.2.0", "openpyxl>=3.1"]
```

The core runtime depends on `jinja2` only. Django is not required for Jinja2/JSON/Starlette hosts.

### Widget backends (not HTTP frameworks)

Distinct from host backends — these are **block-level table modes** inside `GridViewTable`:

| `GridViewTable.backend` | Meaning |
|---|---|
| `simple` | Server-rendered HTML table |
| `ag_grid` | Client AG-Grid datasource |

Do not confuse `GridViewTable.backend` with the `backend` argument of `render_grid_view_spec` or with
`GridViewHost` adapters.

## A2UI Projection

A2UI is a projection layer over `GridViewSpec`, not a competing page-builder contract.

```python
def to_a2ui_catalog() -> A2UICatalog: ...
def to_a2ui_surface(spec: GridViewSpec) -> A2UISurface: ...
def from_a2ui_intent(intent: A2UIIntent, *, policy: GridViewPolicy) -> GridViewResult: ...
def apply_a2ui_patch(
    spec: GridViewSpec, patch: A2UIPatch, *, policy: GridViewPolicy | None = None
) -> GridViewResult: ...
def validate_spec(spec: GridViewSpec, *, policy: GridViewPolicy | None = None) -> GridViewResult: ...
def normalize_spec(spec: GridViewSpec, *, policy: GridViewPolicy | None = None) -> GridViewResult: ...
```

`GridViewPolicy` is the package's single capability-gating policy (the MCP `GridViewMcpPolicy` is the
server-facing mirror of it — same field names, no parallel logic):

```python
@dataclass(frozen=True, slots=True)
class GridViewPolicy:
    allow_template_file: bool = True     # GridViewTemplate(mode="file") is an official contract
    allow_raw_html: bool = False         # GridViewTemplate(mode="raw") — trusted only
    allow_trusted_css_vars: bool = False # GridViewTrustedStyle.css_vars
    strict_unknown_config: bool = False  # when True, reject undocumented chart option keys
    registered_renderers: tuple[str, ...] = ()
    registered_validators: tuple[str, ...] = ()
    allow_template_assets: bool = False  # config.assets and block assets from wire input
    allow_external_endpoints: bool = False  # off-host form and commit endpoints from wire input
```

Enforcement differs per field. `wire_policy_diagnostics` owns the raw-HTML, template-assets, and
external-endpoint rules for untrusted input: `spec_from_wire`, the MCP `validate`, `normalize`, and
`apply_patch` tools, A2UI intents, and A2UI patches call it (`POLICY_DENIED`). Intents and patches
also apply the template-file and css-vars flags. `validate_spec` applies `allow_trusted_css_vars`,
`strict_unknown_config`, and the two registries, so host-built Python specs keep raw HTML, assets,
and off-host endpoints. The same-site rule is `is_same_site_url` in `types/link_url.py`; the browser
counterpart `isOwnOriginUrl` guards lazy requests and the CSRF header, and both share the
`tests/fixtures/link_url_conformance.json` fixture.

The rules are data: `schema/grid-view-spec.rules.v2.json` holds them in diagnostic order and describes
its own language. `validate/rules.py` compiles the file on import and fails on anything it does not
know. To add a rule of an existing kind, edit the file only. A test that no kind can express becomes a
named check in `validate/checks.py`; its code, path, and message stay in the file. The check for
values that JSON cannot hold (`NON_SERIALIZABLE_VALUE`) is Python code. The expected results in
`tests/fixtures/spec_rules_conformance.json` are shared by every engine that reads the rules.

Patch contract (the single mutation surface; also the `A2UIPatch` schema target):

```python
@dataclass(frozen=True, slots=True)
class A2UIPatchOp:
    op: Literal[
        "add_block", "update_block", "remove_block",
        "place_block", "unplace_block", "move_block",
    ]
    block_id: str                       # target block id (globally unique across the tree)
    block: GridViewBlock | None = None  # required for add_block / update_block
    area_id: str = ""                   # target area for place/move
    index: int = -1                     # position within area.blocks (-1 = append)

@dataclass(frozen=True, slots=True)
class A2UIPatch:
    ops: tuple[A2UIPatchOp, ...] = ()
```

`apply_a2ui_patch` (and validate/normalize) return the package's **single result type**
`GridViewResult` — the same shape the MCP serializes as its universal envelope (`ok` / `data` /
`diagnostics`), so there is no second result shape at the wire boundary:

```python
@dataclass(frozen=True, slots=True)
class GridViewDiagnostic:
    severity: Literal["error", "warning", "info"]
    code: str
    path: str = ""
    message: str = ""

@dataclass(frozen=True, slots=True)
class GridViewResult:
    ok: bool                            # False iff any diagnostic has severity == "error"
    spec: GridViewSpec | None = None    # serialized into envelope `data.spec`
    diagnostics: tuple[GridViewDiagnostic, ...] = ()
```

Rules:

- `GridViewSpec` stays source of truth.
- A2UI catalog exposes supported block types, props, constraints, and renderer hints.
- A2UI surface references `GridViewSpec.blocks` and `GridViewLayout` ids.
- A2UI patch can add/update/remove blocks and layout placements by id.
- A2UI never generates raw Django templates.
- `GridViewTemplate` projects as trusted `template_file` / `raw_html` capability.
- validation and normalization stay deterministic.
- **`apply_a2ui_patch` is pure and immutable:** it returns a new spec, never mutates the input;
  ops apply in order; the result is validated + normalized before return; any error aborts the whole
  patch (atomic — no partial apply).
- **`from_a2ui_intent` is policy-gated:** trusted capabilities (`GridViewTemplate` file/raw,
  `GridViewTrustedStyle.css_vars`) stay off unless `policy` explicitly allows them; the produced spec
  passes the same validator as hand-authored specs.
- the MCP `gridview_apply_patch` tool delegates to `apply_a2ui_patch`; the two share the op set. The
  tool reads its own JSON op shape (`set`, `after`); see [the MCP reference](../grid-view-spec.mcp).

## Composer Contract

```text
Need page identity?        -> GridViewHeader(type=header)
Need entity identity?      -> GridViewHeader + GridViewEntity
Need complex entity aside? -> GridViewHeader.content -> GridViewTemplate block id
Need breadcrumbs/back/nav? -> GridViewNav referenced by header.nav or placed in layout
Need a toolbar?            -> GridViewToolbar in layout (always a layout block)
Need page-wide controls?   -> toolbar at layout root with target=None
Need table-bound page UX?  -> toolbar with target=that_table_id (smart search, export bind)
Need in-card table chrome? -> table-card area: [toolbar(target=table_id), table]
Need 2+ tables?            -> one table-card area per table, or target=None for shared page chrome
Need no chrome on a table? -> no toolbar targets it
Need filters?              -> GridViewFilters block (target=None|block_id); toolbar.filters references it
Need shared filter intent? -> GridViewCharts.filters references same GridViewFilters block id
Need search?               -> GridViewSearch inside toolbar (one per table, XOR; bind defaults to target)
Need commands?             -> GridViewActions
Need tabular data?         -> GridViewTable
Need dynamic columns?      -> GridViewTable.column_source (depends_on filters, stable ids)
Need inline editing?       -> GridViewTable.edit + GridViewColumn.editable (package owns widgets)
Need custom cell render?   -> GridViewColumn.renderer (built-in or registered id; no inline JS)
Need column checklist?     -> GridViewColumn.filter with type=set
Need page-wide host JS/CSS? -> GridViewConfig.assets
Need table domain JS/CSS?  -> GridViewTable.assets (exception only)
Need fragment JS/CSS?      -> GridViewConfig.assets or the host template itself
Need charts?               -> GridViewCharts (no toolbar block)
Need KPI/cards?            -> GridViewKpi / GridViewCards / GridViewCardGroups
Need a declarative form?   -> GridViewForm (typed fields + validators)
Need a bespoke form/tool?  -> GridViewTemplate (wizard/calculator/custom upload only)
Need tabs?                 -> GridViewTabs
Need modal/drawer/popover? -> GridViewOverlay(content="template_block_id")
Need formula/info/empty?   -> GridViewContent
Need custom host content?  -> GridViewTemplate(mode="file"|"raw")
Need placement?            -> GridViewLayout + GridViewArea by block ids
Need custom shell?         -> host page template around the rendered fragment
```

Hard separation:

- definitions -> `spec.blocks`;
- placement -> `spec.layout`;
- behavior/lazy defaults -> `spec.config`;
- page filter schema/state -> `GridViewFilters` block; explicit scope via `GridViewFilters.target`;
- toolbar (page-wide or table-bound) -> `GridViewToolbar` in layout; in-card look via `table-card` area;
- inline editing -> `GridViewTable.edit` + `GridViewColumn.editable` (package owns widgets, host commits);
- declarative form -> `GridViewForm`; bespoke form -> `GridViewTemplate`;
- page host assets -> `GridViewConfig.assets`;
- table host assets -> `GridViewTable.assets`;
- package bundles -> build manifest from block types (not listed in spec assets);
- overlay behavior -> `GridViewOverlay`;
- custom overlay/block content -> `GridViewTemplate` block referenced by id.

## Acceptance

- `GridViewSpec(meta, config, blocks, layout)` renders through flat block registry.
- Layout positions blocks by ids.
- No `GridViewPage`, `GridViewBody`, `GridViewFooter`.
- One discriminator field: `type`; visual modes use `presentation`; no `kind` / `variant` / `*_type`.
- Filters are schema/state with nested options; `set` uses `SetFilterModel`; column filters reuse
  `GridViewFilter` on `GridViewColumn.filter`; scope is explicit on `GridViewFilters.target`.
- `GridViewToolbar` is one contract, always a layout block; no page/embedded modes; placement +
  `target` carry semantics; in-card look via the `table-card` area preset; search is one-per-table (XOR).
- Inline editing via `GridViewTable.edit` (`cell`/`row`) + `GridViewColumn.editable`; package owns
  widgets/validation, host commits via endpoint/registered callback.
- Custom cells via `GridViewColumn.renderer` (built-in or registered id); declarative forms via
  `GridViewForm` with typed `GridViewField` + `GridViewValidator`.
- Table-level config promoted to typed fields (`footer`/`empty_message`/`per_page`/`striped`); rare
  options in `extra` with documented keys.
- Lazy split into `GridViewLazyDefaults` (global) and `GridViewLazyBlock` (per-block, presence=lazy).
- Block ids are globally unique across the whole spec tree (incl. nested overlay/lazy specs).
- Table thead grouping (`GridViewTableHeader`) is separate from toolbars and page filters.
- Entity header: title and subtitle from `GridViewEntity`; aside via `GridViewHeader.content`
  → `GridViewTemplate`.
- Host extras assets: page `GridViewConfig.assets`; table `GridViewTable.assets`.
- Overlay renders the referenced `GridViewTemplate`.
- `GridViewTemplate` is first-class custom file/raw template content.
- A lazy block renders a placeholder and swaps in the HTML of its endpoint.
- Export/settings/open-overlay behavior uses typed actions and arbitrary params.
- A2UI projection is adapter-only.
- MCP contract: `docs/grid-view-spec.mcp`.

## Registries (renderers, commits, actions, drops)

Hosts extend behavior through **named, registered units**, never inline JS in the spec. This keeps
the spec serializable, deterministic, and LLM/A2UI-safe.

```text
GridView.registerRenderer(name, fn)   # cell renderer for GridViewColumn.renderer
GridView.registerCommit(name, fn)     # commit hook for GridViewTableEdit.commit_callback
GridView.registerAction(name, fn)     # handler for button, select, row, and cell actions
GridView.registerDrop(name, fn)       # drop handler of a tree GridViewNav
```

Registry rules:

- the contract carries **only the string id**; the function lives in host JS registered before boot;
- the package ships built-in renderers (`badge`, `button`, `chip`, `date`, `image`, `link`, `money`,
  `period_pills`, `progress`, `select`, `tag`, `thumbnail`); hosts register only what is missing;
- `chip`, `period_pills`, `progress`, `select`, and `tag` render in simple tables only; on an AG Grid
  table they are an `UNKNOWN_RENDERER` error unless the policy registers them;
- any other unknown renderer id is an error only when `GridViewPolicy.registered_renderers` is set;
  without it the validator cannot know the host's registry;
- editors are the closed set of `GridViewEditor.type`; there is no editor registry;
- form validators are declarative metadata and
  do not resolve through a browser registry or package-owned validator runtime;
- registries are the mechanism behind `GridViewColumn.renderer`, `GridViewTableEdit`, and actions, not form
  lifecycle, persistence, or widget mounting.

## Typing Boundaries (Python / TS / CSS)

Normative ownership boundaries. Enforced by conformance tests; `grid-view-spec.v2.json` is the
**single source of truth** for the wire contract. TS types for the wire shapes are **generated**
from that schema into `frontend/src/types/generated/` (re-exported from `frontend/src/types/spec.ts`);
at runtime the frontend still narrows untrusted wire JSON through hand-written type guards
(`isSetFilterModel`, `isRecord`, `ChartRuntimeDict`, …) operating on `unknown` /
`Record<string, unknown>` under `noImplicitAny` strict mode.

`JsonValue` is the package's serializable-leaf alias used across the contract:

```python
JsonScalar = str | int | float | bool | None
JsonValue = JsonScalar | Mapping[str, "JsonValue"] | list["JsonValue"] | tuple["JsonValue", ...]
```

**Python (package owns the contract):**

- the package owns all `GridView*` dataclasses (`frozen=True, slots=True, kw_only=True` for blocks);
- spec values are strictly **JSON-serializable** — `JsonValue`, `Mapping[str, JsonValue]`, tuples,
  enums-as-`Literal`; **no ORM objects, no `request`, no callables** inside a spec;
- non-serializable behavior is expressed as a **registered name** (renderer/commit/action id) or an
  `endpoint`, never an inlined function; form custom-validator names remain server metadata;
- rare options use documented `extra: Mapping[str, JsonValue]` keys;
- an enum field outside its list, or a value of the wrong JSON type, fails wire decoding with a
  `WireError` naming the field and what it accepts; `spec_from_wire` turns it into an `INVALID_WIRE`
  diagnostic. The `wire_*` readers of `validate/wire.py` hold that one rule, so a field never replaces
  a wrong value itself. The decoder enters each nested object and list through `_at` and `_each`,
  which build the path of the error. `tests/test_gridviewspec_schema_drift.py` compares the types that
  the decoder and the schema accept, for every property;
- `types.json.json_attr` writes every `data-*` JSON payload and writes non-finite numbers as `null`;
- the host owns ORM/querysets, `page_data`, export builders, and registry registration.

**TypeScript (runtime mirror):**

- wire/authoring shapes are **generated from the schema** into `frontend/src/types/generated/`
  via `npm run gen:types` (`scripts/gen-types.mjs`, using `json-schema-to-typescript`) and surfaced
  through the `frontend/src/types/spec.ts` barrel (`GridViewSpec`, `GridViewTable`, `GridViewFilterOption`, …);
- the generated tree is the typed contract; at runtime the frontend still narrows **untrusted** wire
  JSON through hand-written guards (`isSetFilterModel`, `isRecord`, `isChartRuntimeDict`, …) that
  narrow `unknown` / `Record<string, unknown>` to the shapes the renderer needs;
- drift is prevented by `npm run gen:types:check` (in `scripts/ci-gate.sh`) and
  `tests/test_ts_schema_parity.py`; the generated dir is exempt from eslint but type-checked by `tsc`;
- `frontend/tsconfig.json` runs with `strict: true` across all `src`; `npm run typecheck:strict` checks
  the same tree with `tsconfig.strict.json`;
- runtime registries (renderers/commits/actions/drops) are keyed by the same string ids the contract uses;
- filter/search semantics parity with Python is guarded by conformance fixtures
  (`tests/fixtures/*.json` + `npm run test:conformance` / `test:chart-conformance`);
- one boot path: `GridView.boot(root)` / `GridView.bootScope(root)`; no free-form host JS in the spec.
  `bootScope(root)` calls `initAllSimpleTables(root)` and then `initTableEdit(root)`. Calling
  `initAllSimpleTables` alone leaves inline editing (`GridViewTableEdit`) unbound.
- no inline script or event handler in templates or in HTML that the runtime builds: server values
  go through the JSON element `grid-view-config`, which only `grid-view/page-config.ts` reads.

**CSS (package owns presentation):**

- the package owns the `cm-*` classes, the `table-card` area preset, and the bundles
  `gridviewspec.min.css`, `gridviewspec-ag-grid-theme.min.css`, and
  `gridviewspec-filter-workspace.min.css`;
- `frontend/styles/tokens.css` holds the light and dark palettes; every other stylesheet reads colours
  from `--cm-*` tokens. See [Theming with CSS tokens](../integration/theming.md);
- areas take the `GridViewStyle` token allowlist; the host owns only domain classes;
- `GridViewTrustedStyle.css_vars` is a gated host escape hatch, off for LLM/A2UI generation;
- no raw `class_name` / `custom_css` in the base contract.

**Enforcement (conformance tests):**

- `test_spec_json_serializable_for_all_block_types`: every contract dataclass round-trips through JSON with no loss;
- `test_no_callables_or_orm_in_spec`: `validate_spec` rejects callables / non-`JsonValue` leaves in any spec field (`NON_SERIALIZABLE_VALUE`);
- `test_each_example_spec_validates_clean`: every MCP example case passes `validate_spec` with no error diagnostics;
- `test_gridviewspec_schema_drift`: encoded wire conforms to `grid-view-spec.v2.json` (incl. `card_groups`, `pagination`, `section`, forms);
- `test_ts_schema_parity`: the committed TS types in `frontend/src/types/generated/` match what the schema regenerates (no drift);
- `test_css_token_allowlist_matches_grid_view_style_literals`: `GridViewStyle` tokens stay within the allowlist;
- `test_unknown_renderer_when_registry_set`: an unknown renderer id is an error when the policy registers renderers.

> Note: the wire schema (`grid-view-spec.v2.json`) is the single source of truth for cross-language
> payloads. The TS frontend **generates** its wire/authoring types from it (`npm run gen:types` →
> `frontend/src/types/generated/`, re-exported from `src/types/spec.ts`), kept honest by a drift gate
> (`npm run gen:types:check` + `tests/test_ts_schema_parity.py`). Runtime guards still narrow
> untrusted JSON under strict `noImplicitAny`.

## Package Module Map

Top-level modules under `src/grid_view_spec/`:

| Module | Responsibility |
|---|---|
| `types/` | The frozen dataclass contract. Spec: `spec`, `spec_meta`, `layout`, `blocks`, `block_base`, `header`, `toolbar`, `filters_v2`, `actions`, `table_v2`, `form`, `content`, `media`, `nav`, `overlay`, `lazy`, `assets`, `semantic`. Formatters: `formatters`, `date_time_formatter`. `numbers` holds the locale table and the one reader of numbers in cells and queries; the one rule for an empty cell is `is_empty_cell_value` in `search/cells.py`. Charts: `chart_server`, `chart_wire`, `chart_palette`. AG Grid and settings payloads: `ag_grid`, `grid_settings`. Boundaries: `host`, `export_context` (`ExportRequestContext`), `result`, `a2ui`, `json`, `wire`. |
| `validate/` | `validate_spec`, `normalize`, `wire` (`spec_to_wire`), `refs` (traversals and rule collections), `rules` (compiles and runs the rule document, and lists its codes), `checks` (its named checks). |
| `wire_decode.py` | Decode a JSON wire object back into the dataclass spec. |
| `search/` | Framework-agnostic search: `syntax` (tokens, scopes, number conditions), `plan` (`parse_query`: `q`, column filters, and `sort` into one `QueryPlan`), `cells` (what a cell holds), `rows` (`select_rows`), `source` (`RowPage`, `RowSource`, and the row limit of an export), `syntax_tips`, `facets` (`compute_facets`, `compute_row_facets`), `facet_registry` (facet sources and `dictionary_values`). |
| `render/` | Framework-agnostic core: `spec_renderer` (`build_render_context`, `render_grid_view_spec`), `context`, `context_wire` (JSON form of the context), `block_registry`, `bind`, `charts_bind`, `chart_runtime`, `chart_spec`, `table_chart`, `column_settings`, `table_edit`, `row_template`, `tab_panes`, `ag_grid`, `action_urls`, `refs`, `request_state`, `a2ui`, `jinja`. |
| `export/` | `GridViewSpec`-driven export: `columns`, `meta`, `payload`, `html`, `print`, `charts_png`, `static_charts`, `pdf/`, `xlsx` (`render_xlsx_workbook`, no Django), builder `registry`, `pipeline`, `context`. |
| `hosts/` | Route ids, `MemoryPrefs`, `InMemoryHost`. Services shared by the host adapters: `guard` (access to the data routes), `responses` (one table of errors and private answers), `preferences` (payload parsing and storage of the given parts), `lazy` (loader registry and block resolution), `export` (request context and PDF/XLSX files), `assets` (library versions, ordered tags, and the runtime manifest). |
| `i18n.py` | JavaScript i18n key list and host-resolved catalog. |
| `backends/` | Host adapters: `jinja2/` (canonical HTML), `django/` (template tags, host, prefs, views, search, facets, lazy, export, AG Grid), `starlette/`, `fastapi/`, `json/` (context wire), `fragment/` (HTMX partials). |
| `mcp/` | Read-mostly MCP server: `server` (tools and flags), `stdio` (the protocol), `catalog`, `contracts`, `schema`, `validate`, `normalize`, `examples`, `fixtures`, `a2ui`, `envelope`. |
| `templates/grid_view/` | `spec/` — Jinja2 block templates (`spec.html`, `block.html`, one per block type); `assets/` — asset-tag templates in the syntax that Django and Jinja2 share. |
| `templates/export/` | Jinja2 templates of the PDF report. |
| `static/grid_view_spec/` | Built JS/CSS bundles and vendored AG Grid; built from `frontend/`, not edited by hand. |
| `schema/` | `grid-view-spec.v2.json` — the single source of truth for the wire contract; `grid-view-spec.rules.v2.json` — the validation rules, their codes and messages, and the rule language. |
| `frontend/src/types/generated/` | TS types generated from the schema (`npm run gen:types`); re-exported via `frontend/src/types/spec.ts`. Do not hand-edit. |

## Layer Rules

Import directions are enforced by `acdd lint` from `.acdd/lint/zones.yaml` and
`.acdd/lint/rules.yaml`.

> [!IMPORTANT]
> Invariant: a lower Python layer never imports a higher one:
> `types` → `validate`, `search` → `render`, `export`, `hosts` → `backends`, `mcp`.

| Rule | Constraint |
|---|---|
| `ARCH-GVS-TYPES-LEAF` | `types/` imports no other package layer |
| `ARCH-GVS-VALIDATE-BELOW-RENDER` | `validate/`, `wire_decode.py`, and `search/` do not import `render/`, `export/`, `hosts/`, `mcp/`, or `backends/` |
| `ARCH-GVS-RENDER-NO-BACKENDS` | `render/`, `export/`, and `hosts/` do not import `backends/` or `mcp/` |
| `ARCH-GVS-CORE-NO-DJANGO` | Only `backends/django/` imports Django |
| `ARCH-GVS-MCP-NO-DJANGO-BACKEND` | `mcp/` imports neither Django nor `backends/django/` |
| `ARCH-GVS-PY-ZONE-DAG`, `ARCH-GVS-MODULES-ACYCLIC` | Layers and modules form no import cycle (warning) |
| `ARCH-GVS-NO-ANY-CAST` | No `Any` or `cast` in the package |
| `ARCH-GVS-NO-GENERIC-HELPERS` | No `helpers.py` or `utils.py` modules in the package |
| `ARCH-GVS-TS-CORE-NO-AG-GRID` | `frontend/src/grid-view/`, `runtime/`, and `page-state/` do not import AG Grid bundle code |
| `ARCH-GVS-TS-NO-ANY` | No `as any` or double casts outside the generated types |
| `ARCH-GVS-TS-NO-CONSOLE-LOG` | No `console.log` or `console.debug` in `frontend/src/` (warning) |
