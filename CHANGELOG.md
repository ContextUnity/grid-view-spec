# Changelog

All notable changes to this project are documented here.

## [2.4.1] — 2026-12-30

### Fixed

- **Dismissible content blocks** (`.cm-block.hidden`, `.cm-block[hidden]`): added `display: none !important` in `custom-block.css` so dismissing a callout or hiding a `show_content` block hides it on hosts without Tailwind CSS.
- **Action `reason` tooltips**: rendered `GridViewActionBase.reason` as `title` across `actions.html`, `_action_button.html`, `_action_link.html`, `_action_select.html`, and `toolbar.html` so disabled buttons and actions explain why on hover.
- **Client-search export links**: `SimpleTable.applyAllFilters()` now synchronizes `[data-cm-export-sync]` export links with the active client quick-search query (`q=`) and column filters.
- **Responsive toolbar collapse**: `requiredToolbarWidth()` now measures visible children of `.cm-toolbar-center` instead of the flex-grown container's `scrollWidth`, preventing sparse desktop toolbars from collapsing a single action icon into the `⋮` overflow menu.
- **Demo catalog fixes**: added the missing toolbar on `/elements/columns/` so the hidden `SKU` column can be enabled via column settings, passed `request` in `/elements/inline-edit/` so edits persist across reload, updated `/elements/toolbar/` and `/elements/column-settings/` try-it guidance (EN + UK), and aligned `demo/pyproject.toml` / `demo/uv.lock` with 2.4.x.

## [2.4.0] — 2026-12-30

### Added

- **Row mutation helpers** (`AgGridHost` and `SimpleTable`): `refreshRows(options)` and `removeRows(...)` update or remove rows in place without reloading the page; documented in `docs/reference/javascript.md`, `docs/tables/ag-grid.md`, `docs/tables/simple-table.md`, and `gridview_catalog` (`row_mutation_api`).
- **KPI cards (`KpiSpec`)**: optional `subtitle`, `delta`, `delta_tone`, `href` (validated via `BlockUrl` and rendered with `link_attr`), and `tooltip`.
- **Card tiles (`GridViewCard`)**: optional `badge`, `delta`, `delta_tone`, and `tooltip`.
- **Tables (`GridViewTable`)**: optional `empty_action_label`, `empty_action_href` (validated via `BlockUrl` and rendered with `link_attr`), and `loading_label` (wired to AG Grid `overlayLoadingTemplate`).
- **Columns (`GridViewColumn`)**: optional `copyable` (click-to-copy with `cm:notify` toast on `simple` tables) and `header_tooltip` (`title` on `simple` tables, `headerTooltip` on AG Grid).
- Updated `demo/demo/showcases/home.py` and `demo/demo/showcases/element_specs.py`, regenerated `frontend/src/types/generated/grid-view-spec.ts`, rebuilt static bundles, LLM context, and Zola docs site.

## [2.3.0] — 2026-12-27

### Security

2.2.1 and earlier are affected by both:

- A prepared link to the Django lazy route runs no script any more: an unknown `block_id` came back as unescaped HTML.
- The filter-dictionary route returns values only for the fields that a `FacetSource` declares. Before, a request could read any database path, such as `owner__password`.

### Breaking: Django

