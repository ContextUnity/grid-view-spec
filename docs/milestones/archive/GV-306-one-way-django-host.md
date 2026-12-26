---
id: GV-306
title: Safe data routes and one way to do each thing in the hosts
doc_type: contract
status: completed
owners:
- src/grid_view_spec/backends/
- src/grid_view_spec/hosts/
- src/grid_view_spec/mcp/catalog.py
- src/grid_view_spec/types/
- src/grid_view_spec/schema/
- src/grid_view_spec/validate/
- schema/
- src/grid_view_spec/templates/grid_view/spec/
- src/grid_view_spec/export/
- src/grid_view_spec/search/
- src/grid_view_spec/templates/grid_view/assets/
- src/grid_view_spec/render/
- tests/
- demo/
- docs/
- README.md
- .agents/skills/
- typings/weasyprint/
- src/grid_view_spec/templates/export/
invariants:
- 'INV-HOST-SAME-CONTRACT: Django and ASGI hosts have the same rules for access, file names, URLs, and errors. A difference is written down with its reason.'
- 'INV-DATA-ROUTES-CLOSED: Export, lazy-block, and filter-dictionary routes answer 403 until the host names a guard or opens them explicitly.'
- 'INV-ONE-WAY: Each host feature has one public name. An alias or a second mechanism is removed, not deprecated.'
acceptance_criteria:
- 'AC-1: GIVEN a Django project without a guard, WHEN a client calls an export, lazy-block, or filter-dictionary route, THEN it gets 403 and the log says how to open the route.'
- 'AC-6: GIVEN a request value with markup, WHEN a package route repeats it in an error, THEN the answer is plain text or JSON.'
- 'AC-7: GIVEN a field name that the grid does not declare, WHEN a client asks the filter dictionary for it, THEN the answer is 400 and no query runs.'
- 'AC-8: GIVEN a row value with slashes, a question mark, or braces, WHEN it fills a link template, THEN it stays one part of the path or query and the link stays on the site.'
- 'AC-2: GIVEN a file name with Cyrillic letters or quotation marks, WHEN the export is downloaded, THEN the Content-Disposition header is valid and the browser saves that name.'
- 'AC-9: GIVEN a spec from an untrusted source and the default policy, WHEN any of its addresses loads data or HTML from another site, THEN validation refuses it.'
- 'AC-3: GIVEN two anonymous visitors, WHEN one reaches the export limit, THEN the other can still export.'
- 'AC-4: GIVEN a package route that the project did not mount, WHEN a page needs its URL, THEN the page has no such control or a clear error is raised, and never a link to a path that does not exist.'
- 'AC-5: GIVEN the parity table of GV-301, WHEN it runs, THEN access, headers, and status codes match on all hosts.'
depends_on:
- GV-301
---

# Safe data routes and one way to do each thing in the hosts

## Outcome and purpose

The Django backend has the same kind of duplicates and unsafe defaults that GV-301 removes from the ASGI
hosts. This milestone gives both the same contract.

## Findings in the present code

