# Validation and wire format

## Python validation

```python
from grid_view_spec import validate_spec

result = validate_spec(spec)
if not result.ok:
    raise SystemExit([d.message for d in result.diagnostics])
```

`validate_spec` returns a `GridViewResult` with `.ok`, `.diagnostics`, and `.spec`. It does **not** raise on
errors. Each `GridViewDiagnostic` has `severity`, `code`, `path`, and `message`; `ok` is `False` when at
least one diagnostic has severity `error`.

Rendering does not validate. Call `validate_spec` first.

## Diagnostic codes

| Area | Codes |
|---|---|
| Structure | `DUPLICATE_BLOCK_ID`, `MISSING_LAYOUT_REF`, `MISSING_BLOCK_REF`, `INVALID_BLOCK_TYPE`, `NON_SERIALIZABLE_VALUE`, `INVALID_WIRE` |
| Header, tabs, overlays | `INVALID_HEADER_CONTENT`, `INVALID_TAB_TARGET`, `DUPLICATE_TAB_ID`, `INVALID_OVERLAY`, `INVALID_OVERLAY_CONTENT` |
| Toolbar, search, actions | `INVALID_BLOCK_TARGET`, `DUPLICATE_TABLE_SEARCH`, `INVALID_ACTION_TARGET` |
| Filters | `DUPLICATE_FILTER_ID`, `FILTER_TARGET_MISMATCH`, `INVALID_FILTER_STATE`, `INVALID_SET_FILTER_MODEL`, `FILTER_DRAWER_LAYOUT_INVALID`, `FILTER_DRAWER_SECTION_INVALID`, `FILTER_DRAWER_SECTION_UNKNOWN_FILTER`, `FILTER_DRAWER_SECTION_DUPLICATE_FILTER` |
| Tables | `DUPLICATE_COLUMN_ID`, `DUPLICATE_COLUMN_GROUP_ID`, `UNKNOWN_RENDERER`, `EDITABLE_WITHOUT_EDIT`, `EDIT_COMMIT_XOR`, `EDITOR_SELECT_WITHOUT_OPTIONS`, `INVALID_TABLE_SETTINGS` |
| Charts | `INVALID_CHART_OPTION_VALUE`, `UNKNOWN_CHART_OPTION` |
| Images | `IMAGE_NO_URL`, `GALLERY_NO_SOURCE` (warning) |
| Forms | `FORM_*`, `FIELDSET_UNKNOWN_FIELD`, `UNKNOWN_VALIDATOR_KIND`, `PATTERN_REQUIRES_VALUE`, `CUSTOM_VALIDATOR_MISSING_NAME` |
| Links and policy | `UNSAFE_LINK_URL`, `POLICY_DENIED` |
| Trusted style | `TRUSTED_CSS_VARS_DENIED` |

`gridview_catalog` returns the full list in `diagnostic_codes`.

## Policy

Pass `validate_spec(spec, policy=GridViewPolicy(…))` to change the defaults:

| `GridViewPolicy` field | Default | Effect |
|---|---|---|
| `allow_trusted_css_vars` | `False` | `trusted_style.css_vars` is an error unless this is `True` |
| `strict_unknown_config` | `False` | Undocumented `GridViewChart.options` keys are errors |
| `registered_renderers` | `()` | When set, a column renderer outside this list and the built-ins is an error |
| `registered_validators` | `()` | When set, a `custom` form validator outside this list is an error |
| `allow_template_file` | `True` | A2UI patches may add `mode="file"` template blocks |
| `allow_raw_html` | `False` | `spec_from_wire`, the MCP tools, and A2UI patches accept `mode="raw"` template blocks only when this is `True` |
| `allow_template_assets` | `False` | `spec_from_wire`, the MCP tools, and A2UI patches accept `config.assets` and block `assets` only when this is `True` |
| `allow_external_endpoints` | `False` | `spec_from_wire`, the MCP tools, and A2UI patches accept a data address or table `commit_endpoint` on another host only when this is `True` |

Wire input is untrusted. `spec_from_wire`, the MCP tools, A2UI intents, and A2UI patches answer
`POLICY_DENIED`, also for content inside an overlay, to:

- a `mode="raw"` template block, whose `html` renders unescaped (`allow_raw_html`);
- template assets, which the page loads as scripts and stylesheets (`allow_template_assets`);
- a data address or table `commit_endpoint` with a scheme or a host, such as
  `https://host/save` or `//host/save` (`allow_external_endpoints`). Backslashes count as slashes,
  and tab, newline, and leading control characters are ignored, as browsers read a URL. A
  `commit_endpoint` must stay on the site with `{id}` empty or filled, so `/{id}/save` and
  `{id}:save` are refused; `/orders/{id}/` and `{id}/save` are accepted.

A data address is one that the page loads data or HTML from, or sends a form to:

| Block | Data addresses |
|---|---|
| any | `lazy.endpoint` |
| table, gallery | `datasource.endpoint` |
| table | `column_source.endpoint`, `pagination.fragment_endpoint`, `extra.dictionary_url`, `options_endpoint` of a column filter |
| filters | `fragment_endpoint`, `facets_endpoint`, `options_endpoint` of a filter |
| nav | `extra.hx_get` and `extra.action_url` of an item, `extra.create_url`, `hx_get` of `extra.create_options` |
| form | `endpoint` |

