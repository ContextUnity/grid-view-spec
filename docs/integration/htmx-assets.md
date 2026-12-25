# Assets and HTMX

## Required assets

| Asset | Loaded by |
|-------|-----------|
| `{% grid_view_spec_assets part='css' %}` | Host `<head>`, once per page |
| `{% grid_view_spec_assets part='js' force_core=True %}` | Before `</body>`, once per page |
| ECharts | The JS tag on chart pages, or the runtime on demand. The host adds nothing. |
| AG Grid scripts and styles | The JS and CSS tags when the page needs them, or the runtime on demand |

`{% render_grid_view_spec %}` marks which optional bundles a page needs, so the JS tag must
come after it. When a swapped fragment brings the first chart or AG Grid table to a page, the
runtime loads the missing bundle from the URLs in the
[page configuration](../reference/javascript.md#page-configuration), which the JS tag writes.

Load the main bundle **outside** HTMX-swapped fragments. Keep the order in which the tag writes the
scripts: `defer` works, `async` does not.

## Boot after HTMX swap

No host listener is required for normal swaps. The runtime listens to `htmx:afterSwap` and
`htmx:oobAfterSwap` and boots the swapped scope. Call `GridView.bootScope(root)` only after a
host performs a non-HTMX DOM mutation. It boots lazy blocks, simple tables, table editing,
filter bars, tabs, navigation trees, content actions, galleries, KPI, charts, and AG Grid
tables inside `root`.

## Lazy blocks

A lazy block renders a placeholder first and fetches its HTML later. It needs two settings:
`GridViewLazyDefaults(enabled=True)` on the page config, and `GridViewLazyBlock` on the block.

```python
from grid_view_spec.types import (
    GridViewConfig,
    GridViewLazyBlock,
    GridViewLazyDefaults,
    GridViewTable,
)

config = GridViewConfig(lazy=GridViewLazyDefaults(enabled=True))
table = GridViewTable(
    id="orders_table",
    columns=columns,
    lazy=GridViewLazyBlock(endpoint="", trigger="visible"),
)
```

| Field | Values | Effect |
|-------|--------|--------|
| `endpoint` | URL on the page's origin, or `""` | An empty value uses the host's `lazy` route with `page=<spec.id>` and `block_id=<block.id>` |
| `trigger` | `visible` (default), `load`, `manual` | When the runtime fetches. `manual` never fetches on its own |
| `method` | `get`, `post` | Falls back to `GridViewLazyDefaults.method` (`get`). The bundled Django view needs `get` |
| `placeholder` | `skeleton`, `spinner`, `empty` | Falls back to the page default (`skeleton`) |
| `timeout_ms` | integer | Falls back to the page default (`30000`) |

`GridViewLazyBlock.params` and `mode` are part of the wire format, but the bundled renderer and
runtime do not read them. Put extra query parameters in `endpoint`.

The runtime copies the page's query parameters to the request, replaces the placeholder with
the response, and boots it. On failure it adds the `cm-lazy-error` class to the placeholder.
The response becomes page HTML, so an endpoint on another origin, including a `data:` URL, fails
without a request, and a redirect to another origin fails as well.
Validation runs on the full spec before the first render.

To serve the bundled Django endpoint, register a loader: [Django — Lazy blocks](django.md#lazy-blocks).

## Content Security Policy

Package pages contain no inline script, no inline event handler, and no `javascript:` URL, and the
runtime does not use `eval`. A host needs no nonce and no `'unsafe-inline'` or `'unsafe-eval'` for
scripts. List the exact URL of each library that comes from another origin. This policy works for
tables, filters, column settings, AG Grid, charts, editing, and lazy blocks with the default URLs:

```text
default-src 'self';
script-src 'self'
  https://cdn.jsdelivr.net/npm/echarts@5.5.1/dist/echarts.min.js;
style-src 'self' 'unsafe-inline';
img-src 'self' data:;
font-src 'self' data:
```

- Add the URL of HTMX, if a CDN serves it. A source with a path must not contain a query string.
- `style-src 'unsafe-inline'` is needed: the package templates, AG Grid, ECharts, and HTMX set
  inline styles.
- `data:` serves the images and the icon font inside the stylesheets. Add the origins of your own images.
- AG Grid is a file of the package. With `GRID_VIEW_SPEC_AG_GRID_CDN_URL`, add that script URL, and
  the origin of its stylesheets to `style-src`. AG Grid evaluates string expressions such as
  `valueGetter: "data.a + data.b"`. The package writes none; use functions in your own column definitions.
- HTMX evaluates `hx-on`, `js:` values, and trigger filters (`click[ctrlKey]`). The package emits
  none of them, so you can turn this off:
  `<meta name="htmx-config" content='{"allowEval": false}'>`.
- The policy also applies to your own markup: raw HTML, host templates, and
  [host handlers](../reference/javascript.md) belong in script files.

## Page assets vs block assets

| Scope | Field |
|-------|-------|
| Page | `GridViewConfig.assets` |
| Table exception | `GridViewTable.assets` |
| Template | `GridViewTemplate.assets` |
