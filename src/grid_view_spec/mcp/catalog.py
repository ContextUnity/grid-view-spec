"""Static GridViewSpec capability catalog (no I/O)."""

from __future__ import annotations

from typing import get_args

from grid_view_spec.mcp.contracts import (
    CONTRACT_RULES,
    diagnostic_codes,
    enums,
)
from grid_view_spec.mcp.envelope import McpEnvelope, envelope
from grid_view_spec.mcp.examples import FIXTURE_CASE_IDS
from grid_view_spec.mcp.schema import SCHEMA_TARGETS, available_targets
from grid_view_spec.types.blocks import BLOCK_NAMES
from grid_view_spec.types.form import GRIDVIEW_FIELD_TYPES, GRIDVIEW_VALIDATOR_KINDS
from grid_view_spec.types.layout import GridViewAreaType
from grid_view_spec.types.table_v2 import GRIDVIEW_EDITOR_TYPES
from grid_view_spec.validate.validate import AG_GRID_RENDERERS, BUILTIN_RENDERERS

TOOL_NAME = "gridview_catalog"

HOST_BACKENDS: tuple[dict[str, str], ...] = (
    {
        "id": "django",
        "render_entry": (
            "grid_view_spec.backends.django — DjangoGridViewHost, {% render_grid_view_spec %}"
        ),
        "install": (
            "pip install grid-view-spec[django]; "
            "INSTALLED_APPS += grid_view_spec.backends.django; migrate"
        ),
        "prefs": (
            "DjangoOrmPrefs → GridPreference ORM for authenticated subjects; "
            "default POST /grid/preferences/ is local_only for anonymous requests"
        ),
        "export_http": (
            "include grid_view_spec.backends.django.urls; "
            "register_pdf_export / register_xlsx_export in AppConfig.ready()"
        ),
        "docs": "docs/integration/django.md, docs/integration/django-host-extensions.md",
    },
    {
        "id": "jinja2",
        "render_entry": "grid_view_spec.backends.jinja2.renderer.render_html(spec, rows, host=…)",
        "install": "grid-view-spec core (no Django)",
        "prefs": "Any GridViewHost implementation; no bundled HTTP",
        "export_http": "Host responsibility",
        "docs": "docs/integration/host-contract.md",
    },
    {
        "id": "starlette",
        "render_entry": (
            "grid_view_spec.backends.starlette.GridView(app) — page(), also with the host's own "
            "Jinja2 template, fragment(), url_for(); serves its own static files"
        ),
        "install": 'pip install "grid-view-spec[starlette]"',
        "prefs": (
            "GridView(app, preferences=store, current_user=fn): host store with sync or async "
            "get and save; without a store or a user, POST <prefix>/preferences/ answers local_only"
        ),
        "export_http": (
            "GridView serves both export routes; register_pdf_export / register_xlsx_export "
            "before the first request; builders may be async"
        ),
        "docs": "docs/integration/host-contract.md",
    },
    {
        "id": "fastapi",
        "render_entry": (
            "grid_view_spec.backends.fastapi.GridView(app) — the same class as for Starlette"
        ),
        "install": 'pip install "grid-view-spec[fastapi]"',
        "prefs": "Same as starlette",
        "export_http": "Same as starlette",
        "docs": "docs/integration/host-contract.md",
    },
    {
        "id": "fragment",
        "render_entry": (
            "grid_view_spec.backends.fragment.html — render_block_fragment (one block for "
            "lazy/HTMX swaps), render_filter_bar_oob"
        ),
        "install": "grid-view-spec core (no Django)",
        "prefs": "Uses the GridViewHost passed by the caller",
        "export_http": "N/A",
        "docs": "docs/integration/host-contract.md",
    },
    {
        "id": "wire",
        "render_entry": (
            "grid_view_spec.validate.spec_to_wire / validate_spec, "
            "grid_view_spec.wire_decode.decode_spec, MCP tools"
        ),
        "install": "pip install grid-view-spec; the gridviewspec-mcp command is included",
        "prefs": "N/A at wire layer",
        "export_http": "N/A",
        "docs": "docs/tools/mcp-server.md",
    },
)