- The export, lazy, and filter-dictionary routes answer `403` until `GRID_VIEW_SPEC_GUARD` names a function that opens them; `"grid_view_spec.hosts.guard.allow_all"` opens them to everyone.
- URL names `api_grid_preferences`, `api_export_pdf`, `api_export_xlsx`, `lazy`, and `api_column_filter_dictionary` → `grid_view_spec:grid_prefs`, `:export_pdf`, `:export_xlsx`, `:lazy`, and `:filter_dictionary`.
- Your own URL list needs the namespace: `include((routes, "grid_view_spec"))`. `GRID_VIEW_SPEC_URL_NAMESPACE` names another one and replaces `GRID_VIEW_SPEC_EXPORT_PDF_URL`, `GRID_VIEW_SPEC_EXPORT_XLSX_URL`, `GRID_VIEW_SPEC_GRID_PREFERENCES_URL`, and `GRID_VIEW_SPEC_LAZY_URL`.
- A page that needs a route that is not mounted raises `ImproperlyConfigured` instead of linking to `/<route>`. Without the preferences route, the browser keeps presets itself.
- `GRID_VIEW_PDF_BACKEND` → `GRID_VIEW_SPEC_PDF_ENGINE`; `GRID_VIEW_XLSX_ENGINE` → `GRID_VIEW_SPEC_XLSX_ENGINE`. `manage.py check` reports the old settings and an unknown engine, which is an error instead of the default engine.
- `views.save_grid_settings` and the module `grid_preferences` → `views.save_grid_prefs`.
- Tags `export_pdf_href` and `export_xlsx_href`, and the module `hrefs` → `{% url 'grid_view_spec:export_pdf' %}`, or `DjangoGridViewHost(request).url_for("export_pdf", builder=…)`.
- Tags `ag_grid_cdn_url` and `echarts_cdn_url` → `{% grid_view_spec_assets part='js' force_ag_grid=True force_charts=True %}`.
- `conf.ag_grid_cdn_url()`, `conf.ag_grid_stylesheet_urls()`, and `conf.echarts_cdn_url()` → `conf.ag_grid_urls()` and `conf.echarts_url()`.
- Tag `sortable_cdn_url`, `GRID_VIEW_SPEC_SORTABLE_CDN_URL`, and `GRID_VIEW_SPEC_SORTABLE_VERSION`: delete them; column reordering needs no SortableJS.
- `backends.django.i18n` → `grid_view_spec.i18n.get_js_i18n_catalog(host)`.
- `backends.django.wire_templates` is gone: Django finds the tags and templates of the app itself, so `TEMPLATES` needs `APP_DIRS` or the `app_directories` loader.
- `throttle.export_throttle` and `ExportThrottleMixin` are gone: the package views count exports for each visitor, builder, and format. `GRID_VIEW_SPEC_EXPORT_LIMIT_KEY` names the visitor.
- `parse_infinite_params` raises `BadRequest` for more than 1000 rows, a wrong range, or invalid JSON. `max_page_size` changes the limit; an export must not send a row range through this parser.
- A `post` form of a spec contains the CSRF field itself; do not cache its HTML for several users.

### Breaking: Starlette and FastAPI

- `mount_page`, `page_route`, `render_page_html`, `grid_static_mount`, and `StarletteGridViewHost` → `grid = GridView(app, guard=…)` and `grid.page(request, spec=…, rows=…)`.
- Bundles are under `/grid/static/` instead of `/static/grid_view_spec/`.
- Nothing is stored without a store: pass `preferences=` and `current_user=` to `GridView`.
- The export, lazy, and filter-dictionary routes of `GridView` answer `403` without a `guard`.

### Breaking: hosts and Python API

- `GridViewHost.save_grid_prefs(subject_id, grid_id, prefs)` → `save_grid_prefs(subject_id, grid_id, *, col_presets=None, searches=None)`, also for `save` of a preference store; `None` keeps the stored part.
- A `GridViewHost` needs `hidden_form_fields()`; return `{}` for no fields.
- `GridViewHostConfig` has no route fields and no `sortable_cdn_url`; `hosts.DEFAULT_HOST_CONFIG` → `GridViewHostConfig()`.
- `FacetSource.column_field` is a mapping instead of a function, and lists every column with a set filter; `is_orm` is gone. An undeclared field answers `400`, an unknown grid `404`.
- `i18n.get_js_i18n_catalog_json(host)` → `json_script({"i18n": get_js_i18n_catalog(host)})` with `types.json.json_script`.
- `PdfOptions` is gone; it had no effect. PDF files load only `data:` addresses: pass `url_fetcher` to `register_pdf_export` for your own files.
- An unknown PDF or XLSX engine raises `ValueError`. A table without an exportable column raises `NoExportableColumnError`.
- `validate.codes` and `validate.chart_options` are gone: the codes are strings, listed under `diagnostic_codes` in the MCP catalog.
- `validate.refs.BLOCK_TYPES`, `block_ref_fields`, `collect_action_targets`, and `is_template_block` are gone without a replacement.

### Breaking: specs and validation

