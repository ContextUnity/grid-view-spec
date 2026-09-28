"""Rich, distinct specifications for each element in the Elements catalog.

Every element demonstrates a unique domain scenario (SaaS, Cloud Fleet,
Clinical Trials, Logistics, Security Incidents) instead of repeating
the same accessory product catalog everywhere.
"""

from __future__ import annotations

from django.http import HttpRequest
from django.utils.translation import gettext as _
from grid_view_spec import CurrencyFormatter, GridViewSpec, validate_spec
from grid_view_spec.types.actions import (
    GridViewActions,
    GridViewButtonAction,
    GridViewExportAction,
)
from grid_view_spec.types.content import (
    GridViewCard,
    GridViewCards,
    GridViewContent,
    GridViewKpi,
    KpiSpec,
)
from grid_view_spec.types.filters_v2 import (
    GridViewFilter,
    GridViewFilterOption,
    GridViewFilters,
)
from grid_view_spec.types.layout import GridViewArea, GridViewLayout, GridViewStyle
from grid_view_spec.types.media import GridViewGallery, GridViewImageSource
from grid_view_spec.types.table_v2 import (
    GridViewColumn,
    GridViewTable,
    GridViewTablePagination,
)
from grid_view_spec.types.toolbar import GridViewSearch, GridViewToolbar

from demo.data import (
    get_patient_registry,
    get_saas_accounts,
    get_sales,
    get_server_fleet,
)
from demo.showcases.ag_grid import load_ag_grid_page
from demo.showcases.catalog import build_composition_spec
from demo.showcases.dashboard import load_dashboard_page
from demo.showcases.filter_lab import load_filter_lab_page
from demo.showcases.simple_table import load_simple_table_page
from demo.showcases.tree import build_product_tree_nav
from demo.showcases.workflows import load_workflow_page

# ---------------------------------------------------------------------------
# Incident Alerts dataset for Saved Searches
# ---------------------------------------------------------------------------
INCIDENT_ALERTS: tuple[dict, ...] = (
    {"id": "INC-801", "severity": "Critical", "resource": "pg-primary-01.us-east", "message": "High replication lag (>120s)", "status": "active", "created": "2026-08-30 14:12"},
    {"id": "INC-802", "severity": "Critical", "resource": "worker-ml-01.eu", "message": "OOM Killer invoked on process 4120", "status": "investigating", "created": "2026-08-30 15:45"},
    {"id": "INC-803", "severity": "Warning", "resource": "redis-cluster-01.eu", "message": "Memory utilization exceeded 85%", "status": "investigating", "created": "2026-08-30 16:20"},
    {"id": "INC-804", "severity": "Warning", "resource": "edge-gw-02.us-east", "message": "Elevated 5xx rate (3.2%)", "status": "active", "created": "2026-08-30 17:05"},
    {"id": "INC-805", "severity": "Info", "resource": "edge-gw-01.eu-west", "message": "Automated TLS cert renewal succeeded", "status": "resolved", "created": "2026-08-30 18:00"},
)

# ---------------------------------------------------------------------------
# Audit Log dataset for Pagination
# ---------------------------------------------------------------------------
AUDIT_LOGS: tuple[dict, ...] = (
    {"event_id": "EVT-9041", "timestamp": "2026-08-30 18:15:22", "actor": "alex.rivera@corp.io", "action": "user.login", "ip": "192.168.1.42", "status": "success"},
    {"event_id": "EVT-9042", "timestamp": "2026-08-30 18:18:05", "actor": "sarah.chen@corp.io", "action": "invoice.generated", "ip": "10.0.4.19", "status": "success"},
    {"event_id": "EVT-9043", "timestamp": "2026-08-30 18:22:40", "actor": "system.cron", "action": "backup.snapshot", "ip": "127.0.0.1", "status": "success"},
    {"event_id": "EVT-9044", "timestamp": "2026-08-30 18:25:11", "actor": "lucas.meyer@corp.io", "action": "api_key.rotated", "ip": "172.16.8.99", "status": "warning"},
    {"event_id": "EVT-9045", "timestamp": "2026-08-30 18:29:58", "actor": "kenji.sato@corp.io", "action": "role.permissions_updated", "ip": "192.168.2.15", "status": "success"},
)