HOST_PROTOCOL: dict[str, object] = {
    "type": "GridViewHost",
    "module": "grid_view_spec.types.host",
    "not_in_spec": "Callables and request/ORM never appear in wire JSON",
    "methods": [
        {
            "name": "translate",
            "purpose": "i18n msgid → localized string for package templates/JS",
        },
        {
            "name": "url_for",
            "purpose": (
                "Resolve logical routes: grid_prefs, export_pdf, export_xlsx, lazy, "
                "filter_dictionary"
            ),
        },
        {
            "name": "template_exists",
            "purpose": "Check host-owned GridViewTemplate file",
        },
        {
            "name": "render_host_template",
            "purpose": "Render GridViewTemplate block body",
        },
        {
            "name": "get_grid_prefs",
            "purpose": "Load named column presets + saved searches for subject_id + grid_id",
        },
        {
            "name": "save_grid_prefs",
            "purpose": (
                "Persist the given parts (col_presets=, searches=; None keeps the stored value) "
                "for an authenticated subject; optional when host has no storage"
            ),
        },
        {
            "name": "filter_state_from_request",
            "purpose": "Parse filter selection from request without ORM",
        },
        {
            "name": "current_subject_id",
            "purpose": (
                "Opaque authenticated subject (user pk, token subject, …); None for "
                "anonymous requests"
            ),
        },
        {
            "name": "hidden_form_fields",
            "purpose": "Names and values that a POST form on the same site sends, such as CSRF",
        },
    ],
    "config": {
        "type": "GridViewHostConfig",
        "default_locale": "language and number format of the output (Django: the active language)",
        "data_locale": (
            "how a number stored as text is read (default: default_locale; Django: LANGUAGE_CODE)"
        ),
        "max_rows": (
            "most rows that an export reads from a queryset, default 1000000, None for no limit; "
            "above it 400 (Django: GRID_VIEW_SPEC_MAX_ROWS)"
        ),
        "cdn_urls": "ag_grid_cdn_url, echarts_cdn_url, htmx_cdn_url",
    },
    "host_responsibilities": [
        "Rows and KPI/chart values from host page_data only — not from spec layout",
        "Permissions resolved before spec build — package does not call tenant/Brain APIs",
        "Authenticated subject_id must match the authenticated user when saving prefs",
        "GridViewTemplate is trusted host content",
    ],
}

TABLE_BACKENDS: tuple[dict[str, str], ...] = (
    {
        "id": "simple",
        "meaning": "Server-rendered HTML table; client sort/search/filters",
        "row_mutation_api": (
            "removeRows(predicateOrIds) removes .cm-row elements and syncs sections, "
            "empty state (tr[data-cm-table-empty], hidden when no .cm-row exists), counters, "
            "footer, and bound charts; refreshRows() re-syncs those surfaces without reload."
        ),
    },
    {
        "id": "ag_grid",
        "meaning": "AG Grid Community; optional infinite datasource; column_settings + prefs POST",
        "row_mutation_api": (
            "GridView.AgGrid.Host exposes refreshRows(options) "
            "(refreshInfiniteCache/purgeInfiniteCache for infinite model, refreshCells for "
            "client-side) and removeRows(rows) (applyTransaction({ remove }) on client-side, "
            "returns true; infinite cache refresh fallback, returns false)."
        ),
    },
)

TABLE_SETTINGS: dict[str, object] = {
    "surfaces": ["drawer", "modal"],
    "meaning": (
        "Optional column-settings surfaces; membership controls the rendered preference "
        "entry points, and order has no semantic effect."
    ),
    "wire": "GridViewTable.settings is null or a non-empty unique array of surfaces.",
}

