# Toolbar, filters, and actions

## GridViewToolbar

Always a **layout block** — never embedded inside the table template.

```python
GridViewToolbar(
    id="records_toolbar",
    target="records_table",  # None = page-wide
    search=GridViewSearch(param="q", backend="client"),
    filters="record_filters",
    counters=(GridViewCounter(id="row_count", label="rows", value=0),),
)
```

```python
from grid_view_spec.types.toolbar import GridViewSearch, GridViewCounter
```

| Field | Role |
|-------|------|
| `target` | Table block id for bound search/export, or `None` for page chrome |
| `search` | Single `GridViewSearch` (at most one per table) |
| `filters` | `GridViewFilters` block id; its `target` must equal the toolbar's |
| `actions` | `GridViewActions` block id |
| `counters` | `GridViewCounter` values shown on the right |
| `clear_all` | Show “clear all filters and search” for the target table (default `True`) |
| `reload` | Show a reload button for the target table (default `False`) |
| `presentation` | `default`, `compact`, or `panel` |

A toolbar renders `button`, `select`, `export`, and `link` actions. It does not render `menu` or `overlay`
actions; place those in an actions block.

The search field is hidden when the target table has `search_mode="column"` or `"disabled"`.

| `GridViewSearch` field | Role |
|---|---|
| `backend` | `server` (default), `client`, or `ag_grid` |
| `mode` | `smart` (default) or `simple`; see [Filter semantics](../filtering/semantics.md) |
| `param`, `value` | Query parameter and initial value |
| `bind` | Table id when it differs from the toolbar `target` |
| `saved` | Show saved searches (default `True`) |
| `compact` | Narrow search field (default `True`) |

The field shows the translated text `search.smart_placeholder`; the renderer does not read
`GridViewSearch.placeholder`.

A `GridViewCounter` shows `label: value`, or `value/total` when `total` is set. The runtime updates it with the
visible rows of the target table. With `field`, the counter shows the sum of that column
over the visible rows. `server_only=True` keeps the host value.

## GridViewFilters

Filter bar schema and state. Scope via `target`:

- `None` — page-wide filters
- block id — filters scoped to one table/chart block

Charts may reference the same filters block id for documentation/validation; the host still supplies filtered `data` in `page_data`.

| Field | Role |
|------|------|
| `presentation` | `toolbar` \| `inline` \| `panel` \| `drawer` |
| `schema` | Tuple of `GridViewFilter` (id, label, param, type, scope, options, …) |
| `state` | `GridViewFilterState(values={…})` — current selection, keyed by filter `id` |
| `target` | `None` (page-wide) or a block id (scoped) |
| `auto_apply` | Submit on change (default `True`) |
| `navigate_on_change` | Navigate the URL on change instead of an in-place fragment (default `True`) |
| `facets` | Recompute each filter's options + counts on the currently filtered table (exclude-own). See [Faceted filtering](../filtering/facets.md) |
| `fragment_endpoint` | HTMX URL that re-renders the spec (bar + table) with counted options when `facets=True` |
| `fragment_target` | CSS selector for the fragment swap target |
| `fragment_swap` | HTMX swap strategy (default `outerHTML`) |
| `facets_refresh_mode` | `spec` (default) or `in_place`; `in_place` requires `facets=True` |
| `facet_params`, `facets_endpoint` | Limit and redirect facet recomputation; see [Faceted filtering](../filtering/facets.md) |
| `drawer_layout` | `compact` (default) or `workspace` |
| `drawer_sections` | Ordered visual groups for a `workspace` drawer |
| `drawer_search` | Show the filter search of a `workspace` drawer (default `True`) |

Give each `GridViewFilter` the same `id` and `param`. `validate_spec` looks up `state.values` by `id`, and the
renderer reads the selected values by `param`; when they differ, no option appears selected.

Filter types: `text`, `number`, `number_range`, `select`, `grouped_select`, `multiselect`, `set`, `date`,
`date_range`, `boolean`. State values are a scalar, a tuple of strings for `multiselect`, a two-item tuple for
the ranges, or a set model (`{"values": [...], "match": "exact"}`) for `set`.