Pass `policy=GridViewPolicy(…)` with the matching field only for wire data that the host wrote
itself. A spec built in Python is host code: `validate_spec` and the renderer do not apply these rules.

> [!WARNING]
> `allow_template_file` restricts A2UI patches only. A spec from untrusted JSON can name any template
> the host can resolve. Check `mode="file"` blocks in the host before rendering.

## Link URLs

A link URL is relative (path, `?query`, `#hash`, `//host`) or uses `http`, `https`, `mailto`, or
`tel`. Any other scheme, such as `javascript:`, `data:`, `vbscript:`, or `blob:`, is refused,
however it is spelled. The rule covers link and export actions, breadcrumbs, navigation items,
cards, row links, pagination endpoints, and form endpoints.

`validate_spec` reports `UNSAFE_LINK_URL`, for wire and Python specs alike. The renderer and the
browser runtime apply the same rule to URLs from row data, such as `{field}` values, `<field>__url`,
and `__row_url__`: the text is shown without a link.

A row link `href` such as `/orders/{id}/?tab={tab}` takes its values from the row:

- Each value is percent-encoded as one part of the path or query, so `a/b` becomes `a%2Fb`.
- An `href` that is one placeholder, such as `{url}`, takes a complete path of the same site from the
  row, not an absolute address.
- A row gets no link when its values change the site of the address or add a `.` or `..` part.
- A link to another site names the host in the `href` itself: `https://partner.example/{id}`.

## Wire JSON

```python
from grid_view_spec.validate import spec_from_wire, spec_to_wire

wire = spec_to_wire(spec)
result = spec_from_wire(wire)
if result.ok:
    restored = result.spec
```

`spec_from_wire` returns a `GridViewResult`, not a spec. It decodes, normalizes, and validates; a value
that cannot be decoded, including a non-object or a spec without an `id`, gives one `INVALID_WIRE`
diagnostic. Normalization sorts `blocks` by id;
the layout keeps its order.

Schema: `schema/grid-view-spec.v2.json` in the repository.

## Wire decoding

`grid_view_spec.wire_decode.decode_spec` rejects a wire object it cannot represent: an unknown block
`type`, an enum field (`search_mode`, `editor.type`, `presentation`, …) holding a value outside its
list, or a value of another JSON type than the schema states raises `WireError`, a `ValueError` that
names the field and what it accepts: `"sortable": "yes"` is an error, not `false`. An absent field takes
its default. So does `null` where the schema allows it; elsewhere `null` is a value of the wrong type.
`3.0` is an integer.

`spec_from_wire` and the MCP tools report the rejection as `INVALID_WIRE`. Its `path` is the place in
the wire object, with list positions from 0, such as `blocks.0.columns.1.type`. The codes of
`validate_spec` name a block, column, or field by its id instead: `blocks.orders.columns.status`.

A wire value or decoded spec may be nested at most 128 levels, counting every object and array.
`spec_from_wire` answers `INVALID_WIRE` past that, and so do the `render.a2ui` patch and intent
functions, including when an op would push the result past the limit. This error has no place inside
the spec. The MCP tools leave out of `data` an input that they refused for its depth. The MCP transport has its own JSON limit: a request far past 128 levels can be
dropped before it reaches a tool.

Some values fall back instead: the semantic tones (`GridViewContent.tone`, action `tone`,
`GridViewTab.badge_tone`) map `error` to `danger` and `warn` to `warning`, and any other unknown value to
an empty tone; an unknown action `variant` becomes `default`; a currency `precision` outside 0–6 becomes
2; a pagination `page` below 1 becomes 1, a negative `total` of a counter or a pagination becomes 0, and
sizes below 1 leave `page_size_options`. An empty string becomes the default in `currency` and `locale`
of a currency formatter and in `page_param`, `page_size_param` and `fragment_swap`; an empty `field` of
a counter and a blank `confirm` count as absent. Unknown keys are ignored.

## MCP tools

| Tool | Purpose |
|------|---------|
| `gridview_catalog` | Block types, registries, rules, accepted enum values, diagnostic codes |
| `gridview_schema` | JSON Schema fragment |
| `gridview_examples` | Fixture specs by case id |
| `gridview_validate` | Diagnostics on wire JSON |
| `gridview_normalize` | Canonical spec shape |
| `gridview_a2ui_catalog` | Block types and policy of the A2UI projection |
| `gridview_apply_patch` | Atomic A2UI patch ops |

Install: [MCP server](../tools/mcp-server.md). Contract file: `docs/grid-view-spec.mcp` (maintainer reference).

## A2UI projection

A2UI is an adapter over `GridViewSpec` — not a competing page builder. `apply_a2ui_patch` (in `grid_view_spec.render.a2ui`) returns
a `GridViewResult` with a new spec; one invalid operation aborts the whole patch.

Details: [Maintainer architecture](../maintainers/gridviewspec-architecture.md#a2ui-projection).
