# Template and content blocks

## GridViewTemplate

Host-owned template fragments, placed in the layout or referenced by a header or overlay:

```python
GridViewTemplate(
    id="doctor_aside",
    template="dashboard/doctors/_aside.html",
    context={"doctor_id": 12},
)
```

| Mode | Renders |
|------|--------|
| `file` (default) | `template`, resolved and rendered by the host with the JSON `context` |
| `raw` | The string in `html`, unescaped; use it only for HTML that the host trusts |

`spec_from_wire`, the MCP tools, and A2UI patches reject `raw` blocks unless
`GridViewPolicy.allow_raw_html` is set, and reject `assets` unless `allow_template_assets` is set.
A spec built in Python renders both. `allow_template_file`
restricts A2UI patches only. See [Validation and wire](../spec/validation.md#policy).

Use for wizards, calculators, and domain UI that does not fit `GridViewForm`.

## GridViewContent

Short text, callouts, and empty-state messages inside the layout. `body` is plain text and is escaped.

| Role | Use |
|------|-----|
| `text`, `info`, `formula`, `empty`, `warning` | Plain inline body |
| `callout` | In-flow card with tone + optional title |
| `banner` | Full-width notice strip |

Fields: `body`, `tone`, and `extra.initial_hidden` for every role; `title` and `dismissible` for `callout` and
`banner`.

Full guide: [Content callout and banner](content-callout.md).

## Assets

| Scope | Field |
|-------|-------|
| Page-wide | `GridViewConfig.assets` |
| Table domain | `GridViewTable.assets` |

Both hold `GridViewTemplateAsset(id, kind, src, defer, module)` values; `kind` is `script`, `style`, or `module`.
The renderer emits them after the spec root and skips a repeated `id`. It does not emit
`GridViewTemplate.assets`: declare a fragment's scripts in `GridViewConfig.assets`.

Package bundles come from `{% grid_view_spec_assets %}`; do not list them in spec assets.