| Place | Problem |
|---|---|
| `views.export_pdf`, `export_xlsx`, `load_lazy_block`, `column_filter_dictionary` | Open to everyone; the documentation leaves the protection to the project |
| `views.load_lazy_block` | An unknown `block_id` comes back as HTML without escaping, so a prepared link runs a script (confirmed, in 2.2.1 too) |
| `column_filter_dictionary` | The client can name any database path: `field=owner__password` returned password hashes in a test (confirmed). An unknown path answers 500 |
| `export/pdf/backends.py` | WeasyPrint loads every address in the HTML, also local files and internal servers. The package templates have no such address, a project template can |
| `hosts/preferences.py` | A saved text with a lone surrogate breaks the later pages of that user with 500 (all hosts) |
| `views` export limit | Spaces around `builder` make a new counter, and parallel requests are not counted correctly |
| Preferences | Two saves at the same time can lose one; a grid id longer than 100 characters is not checked before the database |
| `types/host.py` | No host reads the four route fields of `GridViewHostConfig` |
| `FacetSource.is_orm` | Without effect |
| `ag_grid/server.py` | `startRow=-5` answers 500 instead of 400, `endRow` has no limit, so one request can read a whole table, and deeply nested filter JSON answers 500 (confirmed) |
| Rules for untrusted specs | `allow_external_endpoints: false` checks edit and form addresses only; the data addresses of tables and galleries and `dictionary_url` may name another site (confirmed) |
| `form.html` | A form that posts has no CSRF token, so Django refuses it (confirmed) |
| `table.html` | A simple table starts with an empty list of saved column presets, also when the user has some |
| `export/columns.py` | When no column is exportable, all columns are exported, also hidden ones |
| `export/xlsx.py` | XlsxWriter writes an empty text over a merged cell |
| Answers with user data | No `Cache-Control: private, no-store`, so a shared cache can keep them |
| `render/row_template.py` | A row value goes into a link without encoding: `/{id}` with `/evil.com` becomes a link to another site (confirmed) |
| `pdf_response.export_file_response` | A Cyrillic file name turns the whole header into MIME text, and a quotation mark ends the name early |
| `throttle.export_throttle` in `views` | All anonymous visitors share one limit of five exports a minute |
| `throttle.ExportThrottleMixin` | A second implementation of the same limit, without users |
| `host.url_for`, `grid_preferences.py`, `hrefs.py` | Three resolvers for the same routes with three answers to a missing one: a link to `/<name>`, an empty text, an exception. Under a URL namespace all routes are missing |
| `urls.py` | The global route name `lazy` can collide with a name of the project |
| `column_filter_dictionary` | An unknown grid answers 200 with an empty list, so a typing error stays hidden |
| `host.render_host_template` | The template gets no request, so `{% csrf_token %}` is empty |
| `export/pipeline.py` | A PDF ignores the `title` parameter and the active language |
| `views` limit key | Without `AuthenticationMiddleware` every export answers 500 |
| `assets.py` | With own AG Grid stylesheet URLs, the AG Grid script loses its static URL and does not load |
| `grid_view_spec_assets part='ag_grid'` | Together with `part='js'` it loads AG Grid twice |
| `export/pdf/backends.py` | An unknown `GRID_VIEW_PDF_BACKEND` silently becomes WeasyPrint |
| `wire_templates.py` | Changes the project's `TEMPLATES` at start-up; a standard `templatetags/` package needs no such step |
| `urls.save_grid_settings`, `views.save_grid_settings` | Two aliases of `save_grid_prefs` |
| `i18n.get_js_i18n_catalog` | A second copy of the function in `grid_view_spec.i18n` |
| Template tags `ag_grid_cdn_url` and `echarts_cdn_url` | No known users; `grid_view_spec_assets` writes these tags |

## Public names after this milestone

- `GRID_VIEW_SPEC_GUARD`: import path of a function that receives the request. Only `True` lets it through.
- `grid_view_spec.hosts.guard.allow_all`: the explicit way to open the data routes, the same for all hosts. The
  export of the same name from `backends.starlette` goes away.
- `GRID_VIEW_SPEC_*` settings are the only configuration of the Django host. All of them have this prefix,
  also the PDF and XLSX engines.
- A Django system check reports an unknown engine, a removed setting, and a guard that cannot be imported.

## Consumers

| Consumer | What changes |
|---|---|
| nszu | names a guard; `save_grid_settings` goes away; its own URL list and the `api_*` names in `reverse()` and templates change to the package namespace; `GRID_VIEW_PDF_BACKEND` and the `*_URL` settings are renamed or removed; the medical-records export sends `endRow=500000` through `parse_infinite_params` and must read its rows without the request parser |
| contextunity-ext-commerce | names a guard; imports `column_filter_dictionary`; its facet source passes unknown fields on (`get(field, field)`) and must declare its fields; `api_column_filter_dictionary` changes to the package namespace |
| traverse-pim, pegasus | mounted routes need a guard |
| contextunity-erp | mounts the package routes in its test settings; needs a guard |
| ContextUnity Forge | gives its store and guard to `GridView` and deletes its own preference route, which calls `save_grid_prefs` with the old arguments |
| demo | opens its routes explicitly |

## Scope boundaries

- The database search is rewritten in GV-307; this milestone does not change its functions.
- A named guard decides on every package route, the preference route included, on every host. Without a
  guard only the preference route is open: it reads and writes only the values of the current user.

## Tasks in this milestone

### task: safe-rendering-and-exports

Edge cases:

