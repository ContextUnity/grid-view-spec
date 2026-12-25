# GridViewSpec contract

**GridViewSpec** is the page contract: a flat tuple of **blocks** plus a **layout** tree that places block ids into areas.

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

Wire format: [`schema/grid-view-spec.v2.json`](https://github.com/ContextUnity/grid-view-spec/blob/main/schema/grid-view-spec.v2.json)

## Authoring rules

- Row data lives **outside** the spec — pass `rows` to `render_grid_view_spec`.
- Block ids are **globally unique** (including specs nested in overlays).
- Layout references blocks by id only — never embeds block objects.
- One discriminator per block: `type`. Each block class sets it. Visual modes use `presentation`, not `kind` / `variant`.
- One toolbar search per table (XOR) — validation enforces this.
- Custom cells: `GridViewColumn.renderer` registry id — never inline JS in the spec.
- All spec values are JSON-serializable (`JsonValue`).

## Minimal example

```python
from grid_view_spec import GridViewSpec, validate_spec
from grid_view_spec.hosts.memory import InMemoryHost
from grid_view_spec.render import render_grid_view_spec
from grid_view_spec.types import (
    GridViewArea,
    GridViewColumn,
    GridViewLayout,
    GridViewTable,
)

spec = GridViewSpec(
    id="orders",
    blocks=(
        GridViewTable(
            id="orders_table",
            backend="simple",
            columns=(GridViewColumn(id="name", label="Name", field="name"),),
        ),
    ),
    layout=GridViewLayout(root=GridViewArea(id="root", blocks=("orders_table",))),
)
result = validate_spec(spec)
assert result.ok, [d.message for d in result.diagnostics]
html = render_grid_view_spec(spec, [{"name": "Ada"}], host=InMemoryHost())
```

`InMemoryHost` suits tests and scripts. A web application passes its own
[`GridViewHost`](../integration/host-contract.md).

## Block types (summary)

| Block | `type` | Role |
|-------|--------|------|
| `GridViewHeader` | `header` | Page/entity identity |
| `GridViewToolbar` | `toolbar` | Search, filter wiring, counters |
| `GridViewFilters` | `filters` | Filter bar schema + state |
| `GridViewActions` | `actions` | Export, buttons, links |
| `GridViewTable` | `table` | Simple or AG-Grid table |
| `GridViewKpi` | `kpi` | KPI strip |
| `GridViewCharts` | `charts` | ECharts block |
| `GridViewCards` | `cards` | Card grid |
| `GridViewCardGroups` | `card_groups` | Titled lists with counts |
| `GridViewGallery` | `gallery` | Image gallery |
| `GridViewImage` | `image` | Single image |
| `GridViewForm` | `form` | Declarative form |
| `GridViewOverlay` | `overlay` | Modal / drawer |
| `GridViewTemplate` | `template` | Host template fragment |
| `GridViewTabs` | `tabs` | Tab areas |
| `GridViewNav` | `nav` | Links, breadcrumbs, resource tree |
| `GridViewContent` | `content` | Text, callout, banner |

Full catalog: [Blocks](../blocks/index.md) or MCP `gridview_catalog`.

## Meta vs header

| Field | Use |
|-------|-----|
| `GridViewSpec.title` | Title of generated exports; the HTML renderer does not print it |
| `GridViewMeta` (`title`, `subtitle`, `icon`, `description`) | Page metadata for the host shell; the package does not render it |
| `GridViewHeader` block | **Visible** heading in the layout |
| `title` of any other block | Not printed as a section heading; exceptions are listed in [Shared block base](../blocks/index.md#shared-block-base) |

To show a section heading, place a `GridViewHeader(presentation="section")` above the block.

An export title is the first of `GridViewSpec.title`, a table's `title`, and a header's `title`, unless
the export request supplies one.

## Config

| `GridViewConfig` field | Effect |
|---|---|
| `currency_formatter` | Default `CurrencyFormatter` for currency columns and KPI items without their own |
| `assets` | `GridViewTemplateAsset` scripts and styles emitted once after the spec root |
| `page_state_scope` | Namespace of browser-local state; see [Browser page state](../persistence/page-state.md) |
| `lazy` | `GridViewLazyDefaults`: `enabled`, `method`, `placeholder`, `mode`, `timeout_ms` |
| `htmx`, `template` | Carried in the wire format for hosts; the package renderer does not read them |

## Lazy blocks

A block with `lazy=GridViewLazyBlock(endpoint=…)` renders a placeholder only when
`GridViewConfig(lazy=GridViewLazyDefaults(enabled=True))` is set. Without it the block renders
immediately. `GridViewLazyDefaults.enabled` is `False` by default.

| `GridViewLazyBlock` field | Effect |
|---|---|
| `endpoint` | URL on the page's origin that returns the block HTML; an empty string uses the host's `lazy` route |
| `trigger` | `visible` (default), `load`, or `manual` (the runtime starts no request) |
| `method`, `placeholder`, `timeout_ms` | Override the page defaults |

The runtime adds the current page query parameters to the endpoint, replaces the placeholder with the
response, and boots it. A failed request adds the `cm-lazy-error` class to the placeholder. An
endpoint or redirect that leaves the page's origin counts as failed.
`params` and `mode` are carried in the wire format but the package runtime does not read them.

## Related

- [Layout](layout.md)
- [Validation and wire](validation.md)
- [Composer checklist](../blocks/composer.md)