HTTP_ROUTES: dict[str, object] = {
    "logical_routes": {
        "grid_prefs": "POST save named presets and searches",
        "export_pdf": "GET PDF via ?builder=<registry_key>",
        "export_xlsx": "GET XLSX via ?builder=<registry_key>",
        "lazy": "GET HTMX lazy block fragment",
        "filter_dictionary": "GET distinct values + counts of one column",
    },
    "django_defaults": {
        "module": "grid_view_spec.backends.django.urls",
        "included_routes": [
            {
                "path": "grid/preferences/",
                "name": "grid_view_spec:grid_prefs",
                "view": "save_grid_prefs",
                "auth": (
                    "guard if set; authenticated subjects persist server-side, "
                    "anonymous requests return local_only"
                ),
            },
            {
                "path": "grid/export/pdf/",
                "name": "grid_view_spec:export_pdf",
                "view": "export_pdf",
                "auth": "guard; 5 exports in 60 s for each visitor, then 429",
            },
            {
                "path": "grid/export/xlsx/",
                "name": "grid_view_spec:export_xlsx",
                "view": "export_xlsx",
                "auth": "guard; 5 exports in 60 s for each visitor, then 429",
            },
            {
                "path": "grid/lazy/",
                "name": "grid_view_spec:lazy",
                "view": "load_lazy_block",
                "auth": "guard",
            },
            {
                "path": "grid/filter-dictionary/",
                "name": "grid_view_spec:filter_dictionary",
                "view": "column_filter_dictionary",
                "auth": "guard",
                "purpose": (
                    "faceted distinct values + counts for one column/facet "
                    "(AG-Grid set filter); exclude-own semantics"
                ),
            },
        ],
        "guard": (
            "setting GRID_VIEW_SPEC_GUARD, also for views in your own URL list: only the result "
            "True lets a request through; without it only the preference route is open"
        ),
        "not_included_by_default": [],
        "mount_patterns": [
            'path("", include("grid_view_spec.backends.django.urls"))',
            "Own paths: include((patterns, 'grid_view_spec')) with the route ids as names",
        ],
    },
    "starlette_fastapi": {
        "entry": "GridView(app, prefix='/grid')",
        "included_routes": [
            {"path": "<prefix>/static/", "auth": "public; the guard does not apply"},
            {"path": "<prefix>/export/pdf/", "auth": "guard"},
            {"path": "<prefix>/export/xlsx/", "auth": "guard"},
            {"path": "<prefix>/lazy/", "auth": "guard"},
            {"path": "<prefix>/filter-dictionary/", "auth": "guard"},
            {"path": "<prefix>/preferences/", "auth": "guard if set; same-origin only"},
        ],
        "guard": (
            "GridView(app, guard=fn): only the result True lets a request through; without a "
            "guard only the preference route is open; grid_view_spec.hosts.guard.allow_all opens "
            "all of them"
        ),
        "not_bundled": "Export throttling, database search, preference tables",
    },
    "export_registry": {
        "register": "register_pdf_export(key, fn), register_xlsx_export(key, fn) at startup",
        "action_wire": "GridViewExportAction uses params.builder or spec.id — not action.target",
        "why_not_default_url": (
            "Builders run host queries (data dump); empty registry → 404; "
            "optional weasyprint/xlsxwriter deps"
        ),
    },
    "browser_session": {
        "localStorage": "Column layout, filters, quick search — all backends",
        "preferencesUrl": (
            "Key of the JSON element grid-view-config, which the asset tags of the host write; "
            "empty disables POST, localStorage still works"
        ),
    },
    "settings": {
        "GRID_VIEW_SPEC_GUARD": "import path of the guard function (default: none)",
        "GRID_VIEW_SPEC_EXPORT_LIMIT_KEY": (
            "import path of a function from the request to the text that names a visitor for the "
            "export limit (default: user, session, or client address)"
        ),
        "GRID_VIEW_SPEC_URL_NAMESPACE": "URL namespace of the routes (default grid_view_spec)",
        "GRID_VIEW_SPEC_MAX_ROWS": (
            "most rows that an export reads from a queryset (default 1000000; None: no limit)"
        ),
        "GRID_VIEW_SPEC_PDF_ENGINE": "weasyprint (default and only engine)",
        "GRID_VIEW_SPEC_XLSX_ENGINE": "xlsxwriter (default) or openpyxl",
    },
    "facets": {
        "enable": (
            "GridViewFilters(facets=True) — host recomputes each filter's options + "
            "counts against the currently filtered table"
        ),
        "exclude_own": (
            "a facet's options/counts reflect rows left after all OTHER active filters + "
            "search (you can still broaden a multiselect facet)"
        ),
        "row_core": (
            "grid_view_spec.search.facets.compute_row_facets (in-memory rows; Starlette/Forge)"
        ),
        "orm_adapter": (
            "grid_view_spec.backends.django.facets.compute_queryset_facets (Django ORM)"
        ),
        "registry": (
            "register_facet_source(grid_id, FacetSource(schema, apply_filters, "
            "column_field)) resolves a grid's faceting inputs at request time. The dictionary "
            "route accepts only the keys of the column_field mapping (column id to value path) "
            "and the fields of the schema filters"
        ),
        "option_fields": (
            "GridViewFilterOption.count (int|null) + .disabled (bool) carry facet counts; "
            "wire-decoded round-trip"
        ),
        "docs": "docs/filtering/facets.md",
    },
}