- a template that is only `{field}` may hold a complete path of the same site -> the link works
- a field inside a longer template, such as `/items/{id}` -> its value is encoded as one part
- a PDF template names a local file or another server -> it is not loaded, unless the project allows that source
- an unknown PDF or XLSX engine -> an error that names the known ones
- no column is exportable -> a clear error and no file
- a PDF is asked for a table that cannot be printed -> a clear error; hidden and non-exportable columns are never printed

```yaml
task_ref: safe-rendering-and-exports
target: |
  Make links from row values, untrusted specs, forms, PDF, and XLSX safe and correct for every host.
scope:
- src/grid_view_spec/render/**
- src/grid_view_spec/export/**
- src/grid_view_spec/types/**
- src/grid_view_spec/schema/**
- src/grid_view_spec/validate/**
- schema/**
- src/grid_view_spec/templates/grid_view/spec/**
- src/grid_view_spec/hosts/export.py
- src/grid_view_spec/hosts/memory.py
- typings/weasyprint/**
- src/grid_view_spec/templates/export/**
- src/grid_view_spec/backends/django/host.py
- src/grid_view_spec/backends/django/views.py
- src/grid_view_spec/backends/django/pdf_response.py
- src/grid_view_spec/backends/starlette/services.py
- src/grid_view_spec/backends/fragment/html.py
- src/grid_view_spec/mcp/catalog.py
- tests/**
- docs/export/**
- docs/spec/**
- docs/blocks/**
- docs/llm/**
- docs/integration/host-contract.md
depends_on: []
```

### task: guarded-data-routes

Edge cases:

- the guard returns something else than `True`, or raises -> the request is refused
- `block_id`, `page`, `builder`, or a table id contains `<script>` -> no route answers with it as HTML
- a project uses the package views in its own URL list -> the same rule applies
- an unknown grid -> 404; a field that the grid does not declare -> 400
- negative, reversed, or very large row ranges and deeply nested JSON -> 400

```yaml
task_ref: guarded-data-routes
target: |
  Give Django the guard, errors, and headers of the ASGI hosts from shared code in hosts/, and accept only declared fields and bounded ranges.
scope:
- src/grid_view_spec/hosts/**
- src/grid_view_spec/search/facet_registry.py
- src/grid_view_spec/backends/**
- src/grid_view_spec/mcp/catalog.py
- tests/**
- demo/**
- docs/integration/**
- docs/filtering/**
- docs/llm/**
depends_on:
- safe-rendering-and-exports
```

### task: preferences-and-export-limit

Edge cases:

- a preference body is too large -> 413 on every host; a too long grid id or a lone surrogate -> 400
- one tab saves column presets while another saves searches -> both are kept
- two saves of the same part -> the later one wins
- an anonymous visitor -> the limit uses the session if there is one, else the client address; behind a proxy the
  project names its own key function, because the package cannot trust a header that a client can set
- spaces around `builder`, or parallel requests -> one counter, correctly counted
- a project without `AuthenticationMiddleware` -> exports work

```yaml
task_ref: preferences-and-export-limit
target: |
  Store preferences without lost updates or bad text, load saved column presets for simple tables, and count exports for each visitor.
scope:
- src/grid_view_spec/hosts/**
- src/grid_view_spec/backends/**
- src/grid_view_spec/render/**
- src/grid_view_spec/templates/grid_view/spec/**
- src/grid_view_spec/types/host.py
- src/grid_view_spec/mcp/catalog.py
- tests/**
- docs/integration/**
- docs/export/**
- docs/persistence/**
- docs/llm/**
depends_on:
- guarded-data-routes
```

### task: remove-duplicates

This task starts after GV-305, which changes the same asset files.

Edge cases:

- a removed name is imported -> the changelog names its replacement
- an old setting is still present -> a start-up check names the new one
- the routes are mounted under a URL namespace -> every package URL still resolves
- a project overrides an asset template in its own application -> the override is used

```yaml
task_ref: remove-duplicates
target: |
  Remove aliases, unused tags, and second mechanisms from the Django host, and keep one place for URL names and library versions.
scope:
- src/grid_view_spec/backends/django/**
- src/grid_view_spec/hosts/**
- src/grid_view_spec/types/host.py
- src/grid_view_spec/templates/grid_view/assets/**
- src/grid_view_spec/mcp/catalog.py
- tests/**
- demo/**
- docs/**
- README.md
- .agents/skills/**
depends_on:
- preferences-and-export-limit
```