- A value of another JSON type than the schema states is `INVALID_WIRE` instead of being replaced or dropped, such as `"sortable": "yes"`.
- An unknown chart `aggregate`, `pie_variant`, `tooltip_kind`, or `y_axis_format`, and a pie or donut with another `aggregate` than `sum`, is `INVALID_CHART_OPTION_VALUE`.
- Duplicate ids are errors: `DUPLICATE_TAB_ID`, `DUPLICATE_FILTER_ID`, `DUPLICATE_COLUMN_ID`, and `DUPLICATE_COLUMN_GROUP_ID`.
- `INVALID_WIRE` replaces `invalid_wire`, and its `path` names the place, such as `blocks.0.columns.1.type`.
- `spec_from_wire`, the MCP tools, and patches refuse every data address on another site, such as a datasource. In Python, `policy=GridViewPolicy(allow_external_endpoints=True)` accepts them; the MCP server has `--policy-allow-external-endpoints`.
- JSON specs keep `clear_all`, `reload`, `drawer_search`, `hide_sole_section_header`, `server_only`, and `title`, which were dropped: `clear_all: false` now hides the button.
- Overlay `close_on_backdrop` and `close_on_escape` accept only booleans.
- A row value cannot move a link to another site: put the site in the link template.

### Breaking: search, filters, and exports

- The matching functions of `search.engine`, `smart`, `term_match`, `column`, `column_meta`, `column_scope`, `contract`, `params`, and `row_filter` → `search.parse_query` and `search.select_rows`. `parse_number`, `format_currency`, and `format_currency_parts` are gone.
- `build_expr_q`, `empty_field_q`, `apply_grid_filters`, `apply_grid_sort`, `parse_column_filters_from_request`, and `backends.django.queryset_search` → `backends.django.search.select_queryset(qs, plan, columns)` with a `ColumnSource(path, labels)` for each column.
- `apply_queryset_search` has no `columns`, `field_map`, and `term_q`: pass `fields` as a mapping to `ColumnSource`, or use `select_queryset` for `label:term` and column filters.
- `parse_infinite_params(request, table)` needs the table; its result has a `plan` instead of `filters`, `sort_model`, and `search_query`; `facet_value` → `facet_values`, which writes `True` and `False`.
- Row keys `<field>__export_raw` and `<field>__filter_tokens`, and `extra["filter_match"]`, are gone; a cell with several values is a list.
- Broken JSON or a wrong shape in `col_q`, `filters`, or `sort`, a wrong typed value, and a filter of a column without a `ColumnSource` answer `400`.
- An export has at most 1,000,000 rows: `GRID_VIEW_SPEC_MAX_ROWS` changes the limit, `None` removes it.
- `AssetTagPlan.page_config(i18n, data_locale)` needs the locale of the data.
- `types.ag_grid` (`AgGridPageSpec`, `AgGridColumnSpec`), `resolve_export_columns`, and `parse_active_col_ids` are gone → `export.columns.resolve_export_column_ids(table, ids)`, which reads the columns of the spec.
- A PDF prints rows only through a simple table: for an AG Grid page give the builder `replace(table, backend="simple", datasource=None)`. Rows without such a table and without a chart answer `400`.
- The export applies the search, filters, and sort of the address to the rows of a builder. Rows that the project has already searched need `search.RowPage(rows, len(rows))`.
- `render_pdf_html` is no longer in `backends.django.views` → `grid_view_spec.export`.
- A hidden column goes into a file when the user has made it visible: set `exportable=False` on a column that must never be exported.
- New dependency: `pyuca`.

### Breaking: browser

- `window.GridViewI18n`, `window.__GridViewAssets`, and `GridView.preferencesUrl` → the JSON element `<script type="application/json" id="grid-view-config">`; the asset tag writes it.
- The core bundle boots the page: remove your own `GridView.bootScope()` call at page load, and do not load it with `async`.
- `syncFilterChrome` of a table handle is gone: the page itself shows and hides its "clear all" buttons.
- `gridviewspec-ag-grid-cdn.js` is gone → `gridviewspec-ag-grid.min.js`.
- In a spec with several tables an AG Grid table reads `<table id>.q` and `<table id>.filters` from the page address: change your links to such pages. Requests to the server, and specs with one table, keep `q` and `filters`.

### Breaking: installation and MCP

