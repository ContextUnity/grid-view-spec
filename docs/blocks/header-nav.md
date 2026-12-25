# Header and navigation

## GridViewHeader

Page or entity identity in the layout (distinct from `GridViewMeta.title` for document chrome).

```python
from grid_view_spec.types import (
    GridViewEntity,
    GridViewHeader,
    GridViewNav,
    GridViewNavItem,
    GridViewTemplate,
)

GridViewHeader(
    id="page_header",
    presentation="entity",
    entity=GridViewEntity(id="dept-12", title="Cardiology", subtitle="February 2026"),
    nav="main_nav",
    content="department_aside",
)
GridViewNav(id="main_nav", items=(GridViewNavItem(id="all", label="Departments", href="/departments/"),))
GridViewTemplate(id="department_aside", template="departments/_aside.html")
```

Place only the header in the layout; it renders the referenced blocks itself.

| `presentation` | Renders |
|---|---|
| `plain` (default), `split`, `compact`, `hero` | `title` as `<h1>` and `subtitle`, with the class `cm-header-{presentation}` |
| `section` | `title` as `<h2>`, with `icon` and `subtitle` |
| `entity` | Three columns: `nav` links, the entity title and subtitle, and the `content` template |

| Field | Role |
|-------|------|
| `title`, `subtitle`, `icon` | Header text; `entity` uses `title` and `subtitle` only when `entity` is unset |
| `entity` | `GridViewEntity` with `title` and `subtitle` |
| `content` | Id of a `GridViewTemplate` block for aside HTML (`entity` presentation) |
| `nav` | Id of a `GridViewNav` block (`entity` presentation) |

The HTML renderer does not print `GridViewEntity.facts`, `GridViewEntity.links`, or
`GridViewHeader.actions`. Show facts in the `content` template, and place a `GridViewActions` block next to
the header.

## GridViewNav

Breadcrumbs, back links, section navigation, and resource trees. Referenced from an `entity` header or
placed in the layout. `presentation` is `menu` (default), `breadcrumbs`, `tabs`, `sidebar`, `back`, or
`tree`. All values except `tree` render the same list of links with the class `cm-nav-{presentation}`, which
the host styles.

```python
GridViewNav(
    id="inventory_nav",
    presentation="menu",
    items=(
        GridViewNavItem(id="stock", label="Stock", href="/inventory/", active=True),
        GridViewNavItem(id="reports", label="Reports", href="https://reports.example.test/"),
        GridViewNavItem(id="restricted", label="Restricted", disabled=True),
    ),
)
```

Relative links and `http`, `https`, `mailto`, and `tel` links render as native anchors. Other
schemes fail validation with `UNSAFE_LINK_URL` and render without a link; see
[link URLs](../spec/validation.md#link-urls). Disabled items are inert: they render without a link or HTMX
request, even if an `href` or tree action is supplied.

Tree navigation can use host-owned HTMX fragments and registered named actions. `search_placeholder` adds a
search field, and `saved_searches=True` adds a saved-search menu to it, stored in `localStorage`.

```python
GridViewNav(
    id="resource_tree",
    presentation="tree",
    allow_create=True,
    items=(
        GridViewNavItem(
            id="resource_1",
            label="Resource one",
            extra={"hx_get": "/resources/1/", "hx_target": "#resource_detail"},
        ),
    ),
    extra={"create_options": [{"label": "Create resource", "action": "create_resource"}]},
)
```

`allow_create=True` shows the create button. `extra["create_options"]` gives it a menu; each option has a
`label` and either `action` or `hx_get`. `extra["create_url"]` makes it one HTMX button instead.

Register `create_resource` through `GridView.registerAction`; navigation markup never
contains inline event handlers.

Tree drag and drop uses a named host action. The spec contains only JSON data:

```python
GridViewNav(
    id="resource_tree",
    presentation="tree",
    levels=(
        GridViewNavLevel(level=0, type="group", draggable=True, droppable=True,
                         accept_drop_types=("group", "resource")),
        GridViewNavLevel(level=1, type="resource", draggable=True, droppable=False),
    ),
    items=(
        GridViewNavItem(id="tools", label="Tools", type="group", children=(
            GridViewNavItem(id="hammer", label="Hammer", type="resource"),
        )),
    ),
    extra={"allow_drag": True, "drop_action": "resources.move"},
)
```

A level applies to items whose depth equals `level` and whose `type` equals the level's `type`.

Register the handler once in a host JavaScript module, before the first drop:

```javascript
GridView.registerDrop("resources.move", async ({ sourceId, targetId, position }) => {
  const response = await fetch("/resources/move/", {
    method: "POST",
    headers: { "X-CSRFToken": csrfToken() },
    body: new URLSearchParams({ source_id: sourceId, target_id: targetId, position }),
  });
  return response.ok;
});
```

The host owns authorization, validation, persistence, and refresh when server
ordering differs from the requested placement. GVS uses `GridViewNavLevel`
(`draggable`, `droppable`, `accept_drop_types`, and `can_have_children`) to
allow only declared sources and targets, including empty branches. It awaits the handler and moves the DOM
only when the handler returns `true`; a missing handler, `false`, or an exception
leaves the tree unchanged. The handler also receives `treeId`, `sourceType`, and `targetType`. `position` is `inside` or `after` for current tree
targets. `extra={"root_drop_label": "Root"}` enables a root drop zone with
`targetId="root"` and `position="inside"`.

While dragging, GVS outlines the whole target subtree for `inside`, including
its child content, or draws a line across the subtree's lower edge for `after`.
The zone uses a faint fill and thin strokes; the title row itself is not
highlighted. The root drop zone uses a similarly light outline.

The runtime emits the cancelable `cm:nav-item-drop` event before it calls the handler. A listener can call
`preventDefault()` synchronously to refuse the drop. Without `drop_action`, the tree moves as soon as the
event is not cancelled and the level rules do not apply, so use `drop_action` for asynchronous writes. The drop configuration contains no URL, HTTP method, or executable callback.

This contract moves nodes within one `GridViewNav` tree. Dropping a table row,
file, or host-rendered item onto another component uses the host's own
interaction until that source and target have a separate GVS contract.
