# Changelog

All notable changes to this project are documented here.

## [2.2.1] — 2026-12-25

### Added

- Typed column editors: `GridViewColumn.editor` takes a `GridViewEditor` (`text`, `number`, `select`,
  `checkbox`, `date`). AG Grid tables edit inline with the same row-commit contract as simple tables.
  A simple table dispatches `cm:row-saved` after each saved row. A select editor without options is the validation error
  `EDITOR_SELECT_WITHOUT_OPTIONS`.
- `KpiSpec.currency_formatter`, and `GridViewConfig.currency_formatter` as the default for every
  currency column and KPI item of a spec.
- `search_mode="toolbar"`: toolbar search without per-column filters.
- `apply_queryset_search(columns=..., field_map=...)` runs the whole toolbar syntax in the database:
  `label:term`, comparisons, ranges, `^prefix`, `suffix$`, wildcards, and `!term`.
- `compute_facets` in `grid_view_spec.search.facets`.
- JSON Schema `$defs` for nested shapes, including `GridViewColumn`, `GridViewEditor`,
  `GridViewTableEdit`, `GridViewDataSource`, `GridViewColumnSource`, `GridViewChart`, `KpiSpec`,
  `CurrencyFormatter`, and `DateTimeFormatter`; the generated TypeScript types follow.
- MCP `gridview_catalog` returns `enums`, `diagnostic_codes`, and `registries.editor_types`.
- `mount_page` is importable from `grid_view_spec.backends.fastapi`.

### Changed

- **Breaking:** `fastmcp` is installed only with the `mcp` extra. Install `grid-view-spec[mcp]` to run
  `gridviewspec-mcp`.
- **Breaking:** `GridViewTable.search_mode="per_column"` is now `"column"`.
- **Breaking:** wire decoding rejects an enum value outside its list instead of using the default. The
  error names the field and the accepted values; MCP tools answer `invalid_wire`.
- **Breaking:** column editors are read from `GridViewColumn.editor`; the `editor` key in
  `GridViewColumn.extra` has no effect.
- A commit for a row without an `id`, or with `id: None`, carries an empty `row_id` (`rowId` in a
  commit callback).
- The package ships light and dark `--cm-*` colour palettes, selected by `data-theme` or `.dark`.
- `echarts_theme` defaults to `"auto"` and follows the page theme; the default was `"dark"`.
- Entity header classes are `cm-entity-header*` instead of `cm-doctor-page__*`.
- `grid_view_spec.export.xlsx` has no Django import: `render_xlsx_workbook(report, *, engine="xlsxwriter")`
  returns the workbook bytes, `XLSX_CONTENT_TYPE` holds the MIME type, and the Django export view
  reads `GRID_VIEW_XLSX_ENGINE`.
- Module moves: `grid_view_spec.export.rows` to `grid_view_spec.search.row_filter`, and
  `grid_view_spec.backends.json.wire` to `grid_view_spec.render.context_wire`. `ExportRequestContext`
  is defined in `grid_view_spec.types.export_context`; `grid_view_spec.export` still exports it.
- **Breaking:** `spec_from_wire` and the MCP `gridview_validate`, `gridview_normalize`, and
  `gridview_apply_patch` tools reject a `mode="raw"` template block with `POLICY_DENIED`. Pass
  `policy=GridViewPolicy(allow_raw_html=True)` for wire data the host wrote itself. Python-built
  specs render raw HTML as before.
- **Breaking:** wire decoding requires a spec `id`; `{}` or a non-object gives `INVALID_WIRE`.
- **Breaking:** `StarletteGridViewHost.current_subject_id()` returns the authenticated user or
  `None`, not `"test-subject"`. Preferences are kept in one store per process.
- **Breaking:** link URLs must be relative or use `http`, `https`, `mailto`, or `tel`. Others are the
  validation error `UNSAFE_LINK_URL` and render without a link, also from row data.
  `GridViewNavItem` no longer raises on construction and accepts `mailto` and `tel`.
- **Breaking:** wire JSON nested deeper than 128 levels is rejected with `INVALID_WIRE`.
- **Breaking:** A2UI patches apply `allow_raw_html`, `allow_template_file`, and
  `allow_trusted_css_vars` to the blocks they bring in.
