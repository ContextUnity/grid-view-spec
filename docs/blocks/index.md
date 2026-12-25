# Block catalog

All visible nodes live in `spec.blocks`. Layout places them by id.

## Chrome and navigation

| Block | Doc |
|-------|-----|
| `GridViewHeader`, `GridViewNav`, `GridViewEntity` | [Header and navigation](header-nav.md) |
| `GridViewToolbar`, `GridViewFilters`, `GridViewActions` | [Toolbar, filters, actions](toolbar-filters-actions.md) |

## Data presentation

| Block | Doc |
|-------|-----|
| `GridViewTable` | [Tables](../tables/index.md) |
| `GridViewKpi`, `GridViewCharts` | [KPI and charts](../visualization/kpi-charts.md) |
| `GridViewCards`, `GridViewCardGroups`, `GridViewGallery`, `GridViewImage` | [Cards and gallery](../visualization/cards-gallery.md) |

## Interaction

| Block | Doc |
|-------|-----|
| `GridViewForm` | [Forms](forms.md) |
| `GridViewOverlay`, `GridViewTabs` | [Overlays and tabs](overlays-tabs.md) |
| `GridViewTemplate`, `GridViewContent` | [Template and content](template-content.md) |

Confirmation dialogs and toasts are runtime services, not blocks:
[Dialogs and notifications](dialogs-notifications.md).

## Shared block base

Every block inherits:

```python
class GridViewBlockBase:
    id: str
    type: str
    title: str = ""
    extra: JsonObject = field(default_factory=empty_json_map)
    style: GridViewStyle = field(default_factory=GridViewStyle)
    trusted_style: GridViewTrustedStyle | None = None
    lazy: GridViewLazyBlock | None = None
```

Blocks are keyword-only frozen dataclasses. Each class sets `type`; do not pass it.

`title` is not printed as a section heading. The HTML renderer prints it only for `GridViewHeader`, for
`GridViewContent` with the role `callout` or `banner`, and as the label of a `GridViewFilters` drawer. Put a
`GridViewHeader(presentation="section")` above a block to give it a heading. A table's `title` can also name
its export.

The HTML renderer does not read a block's `style` or `trusted_style`. Set `GridViewArea.style` on the
containing area; see [Area style](../spec/layout.md#area-style). `trusted_style.css_vars` is a validation
error unless the policy allows it.

`lazy` defers a block; see [Lazy blocks](../spec/index.md#lazy-blocks). Rare options use the `extra` keys
documented for each block.

## Registries

Hosts extend behavior through **named ids** in the spec:

| Registry | Spec field |
|----------|------------|
| Cell renderers | `GridViewColumn.renderer` |
| Form validators | `GridViewValidator.kind="custom"` |
| Commit hooks | `GridViewTableEdit.commit_callback` (`GridView.registerCommit`) |
| Named actions | `GridViewButtonAction.action`, `GridViewSelectAction.action` (`GridView.registerAction`) |
| Tree drops | `GridViewNav.extra["drop_action"]` (`GridView.registerDrop`) |

Built-in renderers: `badge`, `button`, `date`, `image`, `link`, `money`, and `thumbnail` for both table
backends; `chip`, `period_pills`, `progress`, `select`, and `tag` for `backend="simple"` only. Cell editors
are typed values, not a registry: see [Inline editing](../tables/editing.md).