RULES: tuple[str, ...] = (
    "blocks are defined in spec.blocks",
    "layout references block ids",
    (
        "block ids are globally unique across the whole spec tree, "
        "including nested overlay/lazy specs"
    ),
    "use type as discriminator; visual variants use presentation; no kind/variant/*_type",
    "GridViewToolbar is always a layout block; no page/embedded modes; bind via target",
    "in-card chrome = a table-card area holding [toolbar(target=table_id), table]",
    "at most one toolbar search per table (XOR)",
    "GridViewFilters.target is explicit (null = page-wide; block id = scoped)",
    (
        "faceting: GridViewFilters.facets=True makes the host recompute each filter's "
        "options + counts on the currently filtered table (exclude-own); register a "
        "FacetSource per grid for the filter_dictionary route — "
        "see docs/filtering/facets.md"
    ),
    "custom cells use GridViewColumn.renderer (registry id), never inline JS",
    (
        "images use GridViewGallery / GridViewImage / renderer=image; "
        "spec carries resolved URLs only — image backend is a host builder, never in the spec"
    ),
    (
        "GridViewGallery.lightbox is package runtime in gridviewspec.min.js; "
        "no extra pip/npm dependency; host may listen to gridview:gallery-open / "
        "gridview:gallery-close"
    ),
    "GridViewForm is the declarative form; GridViewTemplate is bespoke host content only",
    "spec values must be JSON-serializable (JsonValue); no callables, ORM, or request",
    "GridViewTemplate is trusted file/raw template content",
    (
        "semantic UI: GridViewSemanticTone (default|info|success|warning|danger) on "
        "GridViewContent.tone, GridViewTab.badge_tone, GridViewActionBase.tone; "
        "roles callout|banner on GridViewContent; variant on actions (segment for pill tabs)"
    ),
    (
        "pseudo-toast (variant A): GridViewContent.extra.initial_hidden + "
        "GridViewButtonAction(action=show_content, target=block_id); no toast stack"
    ),
    (
        "semantic extras: extra.nav_class, extra.badge_tones, "
        "column.extra.pill_class map to GridViewSemanticTone tokens"
    ),
    "GridViewHost is runtime-only — never serialize host methods into spec JSON",
    (
        "Django prefs: migrate grid_view_spec.backends.django; include "
        "grid_view_spec.backends.django.urls"
    ),
    ("Export: include grid_view_spec.backends.django.urls; register builders in AppConfig.ready()"),
    (
        "Starlette/FastAPI: GridView(app) serves pages, export, lazy blocks, the filter "
        "dictionary, and preferences; pass guard=, preferences=, and current_user="
    ),
    (
        "AG Grid column.renderer uses the package builtins listed in "
        "enums['GridViewColumn.renderer (ag_grid)']; "
        "pass renderer params via column.extra → cellRendererParams"
    ),
    (
        "Simple table renderers: server-side Jinja in table.html; "
        "AG Grid: client getRegisteredRenderer()"
    ),
)


def run_catalog() -> McpEnvelope:
    return envelope(
        TOOL_NAME,
        {
            "root": "GridViewSpec",
            "blocks": list(BLOCK_NAMES.values()),
            "area_types": list(get_args(GridViewAreaType)),
            "registries": {
                "renderers": sorted(BUILTIN_RENDERERS),
                "ag_grid_renderers": sorted(AG_GRID_RENDERERS),
                "validators": sorted(GRIDVIEW_VALIDATOR_KINDS),
                "editor_types": sorted(GRIDVIEW_EDITOR_TYPES),
                "field_types": sorted(GRIDVIEW_FIELD_TYPES),
            },
            "rules": [*RULES, *CONTRACT_RULES],
            "enums": enums(),
            "diagnostic_codes": diagnostic_codes(),
            "host_backends": list(HOST_BACKENDS),
            "host_protocol": HOST_PROTOCOL,
            "table_backends": list(TABLE_BACKENDS),
            "table_settings": TABLE_SETTINGS,
            "http_routes": HTTP_ROUTES,
            # Discovery pointers for the other tools, so an agent needs one call.
            "schema_targets": list(available_targets()),
            "featured_schema_targets": sorted(SCHEMA_TARGETS),
            "example_cases": list(FIXTURE_CASE_IDS),
            "integration_docs": "docs/integration/host-contract.md",
        },
        [],
    )