- **Breaking:** `spec_from_wire`, the MCP tools, A2UI intents, and A2UI patches reject `config.assets`
  and block `assets` with `POLICY_DENIED` unless `GridViewPolicy(allow_template_assets=True)` or
  `--policy-allow-template-assets` is set.
- **Breaking:** the same entry points reject a form `endpoint` or table `commit_endpoint` with a
  scheme or a host unless `allow_external_endpoints` (`--policy-allow-external-endpoints`) is set.
- **Breaking:** lazy blocks load only from the page's own origin; other endpoints and redirects show
  the error state.
- **Breaking:** row commits and preference saves send the CSRF token only to the page's own origin,
  and fail on a redirect to another origin.
- **Breaking:** XLSX export writes every string as text; a string starting with `=` is no longer a
  formula and a URL is no longer a hyperlink, also in a pre-built `XlsxReport`.

### Security

- AG Grid cells run no script from row data. Earlier releases are affected: a value or `<field>__url`
  with a quote broke out of an attribute in the built-in `image`, `thumbnail`, `link`, `button`, and
  `money` renderers, and a column with an unregistered renderer id inserted its value as HTML, also
  for data from the page's own data source.
- KPI cards built in the browser and the pie center-total and packages chart tooltips show labels,
  names, and values as text. Earlier releases are affected.
- A commit endpoint such as `/{id}/host` can no longer reach another host through a row without an
  `id`: nothing is posted, and wire input with such a template is refused. **Breaking:** rows without
  an `id` are not saved to any `{id}` endpoint.

### Removed

- `xlsx_response_from_report`; use `render_xlsx_workbook`.
- `bind_search_profile_for_column` and the modules `grid_view_spec.render.lazy`,
  `grid_view_spec.search.query_commit`, and `grid_view_spec.types.narrowing`.

### Fixed

- `gridviewspec-mcp` starts on Python 3.11.
- Toolbar search, in the browser and in Python: a lone `label:10..20` or `label:suffix$` reads only its
  column; `^prefix+suffix$` matches; `-^prefix`, `-suffix$`, and `!suffix$` test each cell; a quoted
  `">100"` or `"label:term"` is plain text.
- The AG Grid server endpoint answers HTTP 400 to malformed `filters` or `sort` JSON instead of
  ignoring it.
- NaN and infinity in `data-*` JSON payloads are written as `null`, so the browser can parse them.
- Charts with both `group_by` and `series` show one category per group.
- `GridViewCardGroups` is planned for assets and listed in the A2UI catalog.
- An inline edit answered with a redirect (an expired session) or a non-JSON body is reported as
  failed and reverted instead of shown as saved.
- Saving a search no longer clears the user's column presets, and saving presets no longer clears the
  searches. A redirected preference save is reported in the browser console.
- The gallery lightbox closes. Buttons and filter options with the `hidden` attribute stay hidden;
  this includes bulk action buttons until rows are selected.
- Link actions accept the targets `_blank`, `_self`, `_parent`, and `_top`, also on table row
  actions, and the toolbar "more" menu links to the action `href`.
- Disabled actions render as disabled.
- A filter value stored under the filter `id` or `param` is shown as selected.
- A `GridViewOverlay.spec` renders its blocks, with their assets.
- Exports apply value-list filters and search expressions, also on columns that are not exported, and
  select the same rows as the screen.
- XLSX export of a page without a simple table answers HTTP 400.
- The AG Grid server endpoint answers HTTP 400 to a non-integer `startRow` or `endRow`.
- MCP `gridview_apply_patch`: `move_block` with `after` inside one area lands behind that block,
  `add_block` honours `area_id` and `after`, and each operation reads the result of the earlier ones.
- `move_block` to another area removes the block from the old one.

## [2.1.3] — 2026-11-24

### Added

- Declared `facet_params` and `facets_endpoint` on `GridViewFilters` (schemas, wire decoder,
  templates, and generated TypeScript types) so hosts can route in-place facet refreshes to a
  lightweight fragment endpoint and skip HTML fetches for non-facet controls.
- Filter and grid lifecycle hardening: `replaceUrlPreservingState` across history updates, and
  filter card add/remove reconciliation that keeps card scroll and focus. See
  [Faceted filtering](docs/filtering/facets.md).

### Fixed

- Deduplicated `[data-cm-filter-input]` `Enter` followed by unchanged `blur`, cancelled pending
  650ms multiselect debounce timers on reset/clear, and resynchronized toolbar search inputs across
  `popstate`.
