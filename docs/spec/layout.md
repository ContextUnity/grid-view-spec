# Layout

`GridViewLayout` is an area tree. Areas hold **block id lists**, not block objects.

```python
@dataclass(frozen=True, slots=True)
class GridViewLayout:
    root: GridViewArea = field(default_factory=lambda: GridViewArea(id="root"))

@dataclass(frozen=True, slots=True)
class GridViewArea:
    id: str
    type: Literal["stack", "grid", "sidebar", "split", "tabs", "modal", "table-card"] = "stack"
    blocks: tuple[str, ...] = ()
    areas: tuple[GridViewArea, ...] = ()
    style: GridViewStyle = field(default_factory=GridViewStyle)
    extra: JsonObject = field(default_factory=empty_json_map)
```

## Area types

| `type` | Use |
|--------|-----|
| `stack` | Vertical stack (default page body) |
| `split` | Child `areas` share one row in equal parts and stack at `768px` and below |
| `sidebar` | Child of a `split` that holds a filter drawer or another narrow pane |
| `table-card` | Fused toolbar + table in one card chrome |
| `grid`, `tabs`, `modal` | Marker classes for host CSS |

Every area renders as `<section class="cm-area cm-area-{type}" data-area-id="{id}">`: its `blocks`
first, then its child `areas`. The package stylesheet lays out `stack`, `split`, and `table-card`. For
`grid`, `tabs`, and `modal` it supplies no columns or panels, so the host styles the class. The
renderer does not read `extra`.

Tab panes need no area type: any area that a `GridViewTab` references becomes a pane. See
[Overlays and tabs](../blocks/overlays-tabs.md#gridviewtabs).

## Area style

`GridViewArea.style` adds classes for four `GridViewStyle` fields:

| Field | Values | Class |
|---|---|---|
| `width` | `auto`, `full`, `content` | `cm-area-width-{value}` |
| `gap` | `none`, `xs`, `sm`, `md`, `lg` | `cm-area-gap-{value}` |
| `padding` | `none`, `xs`, `sm`, `md`, `lg` | `cm-area-pad-{value}` |
| `surface` | `none`, `plain`, `card`, `panel` | `cm-area-surface-{value}` |

The package stylesheet defines `cm-area-width-full` and `cm-area-width-content`; the other classes are
hooks for host CSS. The HTML renderer does not read the remaining `GridViewStyle` fields or the
`style` of a block.

## Table-card pattern

Two valid layouts (toolbar is always a **layout block**, never embedded in `GridViewTable`):

### Outside toolbar (recommended for page chrome)

```text
root stack
├── toolbar block   (target = table_id; filters/actions via block refs)
└── table-card area
    └── table block
```

When the toolbar references `GridViewFilters` and `GridViewActions`, keep both blocks in `spec.blocks` but
out of the layout: the toolbar template renders them inline, and a second placement shows them twice.

### In-card toolbar (compact card)

```text
table-card area
├── toolbar block   (target = table_id)
└── table block
```

Page-wide chrome: place `GridViewToolbar` at layout root with `target=None`.

## Toolbar binding

`GridViewToolbar.target`:

- `None` — page-wide toolbar (filters, shared search)
- `"<table_id>"` — toolbar bound to one table (export sync, search scope)

`validate_spec` rejects a target that is not a table (`INVALID_BLOCK_TARGET`) and a toolbar whose
`filters` block has a different `target` (`FILTER_TARGET_MISMATCH`).

Co-locating toolbar and table in one area does **not** auto-bind — `target` is always explicit.

## Nested overlays

`GridViewOverlay.spec` may hold a nested `GridViewSpec`. Block ids stay unique across the full tree. The
HTML renderer prints its layout as the dialog body; see
[Overlays and tabs](../blocks/overlays-tabs.md#gridviewoverlay).