`presentation="drawer"` renders the filter block as a persistent, resizable
sidebar with a bounded scroll area and in-drawer filter search. The drawer
search uses the translated `filter.workspace_search` label (“Search filter”)
and the same compact input styling for standard and workspace layouts. Searches
inside an individual filter card use `filter.list_search` to find option values.
The drawer stores its collapsed state, width, and active `Filters`/`Column settings` tab
through the owning spec's `GridView.PageState` namespace; filter values remain
URL state. When the filter has a table `target`, the `Column settings` tab
mounts that table's shared settings controls in the drawer. The tab appears
when the target table's `settings` include `"drawer"`; workspace sections with
`panel="settings"` are rendered only then. The package owns
presentation and browser preferences, while the host owns the filter schema and
query semantics.

`drawer_layout="workspace"` groups the same canonical schema into persistent
cards. Each `GridViewFilterDrawerSection` names its `filter_ids`, `panel`
(`"filters"` by default or `"settings"`), optional search support, and bounded
list size. A workspace must assign every schema filter exactly once across both
panels; it does not introduce a second filter state or a host-side JavaScript
adapter. `panel="settings"` is for display choices that still use the same URL
state. Its tree state, drawer size, active tab, column order, visibility, pins,
and named column presets use the normal `GridView.PageState` namespace; values
continue to use the URL.

The workspace runtime and stylesheet are optional assets. Django marks them from
the rendered Spec before the document head is emitted; pages without a workspace
drawer receive neither bundle. Asset URLs carry the installed bundle-set version,
so a rebuilt package cannot reuse a stale browser script or stylesheet. If a
workspace arrives later in an HTMX fragment, the core runtime loads the same
bundle on demand.

Use `type="grouped_select"` when one query parameter represents one selected
option in each named group — for example, a price tier per supplier. Each
top-level `GridViewFilterOption` is the group label and its `children` are the
selectable options. The browser serializes those child values as CSV under the
single `param`; groups with no children are not rendered. It is a server-side
query control, not a table-column preference: table visibility remains owned by
the target table's existing settings.

`GridViewFilterOption` carries `count` (`int | None`) and `disabled` (`bool`) for facet
counts — set by the host facet computation, not by authors. See
[Faceted filtering](../filtering/facets.md).

## GridViewActions

Export buttons, links, and commands:

```python
GridViewActions(
    id="page_actions",
    items=(
        GridViewExportAction(id="xlsx", label="Excel", format="xlsx", params={"builder": "orders"}),
        GridViewButtonAction(id="archive", label="Archive", action="archive_orders", target="orders_table"),
    ),
)
```

Every action needs an `id`.

| Action | Behaviour |
|---|---|
| `GridViewExportAction` | Links to the host export route for `format`; the builder key is `params["builder"]` or `spec.id`. `include_state=True` adds the current filters |
| `GridViewButtonAction` | Calls the handler registered as `GridView.registerAction(action, fn)` |
| `GridViewSelectAction` | Option selector with a submit button; the handler receives `selectedValue` |
| `GridViewLinkAction` | Link to `href` |
| `GridViewOverlayAction` | Opens the `GridViewOverlay` named in `overlay` |
| `GridViewMenuAction` | Groups other actions in `items`; nested menus are not rendered |

`href` and `endpoint` follow the [link URL rule](../spec/validation.md#link-urls).

`format="csv"` has no package route, so a CSV action needs its own `endpoint`. `target`, when set, must be the id
of a block in the spec; a `GridViewLinkAction`, also as a table row action, may instead use `_blank`,
`_self`, `_parent`, or `_top`. `confirm` asks first; see
[Dialogs and notifications](dialogs-notifications.md#23-declarative-confirmation-in-actions).

`GridViewSelectAction` presents a native option selector and its submit button. Its inherited
`disabled` flag disables both controls, so the host can keep a batch action unavailable until
the current selection or permission state allows it:

```python
GridViewSelectAction(
    id="bulk_status",
    label="Bulk status",
    action="set_status",
    button_label="Apply",
    disabled=True,
    options=(
        GridViewSelectOption(value="active", label="Active"),
        GridViewSelectOption(value="paused", label="Paused"),
    ),
)
```

See [Export](../export/page-pattern.md).