- Coordinated `clearAllFilters` across multiple bars while preserving `display-setting` controls and
  `navigate_on_change="0"`; preserved active search predicates when toggling tree branches in
  workspace drawers and composed workspace vs card searches independently.
- Cleared stale `window.agGrid` polling timers across HTMX swaps and guarded async grid init with
  `isCurrent()`.

## [2.1.2] — 2026-10-20

### Fixed

- Filter navigation records the active spec id in browser history so Back and Forward restore the
  correct grid view.
- AG Grid applies saved browser filters and URL filters during grid creation to avoid a duplicate
  datasource refresh; URL state takes precedence when both are present.

## [2.1.1] — 2026-10-13

### Added

- AG Grid date and datetime columns support `DateTimeFormatter` with escaped
  invalid-value fallbacks and locale-aware rendering.

## [2.1.0]

### Added

- `CurrencyFormatter` configures locale-aware currency formatting for both table
  backends. Per-row currency metadata, currency-specific precision, optional
  symbol colors, strict parsing, and empty-value handling are supported.
- Browser-local `GridView.PageState` namespaces persist page layout and table
  state by `GridViewSpec.id`, with optional `GridViewConfig.page_state_scope`.
- `GridViewGallery` adds a package-owned lightbox with thumbnails, overlay,
  keyboard controls, and optional datasource loading.
- Named view presets can store host-owned `pageState` through `PageStateHooks`;
  existing column-only presets remain supported.

### Changed

- Table adapters migrate supported legacy browser grid keys once, clear the old
  keys, and then persist table state through `GridView.PageState`. Existing
  `GridPreference` data and its server API remain unchanged.
- Charts adapt to light and dark themes and use compact layouts on narrow
  screens.

### Fixed

- Column settings use a viewport-limited dialog width, and toolbar stacking
  keeps idle search below filter panels while focused search and menus remain
  accessible above them.
- Chart renderers handle empty, missing, and custom-bound data without replacing
  valid chart state.

## [2.0.4] — 2026-09-03

### Added & Improved

- **Column Presets:** active preset checkmark indicator in dropdown and more menu; instructional empty state when no presets saved (`column_settings.no_presets_hint`).
- **Toolbar & Responsive Layout:** unified mobile breakpoint at 640px; scoped mobile filter header and vertical layout strictly to popover; preserved inline filter triggers when toolbar has no search field.
- **KPI Cards & Filters Alignment:** dynamic KPI card grid sizing (`repeat(auto-fit)`) across viewport widths; aligned filter controls to content start (`justify-content: flex-start`) on toolbars without search.
- **Filter Dropdown Widths:** flexible multiselect dropdown panel width on mobile (`min-width: max(100%, 180px)`) preventing label text truncation.
- **Backend Views:** handle optional request in `api_column_filter_dictionary`.

## [2.0.3] — 2026-08-30

### Documentation & Tooling

- Updated agent skills and repository adapter configuration (`.acdd/kilo.yaml`, `.agents/skills/*`).
- Added portfolio routing and planner documentation updates.

## [2.0.2] — 2026-08-03

### Fixed

- In a multi-table spec, client-side simple-table filtering refreshes static charts only from
  the primary simple table. Later summary tables no longer overwrite a worklist chart with
  unrelated or zero-valued data.

## [2.0.1] — 2026-08-03

### Added