- MCP `gridview_normalize` follows the `--policy-*` flags of the server; its `policy` argument can only refuse more.
- The `mcp` extra is gone → `pip install grid-view-spec` contains the server.
- The `pdf` extra needs WeasyPrint 68.
- `mcp.GridViewMcpPolicy` → `types.result.GridViewPolicy`.
- Patch operations with a missing or wrong field answer `PATCH_INVALID_OP`.

### Added

- The quickstart shows Django and FastAPI side by side, `demo/fastapi/app.py` is a complete FastAPI application, and the host guide has a ready store for saved views in SQLite.
- `GridView` for Starlette and FastAPI: pages, bundles, preferences, exports, lazy blocks, and filter values, with synchronous or asynchronous functions.
- Pages work under a strict Content Security Policy without a nonce.
- The validation rules ship as `grid-view-spec.rules.v2.json`, and the schema declares every default value.
- Simple tables start with the saved column presets of the signed-in user.

### Fixed

- Search in the browser and in Python gives the same rows: an unfinished query or one that does not fit the column hides nothing, `50% off` finds this text, `-word` excludes rows in AG Grid, and zero counts as empty in every number column.
- A sort in Python puts all numbers before texts and signs before digits, as the browser does.
- A header filter of a number or currency column takes the same syntax on the page, in AG Grid, and in an export: `20` means `=20`, `> 1 000` works, and text hides nothing. Before, a simple table searched the text `20`, and its export the number.
- The browser reads a number in a column with its own `CurrencyFormatter` in the locale of this column.
- The subtitle of a PDF or XLSX file names the values chosen in a column checklist.
- Values without a declared list follow the order of letters and numbers: `9` before `10`, `Є` before `Я`.
- A simple table sorts codes, versions, and ISO dates as text (`A-2` before `A-10`, `3.9` before `3.10`), numbers only in number and currency columns, and blank cells last in both directions. Before, `1 234,56` was 123456 and every date of 2024 was equal.
- The browser and Python read the same number from a text, in the locale of the data; `>1200 грн` finds rows in both. A currency column without a formatter shows `<field>_currency` or UAH.
- An export follows the search and the sort of the page, and a filtered one has no footer row.
- The database finds no repeated rows over related records, keeps a stable order, and finds `ß`, `İ`, and Cyrillic letters in either case. It differs from the page in places: a term with a space, such as `Alice Smith`, must be inside one column, and `select_queryset` sorts text by the database collation, without natural number order (`A-10` before `A-2`), with a blank-cells-last order that a plain index does not serve.
- Two AG Grid tables on one page keep their own search and filters after a reload.
- An AG Grid table without a datasource shows the rows of the spec. Before, it was empty.
- The search box of an AG Grid table without a datasource selects the rows of a simple table and of an export: `>10` compares numbers. Before, it hid them.
- A `GridView` without a preference store gives `current_subject_id()` the user of the request, as Django does. Before, it was `None`.
- A value that AG Grid offers as `45` or `true` finds the rows with `45.0` or `True`. Before, it found none, or the server answered `400`.
- Page links of a table with its own address keep an empty filter, so page 2 shows the same selection as page 1.
- A query that the user has not finished hides no rows.
- Two tabs that save presets and searches at the same time no longer lose one of them.
- Your own AG Grid stylesheet URLs no longer remove the AG Grid script, one can be set without the other, and AG Grid loads once.
- Templates of a project replace the asset templates of the package.
- PDF export uses the `title` parameter and the active language, and prints a hidden column only when the user has made it visible.
- XLSX export works with any spec id. A missing export library does not count against the export limit.
- A line or area chart series without its own color takes the `--cm-primary` color of the theme instead of a fixed blue.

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
[2.3.0]: https://github.com/ContextUnity/grid-view-spec/releases/tag/v2.3.0
[2.4.0]: https://github.com/ContextUnity/grid-view-spec/releases/tag/v2.4.0
[2.4.1]: https://github.com/ContextUnity/grid-view-spec/releases/tag/v2.4.1
[2.2.1]: https://github.com/ContextUnity/grid-view-spec/releases/tag/v2.2.1
[2.1.3]: https://github.com/ContextUnity/grid-view-spec/releases/tag/v2.1.3
