# Overlays and tabs

## GridViewOverlay

A hidden dialog that hosts a template block. A `GridViewOverlayAction` in a `GridViewActions` block opens it:

```python
GridViewOverlay(
    id="edit_overlay",
    content="edit_form",  # id of a GridViewTemplate block
    size="md",
)
GridViewTemplate(id="edit_form", template="orders/_edit.html")
GridViewActions(
    id="page_actions",
    items=(GridViewOverlayAction(id="open_edit", label="Edit", overlay="edit_overlay"),),
)
```

Place the overlay and the actions block in the layout; the template block stays out of it.

| Field | Default | Role |
|---|---|---|
| `content` | `None` | Id of a `GridViewTemplate` block rendered inside the dialog |
| `spec` | `None` | Nested `GridViewSpec`; mutually exclusive with `content` |
| `presentation` | `modal` | `modal`, `drawer`, or `popover`; sets the class `cm-overlay-{presentation}` |
| `size` | `lg` | `sm`, `md`, `lg`, `xl`, or `fullscreen` |
| `close_on_backdrop`, `close_on_escape` | `True` | Dismiss with a backdrop click or Escape |

The package stylesheet draws one centered dialog for every `presentation`; a host styles `drawer` and
`popover`. The HTML renderer draws the dialog body from `content` or from the nested `spec`, whose block
ids must be unique across the parent tree.

A toolbar does not render overlay actions. Keep them in an actions block that is placed in the layout.

## GridViewTabs

Tab areas reference nested layout areas by id (or a single block via `tab.block`). Each tab
panel can hold its own block subtree.

Each tab sets exactly one of `area` or `block`. `presentation` is `tabs` (default), `segmented`, or `pills`.

### Layout pattern

```text
blocks:
  page_tabs   GridViewTabs(presentation="pills", extra={"url_param": "tab"}, tabs=[…])
  …toolbar / filters / table blocks per tab…

layout:
  root.blocks = [page_tabs]
  errors_area (table-card) → [toolbar, filters, table]
  visits_area  (table-card) → …
  finances_area (stack)    → [GridViewTemplate]
```

The panes are direct children of the area that contains the tabs block. The runtime toggles only those.

The host sets `GridViewTab.active=True` from `?tab=` (deep link). Without an active tab, the first enabled
one is shown. The runtime toggles panes on click and updates the URL when `extra.url_param` is set.

### DOM contract (Jinja + Django render)

| Element | Attributes |
|---------|------------|
| Tab nav | `data-cm-tab-group`, `data-cm-tabs-block`, optional `data-cm-tab-url-param` |
| Tab button | `data-cm-tab-target` → area/block id, `data-cm-tab-id` → slug for URL |
| Tab pane (area or block) | `data-cm-tab-pane="{id}"`, class `hidden` when inactive |

Boot: `initTabGroups` (via unified `bootScope`) shows/hides `[data-cm-tab-pane]` and re-boots
widgets in the revealed pane.

MCP fixture: `gridview_examples(case="tabs_area_refs")`.

### Semantic tabs (preferred)

```python
GridViewTabs(
    id="page_tabs",
    presentation="pills",
    extra={"url_param": "tab", "nav_variant": "paired", "wrap_align": "center"},
    tabs=(
        GridViewTab(id="errors", label="Errors", area="errors_area", badge="3", badge_tone="danger"),
    ),
)
```

With `presentation="pills"`, tab buttons render as `cm-btn-segment`; `nav_variant="paired"` joins them in one
shell. Badges use `cm-tone-{badge_tone}`. `extra["actions"]` holds the id of a `GridViewActions` block; the
tab row shows its link actions, for example
`GridViewLinkAction(id="edit", label="Edit", href="/edit/", variant="ghost", tone="warning", icon="edit")`.
The package icons are `edit`, `external`, and `download`.

`extra.nav_class`, `extra.badge_tones`, and `column.extra.pill_class` are host-styling escape
hatches that map to `GridViewSemanticTone` tokens. Prefer the portable semantic fields
`nav_variant`, `GridViewTab.badge_tone`, and `column.extra.tone` unless you need host-specific CSS.

MCP fixture: `gridview_examples(case="semantic_ui")`.

Lazy loading: mark individual blocks with `lazy=GridViewLazyBlock(...)` and enable page lazy loading; see
[Lazy blocks](../spec/index.md#lazy-blocks).

See [Integration — HTMX](../integration/htmx-assets.md).
