---
id: GV-301
title: One-call FastAPI and Starlette host with the Django feature set
doc_type: contract
status: completed
owners:
- src/grid_view_spec/hosts/
- src/grid_view_spec/backends/django/
- src/grid_view_spec/backends/starlette/
- src/grid_view_spec/backends/fastapi/
- src/grid_view_spec/templates/grid_view/assets/
- src/grid_view_spec/mcp/catalog.py
- tests/
- docs/integration/
- docs/concepts/backends.md
- docs/reference/python-types.md
- docs/maintainers/gridviewspec-architecture.md
- src/grid_view_spec/search/facet_registry.py
- src/grid_view_spec/export/registry.py
- src/grid_view_spec/export/pipeline.py
- docs/llm/grid-view-spec-llm-context.md
- .agents/skills/grid-view-spec-mcp/SKILL.md
- README.md
- demo/demo/templates/demo/
- demo/locale/
- docs/guides/i18n.md
- docs/reference/javascript.md
- docs/reference/template-tags.md
- frontend/src/column-settings/
- frontend/src/globals.d.ts
- src/grid_view_spec/render/block_registry.py
- src/grid_view_spec/render/spec_renderer.py
- src/grid_view_spec/types/host.py
invariants:
- 'INV-HOST-SINGLE-OWNER: Preference payload parsing, lazy block resolution, export dispatch, filter-dictionary counting, and the asset plan each have one framework-free owner in hosts/ or an existing core module. Django and ASGI adapters only translate requests, responses, and errors.'
- 'INV-HOST-LAYERS: hosts/ imports no backend and no web framework. Starlette is imported only under backends/starlette and backends/fastapi; Django only under backends/django.'
- 'INV-DJANGO-UNCHANGED: Django URL names, settings, template tags, public imports, status codes, and response bodies stay the same. The one exception: a preference body that cannot be parsed for any reason gets 400 instead of 500.'
- 'INV-ASGI-NONBLOCKING: Rendering, export builders, and other synchronous host callbacks started by GridView do not run on the event loop.'
- 'INV-HOST-ACCESS: The adapter grants no access of its own. Every data route passes the current request to the host callback, and one guard of the host decides for all of them. Only an explicit approval lets a request through; any other result or an error refuses it. Without a guard, the export, lazy-block, and filter-dictionary routes are closed.'
- 'INV-ASGI-ONE-WAY: GridView is the only public way to use the package in an ASGI application, and grid.page(template=...) is the only way to use an own page layout.'
acceptance_criteria:
- 'AC-1: GIVEN a FastAPI or Starlette app with one GridView(app) call, WHEN a route returns grid.page(request, spec=…, rows=…), THEN the response is a complete HTML page that loads exactly the bundles the spec needs, and every asset URL that the package serves answers 200.'
- 'AC-2: GIVEN a host with its own Jinja2 page, WHEN it renders the page through grid.page(template=...), THEN the functions grid_view and grid_view_assets in that template give the same block markup and asset tags as grid.page.'
- 'AC-3: GIVEN the same registered builders, loaders, and facet sources, WHEN Django, Starlette, and FastAPI receive equivalent export, lazy-block, filter-dictionary, and preference requests, THEN status codes, JSON bodies, block markup, and exported cell values match.'
- 'AC-4: GIVEN no preference store, WHEN a preference save arrives, THEN the answer says local_only and nothing is stored. GIVEN a store and an authenticated subject, THEN a later request reads the saved value, and one subject never reads the value of another.'
- 'AC-5: GIVEN a cross-origin or malformed preference save, WHEN it reaches the ASGI route, THEN it is rejected with a 4xx status and the store is unchanged.'
- 'AC-6: GIVEN the package, WHEN a developer looks for the ASGI entry point, THEN mount_page, page_route, StarletteGridViewHost, and the SortableJS settings no longer exist, and the documentation names their replacement.'
depends_on: []
closure:
  status: completed
  closed_at: 2026-12-25T20:55:31.679Z
  target_base: main
  target_base_commit: 4b8d171a51860469374ece2b75c308c27a1d1476
  task_receipts:
    asgi-pages-and-assets:
      run_id: GV-301-20261225173608-2467985-1
      node_cursor: root:asgi-pages-and-assets.deliver
      gate_id: deliver
      worker_id: gv301-reviewer-pages-3
      claim_revision: 1
      contract_revision: 2
      candidate_tree: 4e597aae976b600fc9fd7ea72850bfa81f7e5481
      committed_oid: 09b27d5296f79817c3c348d8725183cdec64c228
      accepted_at: 2026-12-25T19:30:01.047Z
      need_proofs:
        asgi-pages-and-assets.build:
          check_results:
          - domain: code
            check: seam
            passed: true
            summary: 'code.seam reached src/grid_view_spec/backends/starlette/grid_view.py::src.grid_view_spec.backends.starlette.grid_view.GridView in 1 hop(s): tests/test_gridviewspec_asgi.py::tests.test_gridviewspec_asgi._serve -> src/grid_view_spec/backends/starlette/grid_view.py::src.grid_view_spec.backends.starlette.grid_view.GridView'
            diagnostics: []
            execution_digest_salt: index_generation=f968accbe47e08785fdeed00e84c3c173080cbb56a8acc7c0f2b70ea700003f7;live_files_digest=e386194bb3d7fbad43a7a400c43469848ed6a08e64e04aa8e1ca220d8516ef53
          - domain: lint
            check: lint
            passed: true
            summary: lint.lint passed (12 warning(s), 31 rule(s) evaluated)
            diagnostics:
            - '[edit_pulse.new_file] src/grid_view_spec/backends/starlette/__init__.py:1 — new file absent at the baseline'
            - '[edit_pulse.new_file] src/grid_view_spec/backends/starlette/grid_view.py:1 — new file absent at the baseline'
            - '[edit_pulse.new_public_symbol] src/grid_view_spec/hosts/assets.py:62 — new public callable `required_bundles`'
            - '[edit_pulse.new_file] src/grid_view_spec/hosts/i18n.py:1 — new file absent at the baseline'
            - '[edit_pulse.new_public_symbol] src/grid_view_spec/hosts/i18n.py:19 — new public callable `shipped_text`'
            - '[xray.cochange] untouched sibling ''tests/test_gridviewspec_render_html.py'' relates to ''tests/test_gridviewspec_asgi.py'' (10 shared commits/callees)'
            - '[xray.cochange] untouched sibling ''src/grid_view_spec/mcp/fixtures.py'' relates to ''tests/test_gridviewspec_asgi.py'' (9 shared commits/callees)'
            - '[xray.cochange] untouched sibling ''src/grid_view_spec/wire_decode.py'' relates to ''tests/test_gridviewspec_asgi.py'' (9 shared commits/callees)'
            - '[xray.reuse_hint] src/grid_view_spec/backends/starlette/grid_view.py:124: reuse_hint (51% similar): ''_text_result'' resembles ''spec_to_wire'' at src/grid_view_spec/validate/wire.py:143 (31 inbound callers) — `def spec_to_wire(spec: GridViewSpec) -> WireObject:`'
            execution_digest_salt: index_generation=f968accbe47e08785fdeed00e84c3c173080cbb56a8acc7c0f2b70ea700003f7;live_files_digest=d065c5db9102ae40c8af4a7019227443457b2066cca83a71a1d99eb17b675cf1
          - domain: lint
            check: lint
            passed: true
            summary: lint.lint passed (0 warning(s), 31 rule(s) evaluated)
            diagnostics:
            - '[edit_pulse.new_file] src/grid_view_spec/backends/starlette/__init__.py:1 — new file absent at the baseline'
            - '[edit_pulse.new_file] src/grid_view_spec/backends/starlette/grid_view.py:1 — new file absent at the baseline'
            - '[edit_pulse.new_public_symbol] src/grid_view_spec/hosts/assets.py:62 — new public callable `required_bundles`'
            - '[edit_pulse.new_file] src/grid_view_spec/hosts/i18n.py:1 — new file absent at the baseline'
            - '[edit_pulse.new_public_symbol] src/grid_view_spec/hosts/i18n.py:19 — new public callable `shipped_text`'
            - '[xray.cochange] untouched sibling ''tests/test_gridviewspec_render_html.py'' relates to ''tests/test_gridviewspec_asgi.py'' (10 shared commits/callees)'
            - '[xray.cochange] untouched sibling ''src/grid_view_spec/mcp/fixtures.py'' relates to ''tests/test_gridviewspec_asgi.py'' (9 shared commits/callees)'
            - '[xray.cochange] untouched sibling ''src/grid_view_spec/wire_decode.py'' relates to ''tests/test_gridviewspec_asgi.py'' (9 shared commits/callees)'
            - '[xray.reuse_hint] src/grid_view_spec/backends/starlette/grid_view.py:124: reuse_hint (51% similar): ''_text_result'' resembles ''spec_to_wire'' at src/grid_view_spec/validate/wire.py:143 (31 inbound callers) — `def spec_to_wire(spec: GridViewSpec) -> WireObject:`'
            execution_digest_salt: index_generation=f968accbe47e08785fdeed00e84c3c173080cbb56a8acc7c0f2b70ea700003f7;live_files_digest=d065c5db9102ae40c8af4a7019227443457b2066cca83a71a1d99eb17b675cf1
          - domain: lint
            check: lint
            passed: true
            summary: lint.lint passed (0 warning(s), 31 rule(s) evaluated)
            diagnostics:
            - '[edit_pulse.new_file] src/grid_view_spec/backends/starlette/__init__.py:1 — new file absent at the baseline'
            - '[edit_pulse.new_file] src/grid_view_spec/backends/starlette/grid_view.py:1 — new file absent at the baseline'
            - '[edit_pulse.new_public_symbol] src/grid_view_spec/hosts/assets.py:62 — new public callable `required_bundles`'
            - '[edit_pulse.new_file] src/grid_view_spec/hosts/i18n.py:1 — new file absent at the baseline'
            - '[edit_pulse.new_public_symbol] src/grid_view_spec/hosts/i18n.py:19 — new public callable `shipped_text`'
            - '[xray.cochange] untouched sibling ''tests/test_gridviewspec_render_html.py'' relates to ''tests/test_gridviewspec_asgi.py'' (10 shared commits/callees)'
            - '[xray.cochange] untouched sibling ''src/grid_view_spec/mcp/fixtures.py'' relates to ''tests/test_gridviewspec_asgi.py'' (9 shared commits/callees)'
            - '[xray.cochange] untouched sibling ''src/grid_view_spec/wire_decode.py'' relates to ''tests/test_gridviewspec_asgi.py'' (9 shared commits/callees)'
            - '[xray.reuse_hint] src/grid_view_spec/backends/starlette/grid_view.py:124: reuse_hint (51% similar): ''_text_result'' resembles ''spec_to_wire'' at src/grid_view_spec/validate/wire.py:143 (31 inbound callers) — `def spec_to_wire(spec: GridViewSpec) -> WireObject:`'
            execution_digest_salt: index_generation=f968accbe47e08785fdeed00e84c3c173080cbb56a8acc7c0f2b70ea700003f7;live_files_digest=d065c5db9102ae40c8af4a7019227443457b2066cca83a71a1d99eb17b675cf1
      rollup:
        verified_invariants:
          applicable: []
          verified: []
    asgi-service-routes:
      run_id: GV-301-20261225173608-2467985-1
      node_cursor: root:asgi-service-routes.deliver
      gate_id: deliver
      worker_id: gv301-reviewer-routes
      claim_revision: 1
      contract_revision: 35
      candidate_tree: bb3a08f2087b7e12240770a131f3d54ad1266e92
      committed_oid: c32480231ca406a8a524c9cc5b60e4d93db2efc4
      accepted_at: 2026-12-25T20:39:53.644Z
      need_proofs:
        asgi-service-routes.build:
          check_results:
          - domain: code
            check: seam
            passed: true
            summary: 'code.seam reached src/grid_view_spec/backends/django/conf.py::src.grid_view_spec.backends.django.conf.ag_grid_version in 1 hop(s): tests/test_conf.py::tests.test_conf.test_ag_grid_cdn_url_default -> src/grid_view_spec/backends/django/conf.py::src.grid_view_spec.backends.django.conf.ag_grid_version'
            diagnostics: []
            execution_digest_salt: index_generation=c7aa65ab3408c93b47f0d29d957ad84f8ba276f30f1201e42c39cef2c1bd4ee9;live_files_digest=31c8b9b2c1a442a362ad7c0298f12c4d3c9c718f60f6205ab74bd287ee63b4c6
          - domain: lint
            check: lint
            passed: true
            summary: lint.lint passed (16 warning(s), 31 rule(s) evaluated)
            diagnostics:
            - '[edit_pulse.complexity_regression] demo/demo/templates/demo/base.html:176 — `anonymous@176:9` cognitive complexity 21 (limit 20, new)'
            - '[edit_pulse.new_public_symbol] src/grid_view_spec/backends/starlette/host.py:70 — new public callable `call_host`'
            - '[edit_pulse.new_file] src/grid_view_spec/backends/starlette/services.py:1 — new file absent at the baseline'
            - '[edit_pulse.new_public_symbol] src/grid_view_spec/backends/starlette/services.py:68 — new public callable `allow_all`'
            - '[edit_pulse.new_public_symbol] src/grid_view_spec/backends/starlette/services.py:109 — new public callable `service_routes`'
            - '[edit_pulse.new_public_symbol] src/grid_view_spec/hosts/export.py:98 — new public callable `content_disposition`'
            - '[xray.cochange] untouched sibling ''tests/test_gridviewspec_export.py'' relates to ''tests/test_gridviewspec_asgi.py'' (14 shared commits/callees)'
            - '[xray.cochange] untouched sibling ''src/grid_view_spec/wire_decode.py'' relates to ''tests/test_gridviewspec_asgi.py'' (13 shared commits/callees)'
            - '[xray.cochange] untouched sibling ''tests/test_gridviewspec_django_views.py'' relates to ''tests/test_gridviewspec_asgi.py'' (13 shared commits/callees)'
            - '[xray.reuse_hint] src/grid_view_spec/backends/starlette/host.py:95: reuse_hint (51% similar): ''_text_result'' resembles ''spec_to_wire'' at src/grid_view_spec/validate/wire.py:143 (31 inbound callers) — `def spec_to_wire(spec: GridViewSpec) -> WireObject:`'
            - '[xray.reuse_hint] frontend/src/column-settings/host.ts:383: reuse_hint (60% similar): ''anonymous@383:46'' resembles ''anonymous@61:40'' at frontend/src/column-settings/drawer-settings.ts:61 (0 inbound callers) — `(direction) =>`'
            - '[xray.reuse_hint] frontend/src/column-settings/host.ts:418: reuse_hint (51% similar): ''anonymous@418:54'' resembles ''anonymous@61:40'' at frontend/src/column-settings/drawer-settings.ts:61 (0 inbound callers) — `(direction) =>`'
            execution_digest_salt: index_generation=c7aa65ab3408c93b47f0d29d957ad84f8ba276f30f1201e42c39cef2c1bd4ee9;live_files_digest=ea84d446f95692e894aff3d0c59ebc0f398b31ae747c34b8a2f3e3f3477edf75
          - domain: lint
            check: lint
            passed: true
            summary: lint.lint passed (7 warning(s), 31 rule(s) evaluated)
            diagnostics:
            - '[edit_pulse.complexity_regression] demo/demo/templates/demo/base.html:176 — `anonymous@176:9` cognitive complexity 21 (limit 20, new)'
            - '[edit_pulse.new_public_symbol] src/grid_view_spec/backends/starlette/host.py:70 — new public callable `call_host`'
            - '[edit_pulse.new_file] src/grid_view_spec/backends/starlette/services.py:1 — new file absent at the baseline'
            - '[edit_pulse.new_public_symbol] src/grid_view_spec/backends/starlette/services.py:68 — new public callable `allow_all`'
            - '[edit_pulse.new_public_symbol] src/grid_view_spec/backends/starlette/services.py:109 — new public callable `service_routes`'
            - '[edit_pulse.new_public_symbol] src/grid_view_spec/hosts/export.py:98 — new public callable `content_disposition`'
            - '[xray.cochange] untouched sibling ''tests/test_gridviewspec_export.py'' relates to ''tests/test_gridviewspec_asgi.py'' (14 shared commits/callees)'
            - '[xray.cochange] untouched sibling ''src/grid_view_spec/wire_decode.py'' relates to ''tests/test_gridviewspec_asgi.py'' (13 shared commits/callees)'
            - '[xray.cochange] untouched sibling ''tests/test_gridviewspec_django_views.py'' relates to ''tests/test_gridviewspec_asgi.py'' (13 shared commits/callees)'
            - '[xray.reuse_hint] src/grid_view_spec/backends/starlette/host.py:95: reuse_hint (51% similar): ''_text_result'' resembles ''spec_to_wire'' at src/grid_view_spec/validate/wire.py:143 (31 inbound callers) — `def spec_to_wire(spec: GridViewSpec) -> WireObject:`'
            - '[xray.reuse_hint] frontend/src/column-settings/host.ts:383: reuse_hint (60% similar): ''anonymous@383:46'' resembles ''anonymous@61:40'' at frontend/src/column-settings/drawer-settings.ts:61 (0 inbound callers) — `(direction) =>`'
            - '[xray.reuse_hint] frontend/src/column-settings/host.ts:418: reuse_hint (51% similar): ''anonymous@418:54'' resembles ''anonymous@61:40'' at frontend/src/column-settings/drawer-settings.ts:61 (0 inbound callers) — `(direction) =>`'
            execution_digest_salt: index_generation=c7aa65ab3408c93b47f0d29d957ad84f8ba276f30f1201e42c39cef2c1bd4ee9;live_files_digest=ea84d446f95692e894aff3d0c59ebc0f398b31ae747c34b8a2f3e3f3477edf75
          - domain: lint
            check: lint
            passed: true
            summary: lint.lint passed (10 warning(s), 31 rule(s) evaluated)
            diagnostics:
            - '[edit_pulse.complexity_regression] demo/demo/templates/demo/base.html:176 — `anonymous@176:9` cognitive complexity 21 (limit 20, new)'
            - '[edit_pulse.new_public_symbol] src/grid_view_spec/backends/starlette/host.py:70 — new public callable `call_host`'
            - '[edit_pulse.new_file] src/grid_view_spec/backends/starlette/services.py:1 — new file absent at the baseline'
            - '[edit_pulse.new_public_symbol] src/grid_view_spec/backends/starlette/services.py:68 — new public callable `allow_all`'
            - '[edit_pulse.new_public_symbol] src/grid_view_spec/backends/starlette/services.py:109 — new public callable `service_routes`'
            - '[edit_pulse.new_public_symbol] src/grid_view_spec/hosts/export.py:98 — new public callable `content_disposition`'
            - '[xray.cochange] untouched sibling ''tests/test_gridviewspec_export.py'' relates to ''tests/test_gridviewspec_asgi.py'' (14 shared commits/callees)'
            - '[xray.cochange] untouched sibling ''src/grid_view_spec/wire_decode.py'' relates to ''tests/test_gridviewspec_asgi.py'' (13 shared commits/callees)'
            - '[xray.cochange] untouched sibling ''tests/test_gridviewspec_django_views.py'' relates to ''tests/test_gridviewspec_asgi.py'' (13 shared commits/callees)'
            - '[xray.reuse_hint] src/grid_view_spec/backends/starlette/host.py:95: reuse_hint (51% similar): ''_text_result'' resembles ''spec_to_wire'' at src/grid_view_spec/validate/wire.py:143 (31 inbound callers) — `def spec_to_wire(spec: GridViewSpec) -> WireObject:`'
            - '[xray.reuse_hint] frontend/src/column-settings/host.ts:383: reuse_hint (60% similar): ''anonymous@383:46'' resembles ''anonymous@61:40'' at frontend/src/column-settings/drawer-settings.ts:61 (0 inbound callers) — `(direction) =>`'
            - '[xray.reuse_hint] frontend/src/column-settings/host.ts:418: reuse_hint (51% similar): ''anonymous@418:54'' resembles ''anonymous@61:40'' at frontend/src/column-settings/drawer-settings.ts:61 (0 inbound callers) — `(direction) =>`'
            execution_digest_salt: index_generation=c7aa65ab3408c93b47f0d29d957ad84f8ba276f30f1201e42c39cef2c1bd4ee9;live_files_digest=ea84d446f95692e894aff3d0c59ebc0f398b31ae747c34b8a2f3e3f3477edf75
      rollup:
        verified_invariants:
          applicable: []
          verified: []
    shared-host-services:
      run_id: GV-301-20261225173608-2467985-1
      node_cursor: root:shared-host-services.deliver
      gate_id: deliver
      worker_id: gv301-reviewer-shared
      claim_revision: 1
      contract_revision: 1
      candidate_tree: da9ad5ace64c8637e38004cb88e24e36275ffbd4
      committed_oid: 871842d3df03a6f364278b860cb3dbcebfc53237
      accepted_at: 2026-12-25T18:28:58.006Z
      need_proofs:
        shared-host-services.build:
          check_results:
          - domain: code
            check: seam
            passed: true
            summary: 'code.seam reached src/grid_view_spec/backends/django/facets.py::src.grid_view_spec.backends.django.facets.queryset_value_counts in 1 hop(s): tests/test_facets.py::tests.test_facets.test_queryset_value_counts_groups -> src/grid_view_spec/backends/django/facets.py::src.grid_view_spec.backends.django.facets.queryset_value_counts'
            diagnostics: []
            execution_digest_salt: index_generation=222dac33b94952f0318c9015e9e9860c360d0734d3b52af5b204c860267b8692;live_files_digest=24a8f5971ed455db0cdb6de01dd4ce0eb1f0aa7e0273d19571c42d839bcb3049
          - domain: lint
            check: lint
            passed: true
            summary: lint.lint passed (21 warning(s), 31 rule(s) evaluated)
            diagnostics:
            - '[edit_pulse.new_public_symbol] src/grid_view_spec/backends/django/pdf_response.py:10 — new public callable `export_file_response`'
            - '[edit_pulse.new_public_symbol] src/grid_view_spec/backends/django/views.py:83 — new public callable `anonymous@83:12`'
            - '[edit_pulse.new_public_symbol] src/grid_view_spec/backends/django/views.py:108 — new public callable `anonymous@108:12`'
            - '[edit_pulse.new_file] src/grid_view_spec/hosts/assets.py:1 — new file absent at the baseline'
            - '[edit_pulse.new_public_symbol] src/grid_view_spec/hosts/base.py:25 — new public callable `require_sync_result`'
            - '[edit_pulse.new_file] src/grid_view_spec/hosts/export.py:1 — new file absent at the baseline'
            - '[xray.cochange] untouched sibling ''src/grid_view_spec/mcp/fixtures.py'' relates to ''tests/test_gridviewspec_export.py'' (13 shared commits/callees)'
            - '[xray.cochange] untouched sibling ''src/grid_view_spec/wire_decode.py'' relates to ''tests/test_gridviewspec_export.py'' (13 shared commits/callees)'
            - '[xray.cochange] untouched sibling ''tests/test_gridviewspec_render_html.py'' relates to ''tests/test_gridviewspec_export.py'' (12 shared commits/callees)'
            execution_digest_salt: index_generation=7f1734681e4b298b2d05470ffa2c0540135756b7ea771fa2345830ac6df167a0;live_files_digest=4c44008b06e3d62c5e7d37f256f82b6af55bdacc86dbf168d1ac2b2ba9c491bc
          - domain: lint
            check: lint
            passed: true
            summary: lint.lint passed (0 warning(s), 31 rule(s) evaluated)
            diagnostics:
            - '[edit_pulse.new_public_symbol] src/grid_view_spec/backends/django/pdf_response.py:10 — new public callable `export_file_response`'
            - '[edit_pulse.new_public_symbol] src/grid_view_spec/backends/django/views.py:83 — new public callable `anonymous@83:12`'
            - '[edit_pulse.new_public_symbol] src/grid_view_spec/backends/django/views.py:108 — new public callable `anonymous@108:12`'
            - '[edit_pulse.new_file] src/grid_view_spec/hosts/assets.py:1 — new file absent at the baseline'
            - '[edit_pulse.new_public_symbol] src/grid_view_spec/hosts/base.py:25 — new public callable `require_sync_result`'
            - '[edit_pulse.new_file] src/grid_view_spec/hosts/export.py:1 — new file absent at the baseline'
            - '[xray.cochange] untouched sibling ''src/grid_view_spec/mcp/fixtures.py'' relates to ''tests/test_gridviewspec_export.py'' (13 shared commits/callees)'
            - '[xray.cochange] untouched sibling ''src/grid_view_spec/wire_decode.py'' relates to ''tests/test_gridviewspec_export.py'' (13 shared commits/callees)'
            - '[xray.cochange] untouched sibling ''tests/test_gridviewspec_render_html.py'' relates to ''tests/test_gridviewspec_export.py'' (12 shared commits/callees)'
            execution_digest_salt: index_generation=7f1734681e4b298b2d05470ffa2c0540135756b7ea771fa2345830ac6df167a0;live_files_digest=4c44008b06e3d62c5e7d37f256f82b6af55bdacc86dbf168d1ac2b2ba9c491bc
          - domain: lint
            check: lint
            passed: true
            summary: lint.lint passed (1 warning(s), 31 rule(s) evaluated)
            diagnostics:
            - '[edit_pulse.new_public_symbol] src/grid_view_spec/backends/django/pdf_response.py:10 — new public callable `export_file_response`'
            - '[edit_pulse.new_public_symbol] src/grid_view_spec/backends/django/views.py:83 — new public callable `anonymous@83:12`'
            - '[edit_pulse.new_public_symbol] src/grid_view_spec/backends/django/views.py:108 — new public callable `anonymous@108:12`'
            - '[edit_pulse.new_file] src/grid_view_spec/hosts/assets.py:1 — new file absent at the baseline'
            - '[edit_pulse.new_public_symbol] src/grid_view_spec/hosts/base.py:25 — new public callable `require_sync_result`'
            - '[edit_pulse.new_file] src/grid_view_spec/hosts/export.py:1 — new file absent at the baseline'
            - '[xray.cochange] untouched sibling ''src/grid_view_spec/mcp/fixtures.py'' relates to ''tests/test_gridviewspec_export.py'' (13 shared commits/callees)'
            - '[xray.cochange] untouched sibling ''src/grid_view_spec/wire_decode.py'' relates to ''tests/test_gridviewspec_export.py'' (13 shared commits/callees)'
            - '[xray.cochange] untouched sibling ''tests/test_gridviewspec_render_html.py'' relates to ''tests/test_gridviewspec_export.py'' (12 shared commits/callees)'
            execution_digest_salt: index_generation=7f1734681e4b298b2d05470ffa2c0540135756b7ea771fa2345830ac6df167a0;live_files_digest=4c44008b06e3d62c5e7d37f256f82b6af55bdacc86dbf168d1ac2b2ba9c491bc
      rollup:
        verified_invariants:
          applicable: []
          verified: []
        review_summary: Shared host services owned by hosts/ and search/facet_registry.py; Django delegates
  rollup:
    verified_invariants:
      applicable: []
      verified: []
    decisions:
    - |-
      GV-301 blueprint decisions (gv301-architect).
      D1 grid.page()/grid.fragment() are plain calls returning a Response subclass that renders in the thread pool when it is sent. The spec example returns grid.page(...) from an async route without await, so a coroutine would break it and eager rendering would block the event loop (INV-ASGI-NONBLOCKING). rows is a loaded sequence, not a callable.
      D2 One GridView class in backends/starlette; backends/fastapi re-exports it. Routes and static files live under one prefix (default /grid) with package-owned route names; URLs are path-only and keep the mount prefix/root_path.
      D3 Shared services in hosts/ (preferences, lazy, export, assets) plus the dictionary count in search/facet_registry.py. Block rendering stays with the adapters because hosts/ may not import backends/fragment.
      D4 Preference POST protection: accept Sec-Fetch-Site same-origin/none, reject other values; without that header compare the Origin host with Host; neither header means a non-browser client. No token and no browser runtime change.
      D5 Preference store is synchronous (get/save, the MemoryPrefs shape). Without a store the GridView host has no subject, so saves answer local_only. Subject stays AuthenticationMiddleware's scope user.
      D6 mount_page/page_route/StarletteGridViewHost stay unchanged, including where a rows callable runs (AC-6 over INV-ASGI-NONBLOCKING for the legacy helpers).
    - 'GV-301 decision, extends message 34 (D1-D4 and D6 stand) and replaces the identity part of D5. GridView takes one optional user function: it receives the request and returns a user id string or None, sync or async. None or an empty string means anonymous, with no fallback to the middleware user. Without the function, StarletteGridViewHost identity applies; without both, the request is anonymous. The user is resolved at most once per request, only when a store is configured, before the store is called. An error in the function is not turned into anonymous. An async function cannot be awaited inside a host template that is rendered on the event loop; that case raises a clear error, while a template rendered in a sync route works. Blocker 35 is resolved by the spec amendment in 0eca0a9.'
    - |-
      GV-301 decisions after review message 44. Messages 34 (D1-D4, D6) and 40 stand, with these additions. F1-F4 and N1-N3 were checked against the source and are correct.
      R1 File templates: GridView takes the host's Jinja2 environment as one option. It renders template blocks, header asides, and overlay bodies, and carries the grid_view and grid_view_assets functions. No environment or an unknown name is an error. InMemoryHost stays unchanged: package tests, docs examples, and nszu test_doctor_page_grid_baseline.py use it.
      R2 A ValueError from the lazy loader, sync or async, is part of the shared contract: 400 with its text.
      R3 Guard approval is the value True and nothing else. A returned response is sent as the refusal. None, False, truthy values, and any other value give 403. An exception refuses: an HTTP error keeps its answer, anything else is the app's 500. This differs from the reviewer's proposal that None allows, because a guard with a forgotten return would then open every route.
      R4 Same class of gap, found while checking the other host methods. (a) translate: InMemoryHost and StarletteGridViewHost return the raw msgid, so labels show 'search.clear'; Django shows text from the shipped catalogs, and Forge copied English strings to avoid it (dashboard/grid_i18n.py). GridView reads the shipped catalog of config.default_locale by default; a host function comes first. (b) url_for: an unknown route silently becomes /<name>; the GridView host resolves the package routes itself and raises for a name that no route has. (c) The filter dictionary has no logical route name, so a spec cannot learn its URL on a prefixed app; GridView exposes the path of a package route for a request. Preferences and identity were already covered; filter_state_from_request matches Django.
    - 'Added requirement: GridView takes an optional per-request CSP nonce function; every inline script from grid.page() and the Jinja2 asset function carries the nonce; without it the output is unchanged. Reason: ContextUnity Forge (contextunity/services/forge), the only real Starlette consumer, runs under a nonce policy. Include Forge in every later consumer check.'
    - 'asgi-pages-and-assets build notes. (1) CSP nonce added on the coordinator''s request: GridView(csp_nonce=fn); scope extended to templates/grid_view/assets/** for it; no attribute without a nonce, so Django output is unchanged. (2) Deviation from the slice: the GridView request host extends InMemoryHost, not StarletteGridViewHost. It overrides everything StarletteGridViewHost adds, and this keeps the process-wide MemoryPrefs of the old helpers out of GridView. The first attempt also failed lint: acdd links host protocol calls in render/ and hosts/ to a subclass three levels below GridViewHost. asgi-service-routes needs the AuthenticationMiddleware identity: reuse StarletteGridViewHost.current_subject_id by extracting a function, do not subclass. (3) The entry middleware is the innermost user middleware, so it sees a root_path set by application middleware; a response made by an outer middleware itself cannot use grid.page. (4) hosts/export.py now accepts async builders by type; widening export/registry.py then leaves type errors only in export/pipeline.py, which is in the asgi-service-routes scope. hosts/lazy.py is unchanged: awaiting an async loader registered with register_lazy_page_loader needs src/grid_view_spec/hosts/lazy.py in that scope.'
    - '{"approved_max_net_loc": 640, "reason": "Ceiling for async stores, HTMX, closed routes, and the asyncpg example. The removal of the template globals, the old ASGI API, and the nonce must bring the real number well below it."}'
    deferred_findings:
    - |-
      Builder notes from gv301-reviewer-2, none blocking.
      B1 (task 2) spec/template.html:5-6 renders an empty div for mode=file with an empty template name, without calling the host, and validate/ has no rule for it. Outside the spec edge case (a block that names a file); decide whether GridView refuses it.
      B2 (task 2) Starlette routing.py:403-414 keeps only the outermost app_root_path. For a child app with a further inner mount, the prefix of the child app must be recorded when the request enters that app.
      B3 (task 2) hosts/base.py and GridViewHostConfig carry route names that StarletteGridViewHost ignores. Reuse the ROUTE_ constants for logical names and state whether the config fields apply.
      B4 (task 2) default_locale may be a regional or unshipped code: fall back to the base language, then en, never to msgids.
      B5 (task 3) Starlette GET routes also answer HEAD, while Django require_GET answers 405. Choose one and put it in the parity table; the guard must run for HEAD.
      B6 (task 3) Judge the guard result by identity with True after awaiting it.
      B7 (task 3) Cap 485 is tight; reviewer estimate 480-540. If it will pass 500, split serially: first the guard with export, lazy and dictionary routes; then the user function, store, preference route and origin check. Bring the guard first so no data route exists without it.
    - |-
      shared-host-services.review notes (gv301-reviewer-shared), none blocking.
      S1 (asgi-service-routes) Async builders and loaders work on top of the shared services: run the service in the thread pool and bridge the awaitable with anyio.from_thread (loader: a Starlette registration wrapper; builder: dataclasses.replace(entry, builder=...)). Prototype passed, awaited on the event-loop thread, ValueError -> 400. But widening PdfBuilderFn/XlsxBuilderFn in export/registry.py breaks basedpyright at hosts/export.py:110 and :123, because _sync_builder (hosts/export.py:97) accepts only a synchronous return type. That file is not in the asgi-service-routes scope: extend the scope, or widen the annotation in asgi-pages-and-assets, which has hosts/**.
      S2 (asgi-pages-and-assets) No test reads the values of the runtime manifest (hosts/assets.py:120-144): swapping chartsPlugin or agGridCdn, emptying preferencesUrl, or dropping the JavaScript escape of preferencesUrl passes the asset and Django tests. Old and new Django output are equal in 768 asset cases, so this is a test gap, not a defect. Assert the manifest and a hostile URL when the Jinja2 asset function is added.
      S3 No test in tests/ covers a custom filename_fn, the PDF inline disposition, a builder ValueError that must stay 500, the exclude value passed to apply_filters, or the sort order in dictionary_values. Add them as rows of the host parity table.
      S4 A filename_fn that itself raises ExportTableNotFoundError now answers 400 under Django instead of 500 (backends/django/views.py, xlsx_file inside the try). No known consumer does this.
    - 'Not blocking, owner: asgi-service-routes documentation or a later change. The emitted-asset state of grid_view_assets belongs to the request scope. If a host template calls grid_view_assets and then fails, an error page rendered for the same request gets no CSS or JavaScript tags (reproduced: the error template output was only its own text). Django''s request flags are written the same way, so this follows the reference pattern. Document it, or keep the state per template render.'
    - 'Review round 3 of asgi-pages-and-assets: PASS. Not blocking, owner asgi-service-routes (it edits the host docs). D1: no docstring or documentation says that in a template which the application renders itself, grid_view and grid_view_assets use the innermost GridView that the request entered; only the behaviour exists (starlette/grid_view.py:365 _template_host; GridView docstring :204-213). Add one sentence there and in docs/concepts/backends.md. D2: a macro imported without context ({% from "m.html" import show %}) that calls these functions fails with the RuntimeError about the missing request (:369), also under page(template=), because Jinja2 gives it only the environment globals. This is an error, never the wrong GridView. The same sentence should say: import such macros "with context".'
    - 'Found while building asgi-service-routes; none is in its scope. (1) SECURITY, Django, older than this run: backends/django/views.py load_lazy_block answers 400 with HttpResponse(str(exc)), whose type is text/html. GET /grid/lazy/?page=<registered page>&block_id=<script>alert(1)</script> returns the script unescaped (reproduced). INV-DJANGO-UNCHANGED kept me from changing it; remedy: content_type=''text/plain; charset=utf-8'', as export_xlsx has. The ASGI route answers text/plain. (2) templates/grid_view/spec/spec.html writes the scripts of GridViewTemplateAsset without a CSP nonce; the host contract now says so. (3) Worktree index: acdd verify needs --db with an isolated file, because main has moved (OVERLAY_POLICY_DRIFT), and npm ci in frontend/. (4) Reviewer S4 stays: a filename_fn that raises ExportTableNotFoundError answers 400 on every host.'
    - 'Review of asgi-service-routes: PASS. Not blocking. N1 starlette/host.py:140 get_grid_prefs raises LookupError for a grid that was not loaded. This is right (no builder in demo or nszu reads preferences; host-contract.md says so) but has no test. A builder or loader that itself calls render_html(spec, rows, host=host) works on Django and gives 500 on ASGI for a signed-in user with a store: add one row for it. N2 hosts/preferences.py:18 accepts a lone surrogate ("\ud800") in searches; the save answers 200 and that user own pages then give 500 (UnicodeEncodeError) until the value is replaced. The parser is shared with Django and older than this task; remedy: refuse text that does not encode to UTF-8 with 400. N3 test_gridviewspec_host_parity.py does not state every intended difference: no guard gives 403, a missing library gives 501, a non-ASCII file name gives filename*, a too large body gives 413. These are tested in test_gridviewspec_asgi.py and only partly documented. Asynchronous functions run in the table on Starlette only. N4 docs/index.md:109 still says "ASGI page routes & helper middleware". N5 CHANGELOG has no entry for the removals; the release must list them. N6 nszu src/templates/base.html:526 uses {% sortable_cdn_url %}: every page that extends it fails with TemplateSyntaxError on the new version until that line is deleted.'
  metrics_summary:
    decisions_count: 6
    deferred_findings_count: 6
    failed_traces: 1
    passed_traces: 10
    task_receipts_count: 3
    tasks_cancelled: 0
    tasks_completed: 3
    tasks_total: 3
    total_claims: 21
    total_review_cycles: 3
    total_traces: 12
---

# One-call FastAPI and Starlette host with the Django feature set

## Outcome and purpose

A spec renders the same markup under every host, but only Django ships the services around it.
FastAPI and Starlette applications write their own asset tags, export routes, lazy-block route,
filter-dictionary route, and preference endpoint, and `mount_page` gives the spec and rows no access
to the request. This milestone gives ASGI applications one entry object:

```python
app = FastAPI()
grid = GridView(app)


@app.get("/orders")
async def orders(request: Request):
    page = load_orders(request.query_params)
    return grid.page(request, spec=page.spec, rows=page.rows)
```

## Scope boundaries

- Facet counts and search on ASGI hosts work on the rows that the host passes. Database search for
  SQLAlchemy or another ORM is outside this milestone.
- The package ships no preference tables for ASGI hosts. The host supplies a store with `get` and `save`.
- Authentication stays in the host. The host can pass one function that names the current user for a
  request; without it, the user of Starlette's authentication middleware is used.
- Export throttling stays a Django feature. ASGI hosts limit requests in their own middleware.
- The browser runtime and the wire format stay unchanged.

## Prerequisite

The repository owner adds `fastapi`, `starlette`, and `httpx` to the `dev` dependency group before the
first claim, because `pyproject.toml` and `uv.lock` are protected paths. The current test environment has
no FastAPI, so no test calls `mount_page`.

## Current consumers

| Surface | Consumers that stay compatible |
|---|---|
| `register_lazy_page_loader` | nszu `doctors_list.py`, the demo, `test_gridviewspec_django_views.py` |
| `DjangoExportContext` | the demo, nszu tests, `test_gridviewspec_export.py` |
| `build_assets_context` | Django template tags |
| `mount_page`, `page_route`, `grid_static_mount`, `StarletteGridViewHost` (removed) | ContextUnity Forge, `mcp/catalog.py`, `README.md`, the MCP skill, host documentation, the demo install page |

## Tasks in this milestone

### task: shared-host-services

Move the framework-free logic out of the Django views. Follow the existing split between
`export/pipeline.py` (core) and `backends/django/export.py` (request adapter).

Edge cases:

- invalid preference JSON, or a payload without `grid_id` -> the same 400 answers as today
- a preference payload with only `searches` -> stored column presets stay
- unknown export builder or lazy page -> 404; missing or unknown `block_id` -> 400
- unknown facet source, or an empty `field` -> an empty value list with status 200

```yaml
task_ref: shared-host-services
target: |
  Give preference payload handling, lazy-loader registration and resolution, export dispatch, filter-dictionary counting, and the asset plan one framework-free owner each, and make the Django backend their first consumer with unchanged behavior and import paths.
scope:
- src/grid_view_spec/hosts/**
- src/grid_view_spec/backends/django/**
- src/grid_view_spec/search/facet_registry.py
- src/grid_view_spec/templates/grid_view/assets/**
- tests/test_gridviewspec_django_views.py
- tests/test_gridviewspec_export.py
- tests/test_facets.py
- docs/maintainers/gridviewspec-architecture.md
tags:
- default
contract_revision: 1
status: completed
receipt:
  run_id: GV-301-20261225173608-2467985-1
  node_cursor: root:shared-host-services.deliver
  gate_id: deliver
  worker_id: gv301-reviewer-shared
  claim_revision: 1
  contract_revision: 1
  candidate_tree: da9ad5ace64c8637e38004cb88e24e36275ffbd4
  committed_oid: 871842d3df03a6f364278b860cb3dbcebfc53237
  accepted_at: 2026-12-25T18:28:58.006Z
  need_proofs:
    shared-host-services.build:
      check_results:
      - domain: code
        check: seam
        passed: true
        summary: 'code.seam reached src/grid_view_spec/backends/django/facets.py::src.grid_view_spec.backends.django.facets.queryset_value_counts in 1 hop(s): tests/test_facets.py::tests.test_facets.test_queryset_value_counts_groups -> src/grid_view_spec/backends/django/facets.py::src.grid_view_spec.backends.django.facets.queryset_value_counts'
        diagnostics: []
        execution_digest_salt: index_generation=222dac33b94952f0318c9015e9e9860c360d0734d3b52af5b204c860267b8692;live_files_digest=24a8f5971ed455db0cdb6de01dd4ce0eb1f0aa7e0273d19571c42d839bcb3049
      - domain: lint
        check: lint
        passed: true
        summary: lint.lint passed (21 warning(s), 31 rule(s) evaluated)
        diagnostics:
        - '[edit_pulse.new_public_symbol] src/grid_view_spec/backends/django/pdf_response.py:10 — new public callable `export_file_response`'
        - '[edit_pulse.new_public_symbol] src/grid_view_spec/backends/django/views.py:83 — new public callable `anonymous@83:12`'
        - '[edit_pulse.new_public_symbol] src/grid_view_spec/backends/django/views.py:108 — new public callable `anonymous@108:12`'
        - '[edit_pulse.new_file] src/grid_view_spec/hosts/assets.py:1 — new file absent at the baseline'
        - '[edit_pulse.new_public_symbol] src/grid_view_spec/hosts/base.py:25 — new public callable `require_sync_result`'
        - '[edit_pulse.new_file] src/grid_view_spec/hosts/export.py:1 — new file absent at the baseline'
        - '[xray.cochange] untouched sibling ''src/grid_view_spec/mcp/fixtures.py'' relates to ''tests/test_gridviewspec_export.py'' (13 shared commits/callees)'
        - '[xray.cochange] untouched sibling ''src/grid_view_spec/wire_decode.py'' relates to ''tests/test_gridviewspec_export.py'' (13 shared commits/callees)'
        - '[xray.cochange] untouched sibling ''tests/test_gridviewspec_render_html.py'' relates to ''tests/test_gridviewspec_export.py'' (12 shared commits/callees)'
        execution_digest_salt: index_generation=7f1734681e4b298b2d05470ffa2c0540135756b7ea771fa2345830ac6df167a0;live_files_digest=4c44008b06e3d62c5e7d37f256f82b6af55bdacc86dbf168d1ac2b2ba9c491bc
      - domain: lint
        check: lint
        passed: true
        summary: lint.lint passed (0 warning(s), 31 rule(s) evaluated)
        diagnostics:
        - '[edit_pulse.new_public_symbol] src/grid_view_spec/backends/django/pdf_response.py:10 — new public callable `export_file_response`'
        - '[edit_pulse.new_public_symbol] src/grid_view_spec/backends/django/views.py:83 — new public callable `anonymous@83:12`'
        - '[edit_pulse.new_public_symbol] src/grid_view_spec/backends/django/views.py:108 — new public callable `anonymous@108:12`'
        - '[edit_pulse.new_file] src/grid_view_spec/hosts/assets.py:1 — new file absent at the baseline'
        - '[edit_pulse.new_public_symbol] src/grid_view_spec/hosts/base.py:25 — new public callable `require_sync_result`'
        - '[edit_pulse.new_file] src/grid_view_spec/hosts/export.py:1 — new file absent at the baseline'
        - '[xray.cochange] untouched sibling ''src/grid_view_spec/mcp/fixtures.py'' relates to ''tests/test_gridviewspec_export.py'' (13 shared commits/callees)'
        - '[xray.cochange] untouched sibling ''src/grid_view_spec/wire_decode.py'' relates to ''tests/test_gridviewspec_export.py'' (13 shared commits/callees)'
        - '[xray.cochange] untouched sibling ''tests/test_gridviewspec_render_html.py'' relates to ''tests/test_gridviewspec_export.py'' (12 shared commits/callees)'
        execution_digest_salt: index_generation=7f1734681e4b298b2d05470ffa2c0540135756b7ea771fa2345830ac6df167a0;live_files_digest=4c44008b06e3d62c5e7d37f256f82b6af55bdacc86dbf168d1ac2b2ba9c491bc
      - domain: lint
        check: lint
        passed: true
        summary: lint.lint passed (1 warning(s), 31 rule(s) evaluated)
        diagnostics:
        - '[edit_pulse.new_public_symbol] src/grid_view_spec/backends/django/pdf_response.py:10 — new public callable `export_file_response`'
        - '[edit_pulse.new_public_symbol] src/grid_view_spec/backends/django/views.py:83 — new public callable `anonymous@83:12`'
        - '[edit_pulse.new_public_symbol] src/grid_view_spec/backends/django/views.py:108 — new public callable `anonymous@108:12`'
        - '[edit_pulse.new_file] src/grid_view_spec/hosts/assets.py:1 — new file absent at the baseline'
        - '[edit_pulse.new_public_symbol] src/grid_view_spec/hosts/base.py:25 — new public callable `require_sync_result`'
        - '[edit_pulse.new_file] src/grid_view_spec/hosts/export.py:1 — new file absent at the baseline'
        - '[xray.cochange] untouched sibling ''src/grid_view_spec/mcp/fixtures.py'' relates to ''tests/test_gridviewspec_export.py'' (13 shared commits/callees)'
        - '[xray.cochange] untouched sibling ''src/grid_view_spec/wire_decode.py'' relates to ''tests/test_gridviewspec_export.py'' (13 shared commits/callees)'
        - '[xray.cochange] untouched sibling ''tests/test_gridviewspec_render_html.py'' relates to ''tests/test_gridviewspec_export.py'' (12 shared commits/callees)'
        execution_digest_salt: index_generation=7f1734681e4b298b2d05470ffa2c0540135756b7ea771fa2345830ac6df167a0;live_files_digest=4c44008b06e3d62c5e7d37f256f82b6af55bdacc86dbf168d1ac2b2ba9c491bc
  rollup:
    verified_invariants:
      applicable: []
      verified: []
    review_summary: Shared host services owned by hosts/ and search/facet_registry.py; Django delegates
```

### task: asgi-pages-and-assets

Deliver `GridView`, `page`, and the static mount.

Edge cases:

- the app is mounted under a prefix or behind a proxy with `root_path` -> asset and route URLs keep the prefix
- several specs on one page -> each bundle is emitted once
- a spec with charts or an AG Grid table -> the bundles load without extra host code
- `GridView` is called twice for one app -> a clear error at start-up
- the host supplies a translation function -> block and runtime labels use it
- a template block that names a host file -> rendered with the host's Jinja2 templates; without them, or with
  an unknown name, a clear error and never a blank block

```yaml
task_ref: asgi-pages-and-assets
target: |
  Add a GridView entry object for Starlette and FastAPI that serves the bundles, renders a full page or a fragment for the current request, and registers Jinja2 functions for host templates. Keep mount_page, page_route, and grid_static_mount working.
scope:
- src/grid_view_spec/backends/starlette/**
- src/grid_view_spec/backends/fastapi/**
- src/grid_view_spec/hosts/**
- tests/test_gridviewspec_asgi.py
extended_scope:
- path: src/grid_view_spec/templates/grid_view/assets/**
  reason: 'Coordinator requirement: inline scripts of the shared asset templates carry the host''s CSP nonce; output without a nonce is unchanged'
depends_on:
- shared-host-services
tags:
- default
contract_revision: 1
status: completed
receipt:
  run_id: GV-301-20261225173608-2467985-1
  node_cursor: root:asgi-pages-and-assets.deliver
  gate_id: deliver
  worker_id: gv301-reviewer-pages-3
  claim_revision: 1
  contract_revision: 2
  candidate_tree: 4e597aae976b600fc9fd7ea72850bfa81f7e5481
  committed_oid: 09b27d5296f79817c3c348d8725183cdec64c228
  accepted_at: 2026-12-25T19:30:01.047Z
  need_proofs:
    asgi-pages-and-assets.build:
      check_results:
      - domain: code
        check: seam
        passed: true
        summary: 'code.seam reached src/grid_view_spec/backends/starlette/grid_view.py::src.grid_view_spec.backends.starlette.grid_view.GridView in 1 hop(s): tests/test_gridviewspec_asgi.py::tests.test_gridviewspec_asgi._serve -> src/grid_view_spec/backends/starlette/grid_view.py::src.grid_view_spec.backends.starlette.grid_view.GridView'
        diagnostics: []
        execution_digest_salt: index_generation=f968accbe47e08785fdeed00e84c3c173080cbb56a8acc7c0f2b70ea700003f7;live_files_digest=e386194bb3d7fbad43a7a400c43469848ed6a08e64e04aa8e1ca220d8516ef53
      - domain: lint
        check: lint
        passed: true
        summary: lint.lint passed (12 warning(s), 31 rule(s) evaluated)
        diagnostics:
        - '[edit_pulse.new_file] src/grid_view_spec/backends/starlette/__init__.py:1 — new file absent at the baseline'
        - '[edit_pulse.new_file] src/grid_view_spec/backends/starlette/grid_view.py:1 — new file absent at the baseline'
        - '[edit_pulse.new_public_symbol] src/grid_view_spec/hosts/assets.py:62 — new public callable `required_bundles`'
        - '[edit_pulse.new_file] src/grid_view_spec/hosts/i18n.py:1 — new file absent at the baseline'
        - '[edit_pulse.new_public_symbol] src/grid_view_spec/hosts/i18n.py:19 — new public callable `shipped_text`'
        - '[xray.cochange] untouched sibling ''tests/test_gridviewspec_render_html.py'' relates to ''tests/test_gridviewspec_asgi.py'' (10 shared commits/callees)'
        - '[xray.cochange] untouched sibling ''src/grid_view_spec/mcp/fixtures.py'' relates to ''tests/test_gridviewspec_asgi.py'' (9 shared commits/callees)'
        - '[xray.cochange] untouched sibling ''src/grid_view_spec/wire_decode.py'' relates to ''tests/test_gridviewspec_asgi.py'' (9 shared commits/callees)'
        - '[xray.reuse_hint] src/grid_view_spec/backends/starlette/grid_view.py:124: reuse_hint (51% similar): ''_text_result'' resembles ''spec_to_wire'' at src/grid_view_spec/validate/wire.py:143 (31 inbound callers) — `def spec_to_wire(spec: GridViewSpec) -> WireObject:`'
        execution_digest_salt: index_generation=f968accbe47e08785fdeed00e84c3c173080cbb56a8acc7c0f2b70ea700003f7;live_files_digest=d065c5db9102ae40c8af4a7019227443457b2066cca83a71a1d99eb17b675cf1
      - domain: lint
        check: lint
        passed: true
        summary: lint.lint passed (0 warning(s), 31 rule(s) evaluated)
        diagnostics:
        - '[edit_pulse.new_file] src/grid_view_spec/backends/starlette/__init__.py:1 — new file absent at the baseline'
        - '[edit_pulse.new_file] src/grid_view_spec/backends/starlette/grid_view.py:1 — new file absent at the baseline'
        - '[edit_pulse.new_public_symbol] src/grid_view_spec/hosts/assets.py:62 — new public callable `required_bundles`'
        - '[edit_pulse.new_file] src/grid_view_spec/hosts/i18n.py:1 — new file absent at the baseline'
        - '[edit_pulse.new_public_symbol] src/grid_view_spec/hosts/i18n.py:19 — new public callable `shipped_text`'
        - '[xray.cochange] untouched sibling ''tests/test_gridviewspec_render_html.py'' relates to ''tests/test_gridviewspec_asgi.py'' (10 shared commits/callees)'
        - '[xray.cochange] untouched sibling ''src/grid_view_spec/mcp/fixtures.py'' relates to ''tests/test_gridviewspec_asgi.py'' (9 shared commits/callees)'
        - '[xray.cochange] untouched sibling ''src/grid_view_spec/wire_decode.py'' relates to ''tests/test_gridviewspec_asgi.py'' (9 shared commits/callees)'
        - '[xray.reuse_hint] src/grid_view_spec/backends/starlette/grid_view.py:124: reuse_hint (51% similar): ''_text_result'' resembles ''spec_to_wire'' at src/grid_view_spec/validate/wire.py:143 (31 inbound callers) — `def spec_to_wire(spec: GridViewSpec) -> WireObject:`'
        execution_digest_salt: index_generation=f968accbe47e08785fdeed00e84c3c173080cbb56a8acc7c0f2b70ea700003f7;live_files_digest=d065c5db9102ae40c8af4a7019227443457b2066cca83a71a1d99eb17b675cf1
      - domain: lint
        check: lint
        passed: true
        summary: lint.lint passed (0 warning(s), 31 rule(s) evaluated)
        diagnostics:
        - '[edit_pulse.new_file] src/grid_view_spec/backends/starlette/__init__.py:1 — new file absent at the baseline'
        - '[edit_pulse.new_file] src/grid_view_spec/backends/starlette/grid_view.py:1 — new file absent at the baseline'
        - '[edit_pulse.new_public_symbol] src/grid_view_spec/hosts/assets.py:62 — new public callable `required_bundles`'
        - '[edit_pulse.new_file] src/grid_view_spec/hosts/i18n.py:1 — new file absent at the baseline'
        - '[edit_pulse.new_public_symbol] src/grid_view_spec/hosts/i18n.py:19 — new public callable `shipped_text`'
        - '[xray.cochange] untouched sibling ''tests/test_gridviewspec_render_html.py'' relates to ''tests/test_gridviewspec_asgi.py'' (10 shared commits/callees)'
        - '[xray.cochange] untouched sibling ''src/grid_view_spec/mcp/fixtures.py'' relates to ''tests/test_gridviewspec_asgi.py'' (9 shared commits/callees)'
        - '[xray.cochange] untouched sibling ''src/grid_view_spec/wire_decode.py'' relates to ''tests/test_gridviewspec_asgi.py'' (9 shared commits/callees)'
        - '[xray.reuse_hint] src/grid_view_spec/backends/starlette/grid_view.py:124: reuse_hint (51% similar): ''_text_result'' resembles ''spec_to_wire'' at src/grid_view_spec/validate/wire.py:143 (31 inbound callers) — `def spec_to_wire(spec: GridViewSpec) -> WireObject:`'
        execution_digest_salt: index_generation=f968accbe47e08785fdeed00e84c3c173080cbb56a8acc7c0f2b70ea700003f7;live_files_digest=d065c5db9102ae40c8af4a7019227443457b2066cca83a71a1d99eb17b675cf1
  rollup:
    verified_invariants:
      applicable: []
      verified: []
```

### task: asgi-service-routes

Edge cases:

- PDF or XLSX extra is not installed -> the answer names the missing extra, and other routes keep working
- an async export builder or page loader -> awaited; a sync one -> run off the event loop
- repeated query parameters, such as `status=new&status=paid` -> both values reach the builder
- an anonymous preference save -> `local_only`, no store call
- the guard returns false, returns an unexpected value, or raises -> the request is refused
- no guard -> 403 for data routes, and a log message that says how to open them; preferences keep working
- a synchronous or asynchronous preference store -> loaded before rendering, so that no render thread waits
- a page with several specs -> the preferences of all of them are loaded
- a lazy loader raises `ValueError` -> 400, as in Django
- the host names the user through its own function, sync or async -> that user's preferences are read and saved
- no function and no authentication middleware -> anonymous, not an error
- a file name with non-ASCII characters -> a valid `Content-Disposition` header
- a stored preference of the current user -> `grid.page`, `grid.fragment`, and the template functions render with
  it, saved searches included

```yaml
task_ref: asgi-service-routes
target: |
  Serve export, lazy-block, filter-dictionary, and preference routes from GridView through the shared host services, with a host-supplied preference store and one optional guard for all routes. Run one table of host scenarios against Django, Starlette, and FastAPI.
scope:
- src/grid_view_spec/backends/starlette/**
- src/grid_view_spec/backends/fastapi/**
- src/grid_view_spec/hosts/lazy.py
- src/grid_view_spec/hosts/export.py
- src/grid_view_spec/mcp/catalog.py
- src/grid_view_spec/export/registry.py
- src/grid_view_spec/export/pipeline.py
- docs/llm/grid-view-spec-llm-context.md
- tests/test_gridviewspec_asgi.py
- tests/test_gridviewspec_host_parity.py
- tests/test_gridviewspec_mcp.py
- docs/integration/host-contract.md
- docs/concepts/backends.md
- docs/reference/python-types.md
- .agents/skills/grid-view-spec-mcp/SKILL.md
- README.md
- demo/demo/templates/demo/**
- demo/locale/**
- docs/guides/i18n.md
- docs/reference/javascript.md
- docs/reference/template-tags.md
- frontend/src/column-settings/**
- frontend/src/globals.d.ts
- src/grid_view_spec/render/block_registry.py
- src/grid_view_spec/render/spec_renderer.py
- src/grid_view_spec/types/host.py
extended_scope:
- path: docs/integration/django.md
  reason: Coordinator-approved removal of duplicate ASGI API and SortableJS
- path: docs/integration/htmx-assets.md
  reason: Coordinator-approved removal of duplicate ASGI API and SortableJS
- path: docs/integration/theming.md
  reason: Coordinator-approved removal of duplicate ASGI API and SortableJS
- path: docs/maintainers/gridviewspec-architecture.md
  reason: Coordinator-approved removal of duplicate ASGI API and SortableJS
- path: src/grid_view_spec/backends/django/conf.py
  reason: Coordinator-approved removal of duplicate ASGI API and SortableJS
- path: src/grid_view_spec/backends/django/templatetags.py
  reason: Coordinator-approved removal of duplicate ASGI API and SortableJS
- path: src/grid_view_spec/backends/fastapi/__init__.py
  reason: Coordinator-approved removal of duplicate ASGI API and SortableJS
- path: src/grid_view_spec/backends/fastapi/router.py
  reason: Coordinator-approved removal of duplicate ASGI API and SortableJS
- path: src/grid_view_spec/backends/starlette/__init__.py
  reason: Coordinator-approved removal of duplicate ASGI API and SortableJS
- path: src/grid_view_spec/backends/starlette/grid_view.py
  reason: Coordinator-approved removal of duplicate ASGI API and SortableJS
- path: src/grid_view_spec/backends/starlette/host.py
  reason: Coordinator-approved removal of duplicate ASGI API and SortableJS
- path: src/grid_view_spec/backends/starlette/routes.py
  reason: Coordinator-approved removal of duplicate ASGI API and SortableJS
- path: src/grid_view_spec/backends/starlette/static.py
  reason: Coordinator-approved removal of duplicate ASGI API and SortableJS
- path: src/grid_view_spec/hosts/assets.py
  reason: Coordinator-approved removal of duplicate ASGI API and SortableJS
- path: src/grid_view_spec/hosts/preferences.py
  reason: Coordinator-approved removal of duplicate ASGI API and SortableJS
- path: src/grid_view_spec/templates/grid_view/assets/ag_grid_js.html
  reason: Coordinator-approved removal of duplicate ASGI API and SortableJS
- path: src/grid_view_spec/templates/grid_view/assets/js.html
  reason: Coordinator-approved removal of duplicate ASGI API and SortableJS
- path: tests/test_conf.py
  reason: Coordinator-approved removal of duplicate ASGI API and SortableJS
- path: tests/test_grid_view_spec_tag_library.py
  reason: Coordinator-approved removal of duplicate ASGI API and SortableJS
- path: tests/test_gridviewspec_hosts_memory.py
  reason: Coordinator-approved removal of duplicate ASGI API and SortableJS
- path: src/grid_view_spec/backends/starlette/services.py
  reason: Coordinator-approved removal of duplicate ASGI API and SortableJS
depends_on:
- asgi-pages-and-assets
tags:
- default
contract_revision: 1
status: completed
receipt:
  run_id: GV-301-20261225173608-2467985-1
  node_cursor: root:asgi-service-routes.deliver
  gate_id: deliver
  worker_id: gv301-reviewer-routes
  claim_revision: 1
  contract_revision: 35
  candidate_tree: bb3a08f2087b7e12240770a131f3d54ad1266e92
  committed_oid: c32480231ca406a8a524c9cc5b60e4d93db2efc4
  accepted_at: 2026-12-25T20:39:53.644Z
  need_proofs:
    asgi-service-routes.build:
      check_results:
      - domain: code
        check: seam
        passed: true
        summary: 'code.seam reached src/grid_view_spec/backends/django/conf.py::src.grid_view_spec.backends.django.conf.ag_grid_version in 1 hop(s): tests/test_conf.py::tests.test_conf.test_ag_grid_cdn_url_default -> src/grid_view_spec/backends/django/conf.py::src.grid_view_spec.backends.django.conf.ag_grid_version'
        diagnostics: []
        execution_digest_salt: index_generation=c7aa65ab3408c93b47f0d29d957ad84f8ba276f30f1201e42c39cef2c1bd4ee9;live_files_digest=31c8b9b2c1a442a362ad7c0298f12c4d3c9c718f60f6205ab74bd287ee63b4c6
      - domain: lint
        check: lint
        passed: true
        summary: lint.lint passed (16 warning(s), 31 rule(s) evaluated)
        diagnostics:
        - '[edit_pulse.complexity_regression] demo/demo/templates/demo/base.html:176 — `anonymous@176:9` cognitive complexity 21 (limit 20, new)'
        - '[edit_pulse.new_public_symbol] src/grid_view_spec/backends/starlette/host.py:70 — new public callable `call_host`'
        - '[edit_pulse.new_file] src/grid_view_spec/backends/starlette/services.py:1 — new file absent at the baseline'
        - '[edit_pulse.new_public_symbol] src/grid_view_spec/backends/starlette/services.py:68 — new public callable `allow_all`'
        - '[edit_pulse.new_public_symbol] src/grid_view_spec/backends/starlette/services.py:109 — new public callable `service_routes`'
        - '[edit_pulse.new_public_symbol] src/grid_view_spec/hosts/export.py:98 — new public callable `content_disposition`'
        - '[xray.cochange] untouched sibling ''tests/test_gridviewspec_export.py'' relates to ''tests/test_gridviewspec_asgi.py'' (14 shared commits/callees)'
        - '[xray.cochange] untouched sibling ''src/grid_view_spec/wire_decode.py'' relates to ''tests/test_gridviewspec_asgi.py'' (13 shared commits/callees)'
        - '[xray.cochange] untouched sibling ''tests/test_gridviewspec_django_views.py'' relates to ''tests/test_gridviewspec_asgi.py'' (13 shared commits/callees)'
        - '[xray.reuse_hint] src/grid_view_spec/backends/starlette/host.py:95: reuse_hint (51% similar): ''_text_result'' resembles ''spec_to_wire'' at src/grid_view_spec/validate/wire.py:143 (31 inbound callers) — `def spec_to_wire(spec: GridViewSpec) -> WireObject:`'
        - '[xray.reuse_hint] frontend/src/column-settings/host.ts:383: reuse_hint (60% similar): ''anonymous@383:46'' resembles ''anonymous@61:40'' at frontend/src/column-settings/drawer-settings.ts:61 (0 inbound callers) — `(direction) =>`'
        - '[xray.reuse_hint] frontend/src/column-settings/host.ts:418: reuse_hint (51% similar): ''anonymous@418:54'' resembles ''anonymous@61:40'' at frontend/src/column-settings/drawer-settings.ts:61 (0 inbound callers) — `(direction) =>`'
        execution_digest_salt: index_generation=c7aa65ab3408c93b47f0d29d957ad84f8ba276f30f1201e42c39cef2c1bd4ee9;live_files_digest=ea84d446f95692e894aff3d0c59ebc0f398b31ae747c34b8a2f3e3f3477edf75
      - domain: lint
        check: lint
        passed: true
        summary: lint.lint passed (7 warning(s), 31 rule(s) evaluated)
        diagnostics:
        - '[edit_pulse.complexity_regression] demo/demo/templates/demo/base.html:176 — `anonymous@176:9` cognitive complexity 21 (limit 20, new)'
        - '[edit_pulse.new_public_symbol] src/grid_view_spec/backends/starlette/host.py:70 — new public callable `call_host`'
        - '[edit_pulse.new_file] src/grid_view_spec/backends/starlette/services.py:1 — new file absent at the baseline'
        - '[edit_pulse.new_public_symbol] src/grid_view_spec/backends/starlette/services.py:68 — new public callable `allow_all`'
        - '[edit_pulse.new_public_symbol] src/grid_view_spec/backends/starlette/services.py:109 — new public callable `service_routes`'
        - '[edit_pulse.new_public_symbol] src/grid_view_spec/hosts/export.py:98 — new public callable `content_disposition`'
        - '[xray.cochange] untouched sibling ''tests/test_gridviewspec_export.py'' relates to ''tests/test_gridviewspec_asgi.py'' (14 shared commits/callees)'
        - '[xray.cochange] untouched sibling ''src/grid_view_spec/wire_decode.py'' relates to ''tests/test_gridviewspec_asgi.py'' (13 shared commits/callees)'
        - '[xray.cochange] untouched sibling ''tests/test_gridviewspec_django_views.py'' relates to ''tests/test_gridviewspec_asgi.py'' (13 shared commits/callees)'
        - '[xray.reuse_hint] src/grid_view_spec/backends/starlette/host.py:95: reuse_hint (51% similar): ''_text_result'' resembles ''spec_to_wire'' at src/grid_view_spec/validate/wire.py:143 (31 inbound callers) — `def spec_to_wire(spec: GridViewSpec) -> WireObject:`'
        - '[xray.reuse_hint] frontend/src/column-settings/host.ts:383: reuse_hint (60% similar): ''anonymous@383:46'' resembles ''anonymous@61:40'' at frontend/src/column-settings/drawer-settings.ts:61 (0 inbound callers) — `(direction) =>`'
        - '[xray.reuse_hint] frontend/src/column-settings/host.ts:418: reuse_hint (51% similar): ''anonymous@418:54'' resembles ''anonymous@61:40'' at frontend/src/column-settings/drawer-settings.ts:61 (0 inbound callers) — `(direction) =>`'
        execution_digest_salt: index_generation=c7aa65ab3408c93b47f0d29d957ad84f8ba276f30f1201e42c39cef2c1bd4ee9;live_files_digest=ea84d446f95692e894aff3d0c59ebc0f398b31ae747c34b8a2f3e3f3477edf75
      - domain: lint
        check: lint
        passed: true
        summary: lint.lint passed (10 warning(s), 31 rule(s) evaluated)
        diagnostics:
        - '[edit_pulse.complexity_regression] demo/demo/templates/demo/base.html:176 — `anonymous@176:9` cognitive complexity 21 (limit 20, new)'
        - '[edit_pulse.new_public_symbol] src/grid_view_spec/backends/starlette/host.py:70 — new public callable `call_host`'
        - '[edit_pulse.new_file] src/grid_view_spec/backends/starlette/services.py:1 — new file absent at the baseline'
        - '[edit_pulse.new_public_symbol] src/grid_view_spec/backends/starlette/services.py:68 — new public callable `allow_all`'
        - '[edit_pulse.new_public_symbol] src/grid_view_spec/backends/starlette/services.py:109 — new public callable `service_routes`'
        - '[edit_pulse.new_public_symbol] src/grid_view_spec/hosts/export.py:98 — new public callable `content_disposition`'
        - '[xray.cochange] untouched sibling ''tests/test_gridviewspec_export.py'' relates to ''tests/test_gridviewspec_asgi.py'' (14 shared commits/callees)'
        - '[xray.cochange] untouched sibling ''src/grid_view_spec/wire_decode.py'' relates to ''tests/test_gridviewspec_asgi.py'' (13 shared commits/callees)'
        - '[xray.cochange] untouched sibling ''tests/test_gridviewspec_django_views.py'' relates to ''tests/test_gridviewspec_asgi.py'' (13 shared commits/callees)'
        - '[xray.reuse_hint] src/grid_view_spec/backends/starlette/host.py:95: reuse_hint (51% similar): ''_text_result'' resembles ''spec_to_wire'' at src/grid_view_spec/validate/wire.py:143 (31 inbound callers) — `def spec_to_wire(spec: GridViewSpec) -> WireObject:`'
        - '[xray.reuse_hint] frontend/src/column-settings/host.ts:383: reuse_hint (60% similar): ''anonymous@383:46'' resembles ''anonymous@61:40'' at frontend/src/column-settings/drawer-settings.ts:61 (0 inbound callers) — `(direction) =>`'
        - '[xray.reuse_hint] frontend/src/column-settings/host.ts:418: reuse_hint (51% similar): ''anonymous@418:54'' resembles ''anonymous@61:40'' at frontend/src/column-settings/drawer-settings.ts:61 (0 inbound callers) — `(direction) =>`'
        execution_digest_salt: index_generation=c7aa65ab3408c93b47f0d29d957ad84f8ba276f30f1201e42c39cef2c1bd4ee9;live_files_digest=ea84d446f95692e894aff3d0c59ebc0f398b31ae747c34b8a2f3e3f3477edf75
  rollup:
    verified_invariants:
      applicable: []
      verified: []
```