def get_element_entry(request: HttpRequest, slug: str) -> dict[str, object] | None:
    """Build a distinct, validated spec and domain dataset for each element slug."""
    
    # 1. Simple Tables
    if slug == "tables":
        simple = load_simple_table_page(request)
        return {
            "group": _("Tables"),
            "title": _("Simple table"),
            "description": _("The baseline server-rendered table: typed cells, sorting, renderers, empty state, pagination, and browser-local columns."),
            "how_it_works": _("The host supplies the current page of rows. The runtime adds sort, search, filter, and settings interaction without changing the structural spec."),
            "python_contract": "GridViewTable(id=\"products_table\", backend=\"simple\", columns=(...), pagination=GridViewTablePagination(...))",
            "spec": simple.spec,
            "rows": simple.rows,
        }

    # 2. AG Grid
    if slug == "ag-grid":
        ag_spec, ag_rows = load_ag_grid_page(request)
        return {
            "group": _("Tables"),
            "title": _("AG Grid"),
            "description": _("AG Grid uses a Django JSON datasource with infinite scrolling. Region uses a selectable set filter, not a free-text column search."),
            "how_it_works": _("The host filters, sorts, and pages JSON blocks. The package provides config, assets, browser-local settings, and datasource lifecycle."),
            "python_contract": "GridViewTable(id=\"sales_grid_table\", backend=\"ag_grid\", datasource=GridViewDataSource(endpoint=\"/data-grid/rows/\"))",
            "spec": ag_spec,
            "rows": ag_rows,
        }

    # 3. Columns: SaaS Customer Subscriptions
    if slug == "columns":
        rows = get_saas_accounts()[:6]
        spec = GridViewSpec(
            id="saas_columns_demo",
            blocks=(
                GridViewTable(
                    id="saas_accounts_table",
                    title="SaaS Subscriptions & Formatted Columns",
                    backend="simple",
                    columns=(
                        GridViewColumn(id="company", label="Customer Account", field="company"),
                        GridViewColumn(id="plan", label="Plan Tier", field="plan", renderer="badge"),
                        GridViewColumn(id="mrr", label="MRR", field="mrr", type="currency", align="right"),
                        GridViewColumn(id="arr", label="ARR", field="arr", type="currency", align="right"),
                        GridViewColumn(id="seats", label="Active Seats", field="seats", type="number", align="right"),
                        GridViewColumn(id="health", label="Health Status", field="health", renderer="badge"),
                        GridViewColumn(id="renewal", label="Renewal Date", field="renewal"),
                    ),
                    striped=True,
                ),
            ),
            layout=GridViewLayout(root=GridViewArea(id="root", blocks=("saas_accounts_table",))),
        )
        assert validate_spec(spec).ok
        return {
            "group": _("Tables"),
            "title": _("Columns & Formats"),
            "description": _("A column maps a row field to a heading, formatter, alignment, width, sort behavior, and badge renderer. This showcase presents SaaS financial metrics, currency formatting, seat counts, and status badges."),
            "how_it_works": _("Rows stay host-owned. GridViewColumn declares how the renderer exposes each field (currency, number, date, badge); the host chooses the query and the serialized row shape."),
            "python_contract": "GridViewColumn(id=\"mrr\", label=\"MRR\", field=\"mrr\", type=\"currency\", align=\"right\")\nGridViewColumn(id=\"health\", label=\"Health\", field=\"health\", renderer=\"badge\")",
            "spec": spec,
            "rows": rows,
        }

    # 3a. Currency formatting: explicit locale and input contracts
    if slug == "currency-formatting":
        rows = (
            {
                "id": "fractional",
                "amount": 1234.5,
                "imported_amount": "1 234,50 ₴",
                "strict_text_amount": "1234.50",
                "missing_amount": None,
            },
        )
        spec = GridViewSpec(
            id="currency_formatter_demo",
            blocks=(
                GridViewTable(
                    id="currency_formatter_table",
                    title=_("One amount, explicit display contracts"),
                    backend="simple",
                    striped=True,
                    columns=(
                        GridViewColumn(
                            id="uah",
                            label=_("uk-UA"),
                            field="amount",
                            type="currency",
                            align="right",
                            currency_formatter=CurrencyFormatter(currency="UAH", locale="uk-UA"),
                        ),
                        GridViewColumn(
                            id="usd",
                            label=_("en-US"),
                            field="amount",
                            type="currency",
                            align="right",
                            currency_formatter=CurrencyFormatter(currency="USD", locale="en-US"),
                        ),
                        GridViewColumn(
                            id="eur",
                            label=_("de-DE"),
                            field="amount",
                            type="currency",
                            align="right",
                            currency_formatter=CurrencyFormatter(currency="EUR", locale="de-DE"),
                        ),
                        GridViewColumn(
                            id="jpy",
                            label=_("ja-JP"),
                            field="amount",
                            type="currency",
                            align="right",
                            currency_formatter=CurrencyFormatter(
                                currency="JPY", locale="ja-JP", precision=0
                            ),
                        ),
                        GridViewColumn(
                            id="without_symbol",
                            label=_("No symbol"),
                            field="amount",
                            type="currency",
                            align="right",
                            currency_formatter=CurrencyFormatter(show_symbol=False),
                        ),
                        GridViewColumn(
                            id="imported_amount",
                            label=_("Localized"),
                            field="imported_amount",
                            type="currency",
                            align="right",
                            currency_formatter=CurrencyFormatter(),
                        ),
                        GridViewColumn(
                            id="strict_text_amount",
                            label=_("Strict"),
                            field="strict_text_amount",
                            type="currency",
                            align="right",
                            currency_formatter=CurrencyFormatter(
                                currency="USD",
                                locale="en-US",
                                strict=True,
                                empty_value=_("Rejected text"),
                            ),
                        ),
                        GridViewColumn(
                            id="missing_amount",
                            label=_("Missing"),
                            field="missing_amount",
                            type="currency",
                            align="right",
                            currency_formatter=CurrencyFormatter(empty_value=_("Not supplied")),
                        ),
                    ),
                ),
            ),
            layout=GridViewLayout(
                root=GridViewArea(id="root", blocks=("currency_formatter_table",))
            ),
        )
        assert validate_spec(spec).ok
        return {
            "group": _("Tables"),
            "title": _("Currency formatting"),
            "description": _(
                "The same numeric sample is formatted with explicit currency and locale rules. This is display formatting only; it does not convert exchange rates."
            ),
            "how_it_works": _(
                "CurrencyFormatter defines currency, locale, precision, symbol visibility, empty-value text, and strict input handling for each currency column."
            ),
            "python_contract": (
                "GridViewColumn(\n"
                "    type=\"currency\",\n"
                "    currency_formatter=CurrencyFormatter(\n"
                "        currency=\"USD\", locale=\"en-US\", precision=2\n"
                "    ),\n"
                ")"
            ),
            "spec": spec,
            "rows": rows,
        }

    # 4. Column Filters: Set & Text Filters in AG Grid
    if slug == "column-filters":
        ag_spec, ag_rows = load_ag_grid_page(request)
        return {
            "group": _("Tables"),
            "title": _("Column search & Set filters"),
            "description": _("Column headers can expose a normal text search or a selectable set of values. The AG Grid Region header demonstrates the set variant; a normal filter accepts a text expression."),
            "how_it_works": _("The spec selects the filter kind per column. The host receives the resulting model and translates it to SQL, an API query, or an in-memory predicate."),
            "python_contract": "GridViewColumn(id=\"region\", filter=GridViewFilter(type=\"set\", ...))\nGridViewColumn(id=\"product\", filter=GridViewFilter(type=\"text\", ...))",
            "spec": ag_spec,
            "rows": ag_rows,
        }

    # 5. Pagination: Server-Side Audit Logs
    if slug == "pagination":
        spec = GridViewSpec(
            id="audit_pagination_demo",
            blocks=(
                GridViewTable(
                    id="audit_logs_table",
                    title="Security Audit Trail",
                    backend="simple",
                    columns=(
                        GridViewColumn(id="event_id", label="Event ID", field="event_id"),
                        GridViewColumn(id="timestamp", label="Timestamp", field="timestamp"),
                        GridViewColumn(id="actor", label="User / Actor", field="actor"),
                        GridViewColumn(id="action", label="Action Executed", field="action"),
                        GridViewColumn(id="ip", label="IP Address", field="ip"),
                        GridViewColumn(id="status", label="Result", field="status", renderer="badge"),
                    ),
                    pagination=GridViewTablePagination(
                        page=2,
                        page_size=5,
                        total=25,
                        page_size_options=(5, 10, 25),
                        mode="fragment",
                        fragment_endpoint="/simple/fragment/",
                    ),
                    striped=True,
                ),
            ),
            layout=GridViewLayout(root=GridViewArea(id="root", blocks=("audit_logs_table",))),
        )
        assert validate_spec(spec).ok
        return {
            "group": _("Tables"),
            "title": _("Pagination"),
            "description": _("The footer exposes page sizes and page navigation. This example demonstrates server-side slicing for an enterprise audit trail."),
            "how_it_works": _("The host reads page and page_size, slices rows, then returns the same validated spec with fresh pagination metadata."),
            "python_contract": "GridViewTablePagination(page=2, page_size=5, total=25, page_size_options=(5, 10, 25), mode=\"fragment\", fragment_endpoint=\"/simple/fragment/\")",
            "spec": spec,
            "rows": AUDIT_LOGS,
        }

    # 6. Column Settings: Clinical Registry with Pinning & Ordering
    if slug == "column-settings":
        rows = get_patient_registry()[:7]
        spec = GridViewSpec(
            id="patient_settings_demo",
            blocks=(
                GridViewToolbar(
                    id="patient_toolbar",
                    target="patient_registry_table",
                    presentation="default",
                    search=GridViewSearch(bind="patient_registry_table", mode="smart", placeholder=_("Search patient cohort...")),
                ),
                GridViewFilters(
                    id="patient_filters",
                    title=_("Clinical filters"),
                    presentation="drawer",
                    target="patient_registry_table",
                    schema=(
                        GridViewFilter(
                            id="status",
                            label=_("Trial Status"),
                            param="status",
                            type="select",
                            scope="client",
                            options=(
                                GridViewFilterOption(value="Active", label=_("Active")),
                                GridViewFilterOption(value="Withdrawn", label=_("Withdrawn")),
                                GridViewFilterOption(value="Completed", label=_("Completed")),
                            ),
                        ),
                    ),
                ),
                GridViewTable(
                    id="patient_registry_table",
                    title=_("Clinical Trials Cohort - open Filters for column settings"),
                    backend="simple",
                    columns=(
                        GridViewColumn(id="patient_id", label=_("Patient ID"), field="patient_id", pinned="left"),
                        GridViewColumn(id="site", label=_("Hospital Site"), field="site"),
                        GridViewColumn(id="arm", label=_("Trial Arm"), field="arm"),
                        GridViewColumn(id="age", label=_("Age"), field="age", type="number", align="right"),
                        GridViewColumn(id="gender", label=_("Gender"), field="gender"),
                        GridViewColumn(id="biomarker_level", label=_("Biomarker (ng/mL)"), field="biomarker_level", type="number", align="right"),
                        GridViewColumn(id="status", label=_("Trial Status"), field="status", renderer="badge"),
                        GridViewColumn(id="adverse_event", label=_("Adverse Events"), field="adverse_event"),
                    ),
                    settings=("drawer",),
                    striped=True,
                ),
            ),
            layout=GridViewLayout(
                root=GridViewArea(
                    id="root",
                    blocks=("patient_toolbar",),
                    areas=(
                        GridViewArea(
                            id="column_settings_workspace",
                            type="split",
                            areas=(
                                GridViewArea(
                                    id="patient_filters_area",
                                    type="sidebar",
                                    blocks=("patient_filters",),
                                    style=GridViewStyle(width="content"),
                                ),
                                GridViewArea(
                                    id="patient_table_area",
                                    type="table-card",
                                    blocks=("patient_registry_table",),
                                ),
                            ),
                        ),
                    ),
                )
            ),
        )
        assert validate_spec(spec).ok
        return {
            "group": _("Tables"),
            "title": _("Column settings"),
            "description": _("The Filters drawer sits beside the table and includes a Settings tab for column visibility, pinning, ordering, and presets."),
            "how_it_works": _("GridViewFilters(presentation=\"drawer\") hosts the table's column controls in its Settings tab. Session layout state lives in localStorage."),
            "python_contract": "GridViewFilters(presentation=\"drawer\", target=\"patient_registry_table\") + GridViewTable(settings=(\"drawer\",))",
            "spec": spec,
            "rows": rows,
        }

    # 7. Toolbar & Actions: Cloud Infrastructure Fleet (Consolidated)
    if slug in ("toolbar", "toolbar-inline", "toolbar-panel", "smart-search", "saved-searches", "exports", "toolbar-icons"):
        rows = get_server_fleet()
        spec = GridViewSpec(
            id="fleet_toolbar_demo",
            blocks=(
                GridViewToolbar(
                    id="fleet_toolbar",
                    presentation="default",
                    search=GridViewSearch(bind="fleet_table", mode="smart", saved=True, backend="client"),
                    actions="fleet_actions",
                    target="fleet_table",
                ),
                GridViewActions(
                    id="fleet_actions",
                    items=(
                        GridViewExportAction(id="pdf", format="pdf", target="fleet_table", label="PDF Fleet Report"),
                        GridViewExportAction(id="xlsx", format="xlsx", target="fleet_table", label="Excel Export"),
                    ),
                ),
                GridViewTable(
                    id="fleet_table",
                    title="Cloud Infrastructure Nodes — All Toolbar Controls Active",
                    backend="simple",
                    columns=(
                        GridViewColumn(id="hostname", label="Node Hostname", field="hostname"),
                        GridViewColumn(id="env", label="Environment", field="env", renderer="badge"),
                        GridViewColumn(id="role", label="Role", field="role"),
                        GridViewColumn(id="status", label="Status", field="status", renderer="badge"),
                        GridViewColumn(id="cpu", label="CPU (%)", field="cpu", type="number", align="right"),
                        GridViewColumn(id="ram", label="RAM (%)", field="ram", type="number", align="right"),
                        GridViewColumn(id="latency_ms", label="Latency (ms)", field="latency_ms", type="number", align="right"),
                    ),
                    settings=("modal",),
                    striped=True,
                ),
            ),
            layout=GridViewLayout(root=GridViewArea(id="root", blocks=("fleet_toolbar", "fleet_table"))),
        )
        assert validate_spec(spec).ok

        controls_reference = (
            {
                "id": "search_input",
                "title": _("Smart Search Input & Evaluator"),
                "tag": 'GridViewSearch(mode="smart")',
                "element_html": '<div class="cm-toolbar-search cm-toolbar-search--compact" style="pointer-events: none; max-width: 20rem;"><div class="cm-toolbar-search-field"><svg class="cm-toolbar-search-icon" width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="11" cy="11" r="8"/><path d="m21 21-4.35-4.35"/></svg><input type="search" class="cm-toolbar-search-input" value="cpu:>40 env:Production" readonly><button type="button" class="cm-search-help-btn" tabindex="-1"><svg class="cm-search-help-icon" width="16" height="16" viewBox="0 0 24 24" fill="none"><circle cx="12" cy="12" r="9" stroke="currentColor" stroke-width="2"/><circle cx="12" cy="8" r="1.35" fill="currentColor"/><path d="M12 11v5" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg></button></div></div>',
                "description": _("Unified query field supporting plain text terms, column-scoped filters, numeric comparisons, and logical expressions across all table columns."),
                "action": _("Live-filters visible rows in real time without page reload (or triggers debounced server requests)."),
                "spec_snippet": 'GridViewSearch(bind="fleet_table", mode="smart", backend="client", saved=True)',
                "rules": (
                    (_("Free text"), "term", _("Case-insensitive substring search across all searchable columns"), "worker"),
                    (_("Field scoping"), "field:value", _("Restricts match to a specific column key or header identifier"), "env:Production"),
                    (_("Numeric comparisons"), "field:>N, field:<N, >=", _("Evaluates numeric cell values mathematically"), "cpu:>80, latency_ms:<20"),
                    (_("Negation / NOT"), "-term, -field:value", _("Excludes rows matching the term or column value"), "-status:degraded"),
                    (_("Exact phrase"), '"exact text"', _("Matches multi-word strings in exact sequential order"), '"Cluster Node 01"'),
                    (_("OR branching"), "val1, val2 / val1", _("Matches records satisfying any of the specified values"), "West, East"),
                ),
            },
            {
                "id": "search_help",
                "title": _("Search Syntax Guide (ℹ️)"),
                "tag": 'Automatic in mode="smart"',
                "element_html": '<button type="button" class="cm-search-help-btn" style="pointer-events: none;"><svg class="cm-search-help-icon" width="16" height="16" viewBox="0 0 24 24" fill="none"><circle cx="12" cy="12" r="9" stroke="currentColor" stroke-width="2"/><circle cx="12" cy="8" r="1.35" fill="currentColor"/><path d="M12 11v5" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg></button>',
                "description": _("Information trigger embedded inside the search field providing quick access to supported query syntax and available column identifiers."),
                "action": _("Shows a floating tooltip explaining active column keys, comparison operators, and query examples."),
                "spec_snippet": 'Emitted automatically whenever mode="smart" is declared on GridViewSearch',
            },
            {
                "id": "bookmark_search",
                "title": _("Bookmark Query (🔖)"),
                "tag": 'GridViewSearch(saved=True)',
                "element_html": '<button type="button" class="cm-toolbar-search-action cm-toolbar-search-action--save" style="pointer-events: none;"><svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m19 21-7-4-7 4V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2z"/></svg></button>',
                "description": _("Bookmark icon allowing users to save the current search string and active filter criteria as a reusable named preset."),
                "action": _("Prompts for a preset title and persists the query to browser localStorage (or host user preferences)."),
                "spec_snippet": 'GridViewSearch(saved=True)',
            },
            {
                "id": "saved_searches",
                "title": _("Saved Searches Menu (📁)"),
                "tag": 'GridViewSearch(saved=True)',
                "element_html": '<button type="button" class="cm-toolbar-search-action cm-toolbar-search-action--load" style="pointer-events: none;"><svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"/></svg></button>',
                "description": _("Menu listing previously saved searches, allowing operators to quickly toggle between common operational views."),
                "action": _("Opens the saved-search menu to select or manage stored query presets."),
                "spec_snippet": 'GridViewSearch(saved=True)',
            },
            {
                "id": "pdf_export",
                "title": _("PDF Document Export Action (📄)"),
                "tag": 'GridViewExportAction(format="pdf")',
                "element_html": '<div class="cm-export-group cm-export-group--paired"><a href="#" class="cm-export-btn cm-export-btn--pdf" style="pointer-events: none;"><svg class="cm-export-btn-icon" width="14" height="14" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M7 21h10a2 2 0 002-2V9.414a1 1 0 00-.293-.707l-5.414-5.414A1 1 0 0012.586 3H7a2 2 0 00-2 2v14a2 2 0 002 2z"/><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 9h4m-4 4h6m-6 4h4"/></svg><span class="cm-export-btn-label">PDF</span></a></div>',
                "description": _("Declared export button triggering formatted PDF document generation reflecting active filters, visible columns, and sorting."),
                "action": _("Calls the server-side export route with current request parameters and streams a printable PDF document."),
                "spec_snippet": 'GridViewExportAction(id="pdf", format="pdf", target="fleet_table", label="PDF Fleet Report")',
            },
            {
                "id": "xlsx_export",
                "title": _("Excel Spreadsheet (.xlsx) Export Action (📊)"),
                "tag": 'GridViewExportAction(format="xlsx")',
                "element_html": '<div class="cm-export-group cm-export-group--paired"><a href="#" class="cm-export-btn cm-export-btn--xlsx" style="pointer-events: none;"><svg class="cm-export-btn-icon" width="14" height="14" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 17v-2m3 2v-4m3 4v-6m2 10H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z"/></svg><span class="cm-export-btn-label">XLSX</span></a></div>',
                "description": _("Declared export button generating a clean Microsoft Excel workbook with typed cell formats (numbers, currencies, dates)."),
                "action": _("Generates and downloads an .xlsx spreadsheet adhering to active column order and visibility settings."),
                "spec_snippet": 'GridViewExportAction(id="xlsx", format="xlsx", target="fleet_table", label="Excel Export")',
            },
            {
                "id": "column_settings",
                "title": _("Column Settings Gear Modal (⚙️)"),
                "tag": 'settings=("modal",)',
                "element_html": '<button type="button" class="cm-toolbar-btn" style="pointer-events: none;"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="3"></circle><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1 0 2.83 2 2 0 0 1-2.83 0l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-2 2 2 2 0 0 1-2-2v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83 0 2 2 0 0 1 0-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1-2-2 2 2 0 0 1 2-2h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 0-2.83 2 2 0 0 1 2.83 0l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 2-2 2 2 0 0 1 2 2v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 0 2 2 0 0 1 0 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 2 2 2 2 0 0 1-2 2h-.09a1.65 1.65 0 0 0-1.51 1z"></path></svg></button>',
                "description": _("Interactive settings trigger placed in the toolbar and table header. Enables user-level column management (drag & drop reordering via SortableJS, toggle column visibility, pin columns left/right)."),
                "action": _("Opens the portaled column customizer modal dialog and saves preferences into browser localStorage."),
                "spec_snippet": 'settings=("modal",)',
            },
        )

        return {
            "group": _("Toolbar & Actions"),
            "title": _("Toolbar & Actions"),
            "description": _("Unified operational bar: Smart Search, bookmarking, syntax guide, saved presets, PDF/Excel exports, and column settings."),
            "how_it_works": _("GridViewToolbar binds every control to its target table by ID. All buttons, search fields, and modals are declared declaratively in the spec."),
            "python_contract": "GridViewToolbar(\n    id=\"fleet_toolbar\",\n    search=GridViewSearch(bind=\"fleet_table\", mode=\"smart\", saved=True),\n    actions=\"fleet_actions\",\n    target=\"fleet_table\",\n)\nGridViewActions(\n    id=\"fleet_actions\",\n    items=(\n        GridViewExportAction(id=\"pdf\", format=\"pdf\", target=\"fleet_table\"),\n        GridViewExportAction(id=\"xlsx\", format=\"xlsx\", target=\"fleet_table\"),\n    ),\n)",
            "spec": spec,
            "rows": rows,
            "controls_reference": controls_reference,
        }

    # 8. Action Bars & Modals
    if slug == "actions":
        spec = GridViewSpec(
            id="actions_showcase_demo",
            blocks=(
                GridViewActions(
                    id="operations_action_bar",
                    items=(
                        GridViewExportAction(id="export_pdf", format="pdf", target="services_table", label=_("Export PDF Report"), icon="download"),
                        GridViewExportAction(id="export_xlsx", format="xlsx", target="services_table", label=_("Export Excel (.xlsx)"), icon="download"),
                        GridViewButtonAction(id="test_alert", action="demo-alert-interceptor", target="services_table", label=_("Test alert interceptor")),
                        GridViewButtonAction(id="push_toast", action="demo-push-toast", target="services_table", label=_("Push toast")),
                    ),
                ),
                GridViewTable(
                    id="services_table",
                    title="Active Cloud Microservices & Action Triggers",
                    backend="simple",
                    columns=(
                        GridViewColumn(id="service", label="Service Name", field="service"),
                        GridViewColumn(id="endpoint", label="Health Endpoint", field="endpoint"),
                        GridViewColumn(id="status", label="Status", field="status", renderer="badge"),
                        GridViewColumn(id="latency", label="Latency (ms)", field="latency", type="number", align="right"),
                    ),
                    striped=True,
                ),
            ),
            layout=GridViewLayout(root=GridViewArea(id="root", blocks=("operations_action_bar", "services_table"))),
        )
        assert validate_spec(spec).ok
        actions_reference = (
            {
                "type": "GridViewExportAction",
                "tag": 'format="pdf" | "xlsx"',
                "title": _("Export Action Trigger"),
                "desc": _("Icon-only export links retain accessible labels and titles while downloading PDF reports or Excel workbooks."),
                "code": 'GridViewExportAction(id="export_pdf", format="pdf", target="services_table", label="Export PDF", icon="download")',
            },
            {
                "type": "GridViewButtonAction",
                "tag": 'target="..."',
                "title": _("Custom Button Action"),
                "desc": _("Registered action handlers can exercise system alert interception and toast notifications from the live preview."),
                "code": 'GridViewButtonAction(id="test_alert", action="demo-alert-interceptor", label="Test alert")\nwindow.GridView.registerAction("demo-alert-interceptor", () => window.alert("Test"))\nwindow.GridView.notify({ message: "Saved", tone: "success" })',
            },
            {
                "type": "GridViewMenuAction",
                "tag": 'items=(...)',
                "title": _("Dropdown Menu Action"),
                "desc": _("Groups secondary and destructive actions inside an accessible dropdown menu button."),
                "code": 'GridViewMenuAction(id="more_ops", label="More Actions", items=(...))',
            },
            {
                "type": "GridViewOverlayAction",
                "tag": 'overlay="modal"',
                "title": _("Modal Dialog Trigger"),
                "desc": _("Opens a portaled overlay dialog for complex operational workflows without leaving the grid view context."),
                "code": 'GridViewOverlayAction(id="details_modal", label="Inspect Node", overlay="node_inspector")',
            },
        )
        return {
            "group": _("Toolbar & Actions"),
            "title": _("Action bars & Modals"),
            "description": _("Top-level action bars and table-bound triggers for PDF/Excel exports, operational workflows, and modal dialogs."),
            "how_it_works": _("GridViewActions renders compact export icons and registered test actions. The alert button exercises the global window.alert interceptor; the toast button calls GridView.notify."),
            "python_contract": "GridViewActions(items=(GridViewExportAction(icon=\"download\"), GridViewButtonAction(action=\"demo-alert-interceptor\"), GridViewButtonAction(action=\"demo-push-toast\")))",
            "spec": spec,
            "rows": (
                {"service": "auth-service", "endpoint": "/api/v1/auth/health", "status": "active", "latency": 12},
                {"service": "billing-api", "endpoint": "/api/v1/billing/health", "status": "active", "latency": 24},
                {"service": "search-indexer", "endpoint": "/api/v1/indexer/health", "status": "active", "latency": 8},
                {"service": "notification-gw", "endpoint": "/api/v1/notifications/health", "status": "active", "latency": 19},
            ),
            "actions_reference": actions_reference,
        }

    # 8a. Product tree navigation
    if slug == "tree":
        tree = build_product_tree_nav("taxonomy_tree", interactive=False)
        spec = GridViewSpec(
            id="taxonomy_tree_demo",
            blocks=(tree,),
            layout=GridViewLayout(root=GridViewArea(id="root", blocks=(tree.id,))),
        )
        assert validate_spec(spec).ok
        return {
            "group": _("Content & Info"),
            "title": _("Product tree"),
            "description": _(
                "GridViewNav renders the shared sample products as a searchable category tree."
            ),
            "how_it_works": _(
                "The host creates GridViewNavItem nodes from its products. GridViewSpec renders the tree and handles expand, collapse, search, and selection."
            ),
            "python_contract": (
                "GridViewNav(\n"
                "    id=\"taxonomy_tree\",\n"
                "    presentation=\"tree\",\n"
                "    items=load_product_tree(interactive=False),\n"
                ")"
            ),
            "spec": spec,
            "rows": (),
        }

    # 9. Info Blocks & Callouts
    if slug == "info-blocks":
        spec = GridViewSpec(
            id="info_blocks_demo",
            blocks=(
                GridViewContent(
                    id="callout_info",
                    role="callout",
                    tone="info",
                    title="Scheduled Maintenance Window (Info)",
                    body="Database index optimization is scheduled for Sunday 02:00–04:00 UTC. Live reads and order processing will continue without downtime.",
                    dismissible=True,
                ),
                GridViewContent(
                    id="callout_warning",
                    role="callout",
                    tone="warning",
                    title="Webhook Delivery Quota (Warning)",
                    body="Your workspace has reached 88% of its allocated monthly webhook deliveries. Consider upgrading your plan or filtering events.",
                ),
                GridViewContent(
                    id="callout_danger",
                    role="callout",
                    tone="danger",
                    title="Primary Cluster Failover (Danger)",
                    body="Automated failover was initiated at 14:22 UTC for database shard #3. Read/write operations have successfully switched to replica-01.",
                ),
                GridViewContent(
                    id="callout_success",
                    role="callout",
                    tone="success",
                    title="Production Rollout Completed (Success)",
                    body="Release v3.8.0 successfully completed automated canary verification and is now serving 100% of production traffic.",
                    dismissible=True,
                ),
                GridViewContent(
                    id="banner_neutral",
                    role="banner",
                    tone="neutral",
                    title="Declarative UI Architecture (Neutral Banner)",
                    body="Notice blocks are declared directly in pure Python. The package takes care of semantic tone styling, accessible ARIA roles, and dismiss states.",
                ),
            ),
            layout=GridViewLayout(
                root=GridViewArea(
                    id="root",
                    blocks=("callout_info", "callout_warning", "callout_danger", "callout_success", "banner_neutral"),
                )
            ),
        )
        assert validate_spec(spec).ok

        callout_reference = (
            {
                "tone": "info",
                "name": _("Information Notice (info)"),
                "badge": "🔵 Info",
                "role": 'role="callout" | "banner"',
                "aria": 'role="status", aria-live="polite"',
                "usage": _("General system announcements, scheduled maintenance windows, feature highlights, and tips."),
                "code": 'GridViewContent(id="info_1", role="callout", tone="info", title="Notice", body="...", dismissible=True)',
            },
            {
                "tone": "warning",
                "name": _("Warning Advisory (warning)"),
                "badge": "🟡 Warning",
                "role": 'role="callout" | "banner"',
                "aria": 'role="status", aria-live="polite"',
                "usage": _("Approaching resource limits, deprecation notices, uncommitted draft changes, or transient degradation."),
                "code": 'GridViewContent(id="warn_1", role="callout", tone="warning", title="Quota Limit", body="...")',
            },
            {
                "tone": "danger",
                "name": _("Critical Alert (danger)"),
                "badge": "🔴 Danger",
                "role": 'role="callout" | "banner"',
                "aria": 'role="alert", aria-live="assertive"',
                "usage": _("Service outages, validation errors, security alerts, and blocked transactional operations."),
                "code": 'GridViewContent(id="err_1", role="callout", tone="danger", title="Failover", body="...")',
            },
            {
                "tone": "success",
                "name": _("Success Confirmation (success)"),
                "badge": "🟢 Success",
                "role": 'role="callout" | "banner"',
                "aria": 'role="status", aria-live="polite"',
                "usage": _("Successful batch commits, deployment completions, backup verifications, and resolved tasks."),
                "code": 'GridViewContent(id="ok_1", role="callout", tone="success", title="Completed", body="...", dismissible=True)',
            },
            {
                "tone": "neutral",
                "name": _("Neutral Banner (neutral / default)"),
                "badge": "⚪ Neutral",
                "role": 'role="banner" | "note" | "markdown"',
                "aria": 'role="region"',
                "usage": _("Standard documentation text, contextual hints, and instructional callouts."),
                "code": 'GridViewContent(id="note_1", role="banner", tone="neutral", title="Documentation", body="...")',
            },
        )

        return {
            "group": _("Content & Info"),
            "title": _("Info blocks & Callouts"),
            "description": _("Contextual message banners, dismissible alerts, and status callouts with semantic tone tokens (info, warning, danger, success, neutral)."),
            "how_it_works": _("Callout blocks are declared directly in Python with semantic tones and optional dismiss state. GridViewSpec compiles them into accessible alert/status HTML elements."),
            "python_contract": "GridViewContent(\n    id=\"notice_warning\",\n    role=\"callout\",\n    tone=\"warning\",\n    title=\"Webhook Quota\",\n    body=\"Your workspace has reached 88% of its monthly quota.\",\n    dismissible=True,\n)",
            "spec": spec,
            "rows": (),
            "callout_reference": callout_reference,
        }

    # 10. Cards & Status Panels
    if slug == "cards":
        spec = GridViewSpec(
            id="cards_showcase_demo",
            blocks=(
                GridViewCards(
                    id="cluster_overview_cards",
                    presentation="grid",
                    cards=(
                        GridViewCard(id="c1", title="Kubernetes Cluster", subtitle="us-east-1 (Primary)", value="99.98% SLA", icon="🌐", tone="positive"),
                        GridViewCard(id="c2", title="Active Microservices", subtitle="32 / 32 Healthy", value="100%", icon="⚡", tone="positive"),
                        GridViewCard(id="c3", title="Pending Migrations", subtitle="Schema V4 rollout", value="2 Queued", icon="🚀", tone="info"),
                        GridViewCard(id="c4", title="Memory Pressure", subtitle="eu-west-01 worker pool", value="84.2%", icon="⚠️", tone="warning"),
                    ),
                ),
            ),
            layout=GridViewLayout(root=GridViewArea(id="root", blocks=("cluster_overview_cards",))),
        )
        assert validate_spec(spec).ok
        cards_reference = (
            {
                "presentation": "grid",
                "title": _("Responsive Card Grid (presentation='grid')"),
                "desc": _("Auto-fit multi-column grid displaying key entity metrics and operational status snapshots."),
                "code": 'GridViewCards(id="kpi_grid", presentation="grid", cards=(...))',
            },
            {
                "presentation": "stack",
                "title": _("Vertical Stack Cards (presentation='stack')"),
                "desc": _("Vertical list of detailed summary cards ideal for narrow sidebars and modal drawers."),
                "code": 'GridViewCards(id="detail_stack", presentation="stack", cards=(...))',
            },
            {
                "presentation": "carousel",
                "title": _("Horizontal Scrollable Carousel"),
                "desc": _("Horizontal carousel of cards for compact mobile screens or extensive entity catalogs."),
                "code": 'GridViewCards(id="card_carousel", presentation="carousel", cards=(...))',
            },
        )
        return {
            "group": _("Content & Info"),
            "title": _("Cards & Status"),
            "description": _("Structured cards, metric panels, and status chips for displaying high-level entity overviews, cluster health, and workflow status."),
            "how_it_works": _("GridViewCards maps structured items (icon, title, subtitle, value, tone) into clean CSS grid panels with automatic light/dark theme adaptation."),
            "python_contract": "GridViewCards(\n    id=\"cluster_overview_cards\",\n    presentation=\"grid\",\n    cards=(\n        GridViewCard(id=\"c1\", title=\"Cluster\", value=\"99.98% SLA\", icon=\"🌐\", tone=\"positive\"),\n        GridViewCard(id=\"c2\", title=\"Services\", value=\"100%\", icon=\"⚡\", tone=\"positive\"),\n    ),\n)",
            "spec": spec,
            "rows": (),
            "cards_reference": cards_reference,
        }


    # 10b. Gallery + package lightbox
    if slug == "gallery":
        spec = GridViewSpec(
            id="gallery_showcase_demo",
            blocks=(
                GridViewGallery(
                    id="fleet_photos",
                    presentation="grid",
                    columns=4,
                    lightbox=True,
                    images=(
                        GridViewImageSource(id="g1", url="https://picsum.photos/id/1015/1200/800", thumb="https://picsum.photos/id/1015/400/300", alt="Ridge road"),
                        GridViewImageSource(id="g2", url="https://picsum.photos/id/1018/1200/800", thumb="https://picsum.photos/id/1018/400/300", alt="Forest valley"),
                        GridViewImageSource(id="g3", url="https://picsum.photos/id/1025/1200/800", thumb="https://picsum.photos/id/1025/400/300", alt="Labrador"),
                        GridViewImageSource(id="g4", url="https://picsum.photos/id/1039/1200/800", thumb="https://picsum.photos/id/1039/400/300", alt="Waterfall"),
                        GridViewImageSource(id="g5", url="https://picsum.photos/id/1043/1200/800", thumb="https://picsum.photos/id/1043/400/300", alt="Mountain path"),
                        GridViewImageSource(id="g6", url="https://picsum.photos/id/1069/1200/800", thumb="https://picsum.photos/id/1069/400/300", alt="Night city"),
                    ),
                ),
            ),
            layout=GridViewLayout(root=GridViewArea(id="root", blocks=("fleet_photos",))),
        )
        assert validate_spec(spec).ok
        cards_reference = (
            {
                "presentation": "grid",
                "title": _("Grid (presentation='grid')"),
                "desc": _("Default thumbnail grid. Click opens the package lightbox."),
                "code": 'GridViewGallery(id="photos", presentation="grid", lightbox=True, images=(...))',
            },
            {
                "presentation": "filmstrip",
                "title": _("Filmstrip"),
                "desc": _("Horizontal strip of thumbs; same lightbox runtime."),
                "code": 'GridViewGallery(id="photos", presentation="filmstrip", lightbox=True, images=(...))',
            },
            {
                "presentation": "lightbox",
                "title": _("Package lightbox"),
                "desc": _("No extra JS library. Overlay is created on first open; Escape and arrows navigate."),
                "code": "lightbox=True  # default; ships in gridviewspec.min.js",
            },
        )
        return {
            "group": _("Content & Info"),
            "title": _("Gallery & Lightbox"),
            "description": _("Resolved image URLs in GridViewGallery. The package runtime opens a lightbox; the host only supplies URLs."),
            "how_it_works": _("Declare GridViewGallery with lightbox=True. gridviewspec.min.js binds thumbs, fetches optional datasource JSON, and opens one document overlay."),
            "python_contract": "GridViewGallery(\n    id=\"fleet_photos\",\n    presentation=\"grid\",\n    lightbox=True,\n    images=(\n        GridViewImageSource(id=\"g1\", url=\"...\", alt=\"Ridge road\"),\n    ),\n)",
            "spec": spec,
            "rows": (),
            "cards_reference": cards_reference,
        }

    # 11. Filters: Faceted Filtering Lab
    if slug == "filters":
        filters_page = load_filter_lab_page(request)
        return {
            "group": _("Filtering"),
            "title": _("Filters"),
            "description": _("Single select closes immediately. Multiselect batches quick checkbox choices for 350 ms, then updates the server/faceted result and reopens the menu after an HTMX swap."),
            "how_it_works": _("The host owns filter parsing and facets; the spec describes options, scope, target, and current selection."),
            "python_contract": "GridViewFilters(id=\"sales_filters\", schema=(GridViewFilter(type=\"multiselect\", ...),), target=\"sales_table\")",
            "spec": filters_page.spec,
            "rows": filters_page.rows,
        }

    # 12. KPI Cards: Executive Financial Metrics
    if slug == "kpi-cards":
        spec = GridViewSpec(
            id="kpi_showcase_demo",
            blocks=(
                GridViewKpi(
                    id="saas_kpi_cards",
                    presentation="cards",
                    items=(
                        KpiSpec(label="Total ARR", column_key="arr", aggregate="sum", format="currency", tone="primary"),
                        KpiSpec(label="Net MRR", column_key="mrr", aggregate="sum", format="currency", tone="positive"),
                        KpiSpec(label="Active Accounts", column_key="account_id", aggregate="count", format="number", tone="info"),
                        KpiSpec(label="Avg Seats / Account", column_key="seats", aggregate="avg", format="number", tone="default"),
                        KpiSpec(label="Forecasted ARR", value=12300000, format="currency", tone="info"),
                    ),
                ),
                GridViewTable(
                    id="kpi_underlying_table",
                    title="Account Ledger (KPI aggregated source)",
                    backend="simple",
                    columns=(
                        GridViewColumn(id="company", label="Company", field="company"),
                        GridViewColumn(id="plan", label="Plan", field="plan", renderer="badge"),
                        GridViewColumn(id="mrr", label="MRR", field="mrr", type="currency", align="right"),
                        GridViewColumn(id="arr", label="ARR", field="arr", type="currency", align="right"),
                        GridViewColumn(id="seats", label="Seats", field="seats", type="number", align="right"),
                    ),
                    striped=True,
                ),
            ),
            layout=GridViewLayout(root=GridViewArea(id="root", blocks=("saas_kpi_cards", "kpi_underlying_table"))),
        )
        assert validate_spec(spec).ok
        return {
            "group": _("Analytics"),
            "title": _("KPI & Metrics"),
            "description": _("KPI values dynamically aggregate the current host row slice, or render explicit precalculated server metrics (e.g. from SQL stats)."),
            "how_it_works": _("The host supplies rows for dynamic aggregation or explicit values in KpiSpec. The spec declares label, format, tone, and placement."),
            "python_contract": "KpiSpec(label=\"Forecasted ARR\", value=12300000, format=\"currency\")",
            "spec": spec,
            "rows": get_saas_accounts()[:6],
        }

    # 13. Charts: ECharts Visualization
    if slug == "charts":
        dashboard = load_dashboard_page(request)
        return {
            "group": _("Analytics"),
            "title": _("ECharts Visualization"),
            "description": _("Charts receive host-computed datasets and render after their scope exists. The example includes bar, line, and donut variants in the dashboard."),
            "how_it_works": _("The host shapes chart points; the spec declares type, axes, series, and layout."),
            "python_contract": "GridViewCharts(charts=(GridViewChart(id=\"trend\", type=\"line\", x=\"date\", y=(\"amount\",), data=points),))",
            "spec": dashboard.spec,
            "rows": dashboard.rows,
        }

    # 14. Layout: Complete Layout Engine & Assembly Guide
    if slug == "layout":
        composition_spec = build_composition_spec()
        layout_guide = {
            "principles": (
                {
                    "icon": "🌳",
                    "title": _("Hierarchical Area Tree"),
                    "tag": "GridViewLayout",
                    "desc_html": _("Layout is defined as a tree of GridViewArea nodes rooted at GridViewLayout. Each node hosts assigned data/UI blocks, child sub-areas, or nested panes."),
                },
                {
                    "icon": "🔀",
                    "title": _("Asymmetric Split Panes"),
                    "tag": "type='split'",
                    "desc_html": _("Side-by-side columns (such as a 70% primary table and a 30% trend chart) with automatic responsive collapsing to a single column on mobile screens."),
                },
                {
                    "icon": "🎨",
                    "title": _("Surface Styling & Sizing"),
                    "tag": "GridViewStyle",
                    "desc_html": _("Configure container surfaces (card, panel, flat, tint), sizing rules (full, content), responsive gaps, inner padding, and sticky toolbar anchoring."),
                },
                {
                    "icon": "⚡",
                    "title": _("Declarative Target Wiring"),
                    "tag": "target | bind | area",
                    "desc_html": _("Directly bind interactive components by ID: Toolbars and Filters point to target tables, Search queries bind to data tables, and Tabs toggle area visibility."),
                },
            ),
            "area_matrix": (
                {
                    "kind": "type='stack'",
                    "name": _("Vertical Stack"),
                    "flow": "⬇️ " + _("Vertical 1-column sequence"),
                    "responsive": _("Standard full-width flow; maintains vertical spacing on all screen sizes."),
                    "use_case": _("Sequential page flow, headers, KPI rows, footers."),
                    "code": "GridViewArea(id='a_stack', type='stack', blocks=('kpis', 'main_table'))",
                },
                {
                    "kind": "type='split'",
                    "name": _("Asymmetric Split"),
                    "flow": "➡️ " + _("Multi-column horizontal split"),
                    "responsive": _("Desktop 70%/30% or 50%/50%; automatically collapses into a 1-column vertical stack on mobile."),
                    "use_case": _("Primary table + side trend chart, master table + detail panel."),
                    "code": "GridViewArea(id='a_split', type='split', areas=(\n    GridViewArea(id='left', blocks=('orders_table',), style=GridViewStyle(width='full')),\n    GridViewArea(id='right', blocks=('trend_chart',), style=GridViewStyle(width='content')),\n))",
                },
                {
                    "kind": "type='tabs'",
                    "name": _("Tabbed Panes"),
                    "flow": "🗂️ " + _("Tab-switched pane visibility"),
                    "responsive": _("Horizontal tab buttons with client-side area swapping without full-page navigation."),
                    "use_case": _("Multi-view workspaces (Overview / Orders / Analytics / History)."),
                    "code": "GridViewTabs(id='tabs', tabs=(\n    GridViewTab(id='t1', label='Overview', area='area_overview', active=True),\n    GridViewTab(id='t2', label='Analytics', area='area_analytics'),\n))",
                },
                {
                    "kind": "type='grid'",
                    "name": _("CSS Grid Matrix"),
                    "flow": "🔲 " + _("Multi-column responsive grid"),
                    "responsive": _("Auto-fit columns adapting to available viewport width with configurable gap."),
                    "use_case": _("Card galleries, status metric clusters, health boards."),
                    "code": "GridViewArea(id='a_grid', type='grid', blocks=('c1', 'c2', 'c3', 'c4'))",
                },
                {
                    "kind": "type='table-card'",
                    "name": _("Table Card Wrapper"),
                    "flow": "🃏 " + _("Framed surface container"),
                    "responsive": _("Elevated container with border, subtle shadow, and attached toolbar header."),
                    "use_case": _("Framing tables in complex SaaS admin portals."),
                    "code": "GridViewArea(id='a_card', type='table-card', blocks=('orders_tb', 'orders_table'))",
                },
            ),
            "wiring_rules": (
                {
                    "attribute": "target='table_id'",
                    "owner": "GridViewToolbar, GridViewFilters, GridViewExportAction",
                    "effect": _("Directs toolbar actions, filter reloads, and export downloads to the specific table instance."),
                },
                {
                    "attribute": "bind='table_id'",
                    "owner": "GridViewSearch",
                    "effect": _("Evaluates search query expressions (syntax, column scoping) directly against the bound table."),
                },
                {
                    "attribute": "area='area_id'",
                    "owner": "GridViewTab",
                    "effect": _("Activates and reveals the specified child GridViewArea when the tab is clicked by the user."),
                },
                {
                    "attribute": "style=GridViewStyle(surface='...')",
                    "owner": "GridViewArea",
                    "effect": _("Applies visual container styling ('card', 'panel', 'flat', 'tint') and responsive width rules."),
                },
            ),
            "recipes": (
                {
                    "title": _("Executive Dashboard (KPI + Split Table/Chart)"),
                    "badge": _("Executive Pattern"),
                    "desc": _("Full multi-area layout combining KPI cards at the top and a 2-column split (table + trend chart) below."),
                    "python_code": (
                        "spec = GridViewSpec(\n"
                        "    id=\"exec_dashboard\",\n"
                        "    blocks=(\n"
                        "        GridViewKpi(id=\"kpis\", presentation=\"cards\", items=(...)),\n"
                        "        GridViewToolbar(id=\"toolbar\", target=\"orders_table\", search=GridViewSearch(mode=\"smart\")),\n"
                        "        GridViewTable(id=\"orders_table\", backend=\"simple\", columns=(...)),\n"
                        "        GridViewCharts(id=\"charts\", charts=(GridViewChart(type=\"donut\", ...),)),\n"
                        "    ),\n"
                        "    layout=GridViewLayout(\n"
                        "        root=GridViewArea(\n"
                        "            id=\"root\",\n"
                        "            type=\"stack\",\n"
                        "            blocks=(\"kpis\",),\n"
                        "            areas=(\n"
                        "                GridViewArea(\n"
                        "                    id=\"main_split\",\n"
                        "                    type=\"split\",\n"
                        "                    areas=(\n"
                        "                        GridViewArea(id=\"table_area\", blocks=(\"toolbar\", \"orders_table\")),\n"
                        "                        GridViewArea(id=\"chart_area\", blocks=(\"charts\",), style=GridViewStyle(surface=\"card\")),\n"
                        "                    ),\n"
                        "                ),\n"
                        "            ),\n"
                        "        )\n"
                        "    ),\n"
                        ")"
                    ),
                },
                {
                    "title": _("Multi-View Tabbed Workspace"),
                    "badge": _("Workspace Pattern"),
                    "desc": _("Single-page workspace switching between KPI Overview, Orders Table, and Analytics Charts without page reload."),
                    "python_code": (
                        "spec = GridViewSpec(\n"
                        "    id=\"tabbed_workspace\",\n"
                        "    blocks=(\n"
                        "        GridViewTabs(\n"
                        "            id=\"nav_tabs\",\n"
                        "            tabs=(\n"
                        "                GridViewTab(id=\"tab_kpi\", label=\"KPI Overview\", area=\"kpi_area\", active=True),\n"
                        "                GridViewTab(id=\"tab_table\", label=\"Orders Table\", area=\"table_area\"),\n"
                        "                GridViewTab(id=\"tab_charts\", label=\"Trend Charts\", area=\"chart_area\"),\n"
                        "            ),\n"
                        "        ),\n"
                        "        GridViewKpi(id=\"kpi_cards\", items=(...)),\n"
                        "        GridViewTable(id=\"orders_table\", backend=\"simple\", columns=(...)),\n"
                        "        GridViewCharts(id=\"charts\", charts=(...)),\n"
                        "    ),\n"
                        "    layout=GridViewLayout(\n"
                        "        root=GridViewArea(\n"
                        "            id=\"root\",\n"
                        "            blocks=(\"nav_tabs\",),\n"
                        "            areas=(\n"
                        "                GridViewArea(id=\"kpi_area\", blocks=(\"kpi_cards\",)),\n"
                        "                GridViewArea(id=\"table_area\", blocks=(\"orders_table\",)),\n"
                        "                GridViewArea(id=\"chart_area\", blocks=(\"charts\",)),\n"
                        "            ),\n"
                        "        )\n"
                        "    ),\n"
                        ")"
                    ),
                },
            ),
        }
        return {
            "group": _("Layout & Composition"),
            "title": _("Layout engine & Area tree"),
            "description": _("Declarative layout system: Area tree hierarchy, asymmetric split panes, tabbed views, surface styles, and cross-block target wiring."),
            "how_it_works": _("Layout is declared as a hierarchical tree of GridViewArea nodes. Pure Python spec controls columns, surfaces, tabs, and responsive collapsing without manual CSS or custom templates."),
            "python_contract": "GridViewLayout(\n    root=GridViewArea(\n        id=\"root\",\n        blocks=(\"notice_callout\", \"tabs_block\"),\n        areas=(\n            GridViewArea(id=\"kpi_area\", blocks=(\"kpis\",)),\n            GridViewArea(id=\"split_area\", type=\"split\", areas=(...)),\n        ),\n    )\n)",
            "spec": composition_spec,
            "rows": get_sales(),
            "layout_guide": layout_guide,
        }

    # 15. Inline Edit: Workflows
    if slug == "inline-edit":
        workflow_spec, workflow_rows = load_workflow_page()
        return {
            "group": _("Workflows"),
            "title": _("Inline editing"),
            "description": _("Edit status exposes a real POST JSON boundary and returns an explicit success/error result. Sample data resets on refresh."),
            "how_it_works": _("The host validates the edit endpoint and permissions. The spec declares editable fields, editor options, and commit endpoint."),
            "python_contract": "GridViewTableEdit(mode=\"row\", commit_endpoint=\"/workflows/edit/{id}/\", confirm=True)",
            "spec": workflow_spec,
            "rows": workflow_rows,
        }

    return None