- Faceted filtering: `GridViewFilters.facets` recompute each filter's options + counts on the currently filtered table (exclude-own). `FacetSource` registry + `compute_row_facets` (rows) / `compute_queryset_facets` (Django ORM) + package route `api_column_filter_dictionary` for AG-Grid set filters. `GridViewFilterOption.count` / `.disabled` carry counts; wire round-trips. See [Faceted filtering](docs/filtering/facets.md).
- CSS unification across table backends: one `--cm-*` / `--cm-table-*` / `--ag-*` token bridge; both `simple` and `ag_grid` tables follow the same palette. See [Theming with CSS tokens](docs/integration/theming.md).
- `GridViewFilters`: `navigate_on_change`, `fragment_endpoint` / `fragment_target` / `fragment_swap` for HTMX fragment refresh.
- `GridViewTable.hide_sole_section_header` (default `True`): when filtering leaves rows in exactly one section the section header is automatically hidden (it is redundant). Set to `False` to keep the header visible. See [Simple table § Section rows](docs/tables/simple-table.md#section-rows).
- Documented `__section__` / `section_label` row keys for group-header rows in simple tables.
- `GridViewToolbar.clear_all`: built-in “clear all filters and search” action.
- JSON Schema (`grid-view-spec.v2.json`): `GridViewFilterOption` def (`value`, `label`, `children`, `exclusive`, `meta`, `count`, `disabled`); `GridViewFilters.facets` / `navigate_on_change` / `fragment_*`.
- MCP `gridview_catalog`: `api_column_filter_dictionary` route + facet rules.
- **Generated TypeScript types** from `schema/grid-view-spec.v2.json` (single source of truth):
  `npm run gen:types` → `frontend/src/types/generated/`, re-exported from `frontend/src/types/spec.ts`.
  Drift gate: `npm run gen:types:check` (in `scripts/ci-gate.sh`) + `tests/test_ts_schema_parity.py`.
- Schema ↔ types sync: `$defs` for `GridViewCounter`, `GridViewFilterOption`, `GridViewTablePagination`,
  `GridViewCardGroup(s)`, `GridViewValidator`, `GridViewFieldCondition`, `GridViewFieldset`,
  `GridViewField`; `GridViewToolbar.reload`/`clear_all`; header `presentation="section"`; chart
  `data_source` value `grid_filtered`; set-filter `match` enum aligned to `exact`/`any_token`.
- Validation diagnostics: `editable_without_edit`, `edit_commit_xor`, `gallery_no_source` (warning),
  `image_no_url`, `unknown_validator_kind`, `pattern_requires_value`, `custom_validator_missing_name`,
  `form_field_duplicate_name`, `fieldset_unknown_field`, `invalid_block_target`, `trusted_css_vars_denied`.
- Browser-local column settings and working overlay actions.
- AG Grid set filters, export-column synchronization, and chart titles.

### Fixed

- MCP catalog now advertises all package-builtin renderers (`chip`, `period_pills`, `select`);
  these are recognized by `validate_spec` (`BUILTIN_RENDERERS`). Guarded by a catalog↔builtin test.
- Commerce stock grid: the “Wholesale prices” selector rebuilds columns via `column_source`
  (no full page reload); toolbar facet filters refresh the AG datasource with fresh URL state
  (filter-bar syncs the URL before notifying listeners). Computed price columns are not
  server-filterable (`agFilter: "none"`), and unresolvable column filters no-op instead of erroring.
- Simple Table and AG Grid toolbar/filter state stays synchronized without a full page navigation
  when an HTMX runtime is present.
- Dashboard KPI/chart binding is deterministic for multi-table layouts.
- Pie/donut slices aggregate by the declared `group_by` key in Python and the browser runtime.

## [2.0.0] — 2026-06-11

### Changed

- Published the package as `grid-view-spec`.
- Standardized the public Python module as `grid_view_spec`.
- Consolidated pages, rendering, assets, validation, and export around the typed `GridViewSpec` contract.
- Moved Django integration under `grid_view_spec.backends.django`.
- Updated template tags to `{% load grid_view_spec %}`.
- Shipped PDF/XLSX export through package-owned export pipelines.
- Django preferences use the `grid_view_spec_gridpreference` table.

[2.0.0]: https://github.com/ContextUnity/grid-view-spec/releases/tag/v2.0.0
[2.0.1]: https://github.com/ContextUnity/grid-view-spec/releases/tag/v2.0.1
[2.0.2]: https://github.com/ContextUnity/grid-view-spec/releases/tag/v2.0.2
[2.0.3]: https://github.com/ContextUnity/grid-view-spec/releases/tag/v2.0.3
[2.0.4]: https://github.com/ContextUnity/grid-view-spec/releases/tag/v2.0.4
[2.1.0]: https://github.com/ContextUnity/grid-view-spec/releases/tag/v2.1.0
[2.1.1]: https://github.com/ContextUnity/grid-view-spec/releases/tag/v2.1.1
[2.1.2]: https://github.com/ContextUnity/grid-view-spec/releases/tag/v2.1.2
[2.2.1]: https://github.com/ContextUnity/grid-view-spec/releases/tag/v2.2.1
[2.1.3]: https://github.com/ContextUnity/grid-view-spec/releases/tag/v2.1.3
