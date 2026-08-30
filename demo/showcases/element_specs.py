"""Rich, distinct specifications for each element in the Elements catalog.

Every element demonstrates a unique domain scenario (SaaS, Cloud Fleet,
Clinical Trials, Logistics, Security Incidents) instead of repeating
the same accessory product catalog everywhere.
"""

from __future__ import annotations

from django.http import HttpRequest
from grid_view_spec import GridViewSpec, validate_spec
from grid_view_spec.types.actions import GridViewActions, GridViewExportAction
from grid_view_spec.types.content import (
    GridViewChart,
    GridViewCharts,
    GridViewKpi,
    KpiSpec,
)
from grid_view_spec.types.filters_v2 import (
    GridViewFilter,
    GridViewFilterOption,
    GridViewFilters,
    GridViewFilterState,
)
from grid_view_spec.types.layout import GridViewArea, GridViewLayout, GridViewStyle
from grid_view_spec.types.table_v2 import (
    GridViewColumn,
    GridViewTable,
    GridViewTablePagination,
    GridViewTableSettings,
)
from grid_view_spec.types.toolbar import GridViewSearch, GridViewToolbar

from demo.data import (
    SAMPLE_PRODUCTS,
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
            "group": "Tables",
            "title": "Simple table",
            "description": "The baseline server-rendered table: typed cells, sorting, renderers, empty state, pagination, and browser-local columns.",
            "how_it_works": "The host supplies the current page of rows. The runtime adds sort, search, filter, and settings interaction without changing the structural spec.",
            "python_contract": "GridViewTable(id=\"products_table\", backend=\"simple\", columns=(...), pagination=GridViewTablePagination(...))",
            "spec": simple.spec,
            "rows": simple.rows,
        }

    # 2. AG Grid
    if slug == "ag-grid":
        ag_spec, ag_rows = load_ag_grid_page(request)
        return {
            "group": "Tables",
            "title": "AG Grid",
            "description": "AG Grid uses a Django JSON datasource with infinite scrolling. Region uses a selectable set filter, not a free-text column search.",
            "how_it_works": "The host filters, sorts, and pages JSON blocks. The package provides config, assets, browser-local settings, and datasource lifecycle.",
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
            "group": "Tables",
            "title": "Columns & Formats",
            "description": "A column maps a row field to a heading, formatter, alignment, width, sort behavior, and badge renderer. This showcase presents SaaS financial metrics, currency formatting, seat counts, and status badges.",
            "how_it_works": "Rows stay host-owned. GridViewColumn declares how the renderer exposes each field (currency, number, date, badge); the host chooses the query and the serialized row shape.",
            "python_contract": "GridViewColumn(id=\"mrr\", label=\"MRR\", field=\"mrr\", type=\"currency\", align=\"right\")\nGridViewColumn(id=\"health\", label=\"Health\", field=\"health\", renderer=\"badge\")",
            "spec": spec,
            "rows": rows,
        }

    # 4. Column Filters: Set & Text Filters in AG Grid
    if slug == "column-filters":
        ag_spec, ag_rows = load_ag_grid_page(request)
        return {
            "group": "Tables",
            "title": "Column search & Set filters",
            "description": "Column headers can expose a normal text search or a selectable set of values. The AG Grid Region header demonstrates the set variant; a normal filter accepts a text expression.",
            "how_it_works": "The spec selects the filter kind per column. The host receives the resulting model and translates it to SQL, an API query, or an in-memory predicate.",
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
            "group": "Tables",
            "title": "Pagination",
            "description": "The footer exposes page sizes and page navigation. This example demonstrates server-side slicing for an enterprise audit trail.",
            "how_it_works": "The host reads page and page_size, slices rows, then returns the same validated spec with fresh pagination metadata.",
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
                GridViewTable(
                    id="patient_registry_table",
                    title="Clinical Trials Cohort — Click the Gear icon (⚙️) to customize columns",
                    backend="simple",
                    columns=(
                        GridViewColumn(id="patient_id", label="Patient ID", field="patient_id", pinned="left"),
                        GridViewColumn(id="site", label="Hospital Site", field="site"),
                        GridViewColumn(id="arm", label="Trial Arm", field="arm"),
                        GridViewColumn(id="age", label="Age", field="age", type="number", align="right"),
                        GridViewColumn(id="gender", label="Gender", field="gender"),
                        GridViewColumn(id="biomarker_level", label="Biomarker (ng/mL)", field="biomarker_level", type="number", align="right"),
                        GridViewColumn(id="status", label="Trial Status", field="status", renderer="badge"),
                        GridViewColumn(id="adverse_event", label="Adverse Events", field="adverse_event"),
                    ),
                    settings=GridViewTableSettings(columns=True, order=True, visibility=True, pinning=True),
                    striped=True,
                ),
            ),
            layout=GridViewLayout(root=GridViewArea(id="root", blocks=("patient_registry_table",))),
        )
        assert validate_spec(spec).ok
        return {
            "group": "Tables",
            "title": "Column settings",
            "description": "The gear opens a portaled modal for visibility, pinning, ordering, and presets. Columns can be hidden, moved, and pinned left/right.",
            "how_it_works": "Session layout state lives in localStorage. A host can opt into durable named presets through its preference backend.",
            "python_contract": "GridViewTableSettings(columns=True, order=True, visibility=True, pinning=True)",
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
                    settings=GridViewTableSettings(columns=True, order=True),
                    striped=True,
                ),
            ),
            layout=GridViewLayout(root=GridViewArea(id="root", blocks=("fleet_toolbar", "fleet_table"))),
        )
        assert validate_spec(spec).ok

        controls_reference = (
            {
                "icon_html": '<svg width="20" height="20" class="control-ref-svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="8"></circle><line x1="21" y1="21" x2="16.65" y2="16.65"></line></svg>',
                "title": "Smart Search Input",
                "tag": 'GridViewSearch(mode="smart")',
                "description": "Рядок пошуку, що підтримує як звичайні терміни, так і структуровані фільтри (наприклад: cpu:>40, env:Production, status:degraded).",
                "action": "Миттєва клієнтська або серверна фільтрація таблиці без перезавантаження сторінки.",
                "spec_snippet": 'GridViewSearch(bind="fleet_table", mode="smart", backend="client", saved=True)',
            },
            {
                "icon_html": '<svg width="20" height="20" class="control-ref-svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"></circle><line x1="12" y1="16" x2="12" y2="12"></line><line x1="12" y1="8" x2="12.01" y2="8"></line></svg>',
                "title": "Search Syntax Help (ℹ️)",
                "tag": "Search Guide Modal",
                "description": "Кнопка виклику довідника з підказками синтаксису пошуку (оператори порівняння, точний збіг, логічні зв'язки).",
                "action": "Відкриває спливаюче вікно з доступними полями та синтаксисом запитів.",
                "spec_snippet": 'Автоматично додається при mode="smart"',
            },
            {
                "icon_html": '<svg width="20" height="20" class="control-ref-svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M19 21l-7-5-7 5V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2z"></path></svg>',
                "title": "Bookmark Search (🔖)",
                "tag": "saved=True",
                "description": "Швидке збереження поточного активного пошукового виразу та фільтрів у закладки користувача.",
                "action": "Запитує назву пресету та зберігає його у localStorage браузера або через бекенд преференцій.",
                "spec_snippet": 'GridViewSearch(saved=True)',
            },
            {
                "icon_html": '<svg width="20" height="20" class="control-ref-svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"></path></svg>',
                "title": "Saved Searches Menu (📁)",
                "tag": "Presets Drawer",
                "description": "Випадаюче меню зі списком усіх збережених фільтрів та іменованих вибірок.",
                "action": "Відкриває список збережених запитів; клік миттєво підставляє запит та оновлює таблицю.",
                "spec_snippet": 'GridViewSearch(saved=True)',
            },
            {
                "icon_html": '<svg width="20" height="20" class="control-ref-svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"></path><polyline points="14 2 14 8 20 8"></polyline><line x1="16" y1="13" x2="8" y2="13"></line><line x1="16" y1="17" x2="8" y2="17"></line></svg>',
                "title": "PDF Export Action (📄)",
                "tag": 'format="pdf"',
                "description": "Дія формування високоякісного PDF-документу з поточним зрізом даних, фільтрами та сортуванням.",
                "action": "Викликає серверний білдер експорту та передає згенерований PDF на завантаження.",
                "spec_snippet": 'GridViewExportAction(id="pdf", format="pdf", target="fleet_table", label="PDF Fleet Report")',
            },
            {
                "icon_html": '<svg width="20" height="20" class="control-ref-svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"></path><polyline points="14 2 14 8 20 8"></polyline><line x1="8" y1="13" x2="16" y2="17"></line><line x1="16" y1="13" x2="8" y2="17"></line></svg>',
                "title": "Excel (XLSX) Export Action (📊)",
                "tag": 'format="xlsx"',
                "description": "Дія вивантаження структурованої таблиці Excel з форматованими числами, статусами та сумами.",
                "action": "Формує файл .xlsx з урахуванням видимих колонок та активного пошуку.",
                "spec_snippet": 'GridViewExportAction(id="xlsx", format="xlsx", target="fleet_table", label="Excel Export")',
            },
            {
                "icon_html": '<svg width="20" height="20" class="control-ref-svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="3"></circle><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1 0 2.83 2 2 0 0 1-2.83 0l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-2 2 2 2 0 0 1-2-2v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83 0 2 2 0 0 1 0-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1-2-2 2 2 0 0 1 2-2h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 0-2.83 2 2 0 0 1 2.83 0l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 2-2 2 2 0 0 1 2 2v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 0 2 2 0 0 1 0 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 2 2 2 2 0 0 1-2 2h-.09a1.65 1.65 0 0 0-1.51 1z"></path></svg>',
                "title": "Column Settings Gear (⚙️)",
                "tag": "GridViewTableSettings",
                "description": "Кнопка відкриття модального вікна для кастомізації колонок (порядок drag-and-drop, видимість, закріплення).",
                "action": "Відкриває налаштування колонок, синхронізуючи користувацький вибір з localStorage.",
                "spec_snippet": 'GridViewTableSettings(columns=True, order=True)',
            },
        )

        return {
            "group": "Toolbar",
            "title": "Toolbar & Actions",
            "description": "Єдина операційна панель управління таблицею: Smart Search, закладки, довідник синтаксису, збережені пресети, експорт у PDF/Excel та налаштування колонок.",
            "how_it_works": "GridViewToolbar прив'язує кожен елемент керування до цільової таблиці за ID. Усі кнопки, іконки та поля вводу оголошуються декларативно у специфікації.",
            "python_contract": "GridViewToolbar(\n    id=\"fleet_toolbar\",\n    search=GridViewSearch(bind=\"fleet_table\", mode=\"smart\", saved=True),\n    actions=\"fleet_actions\",\n    target=\"fleet_table\",\n)\nGridViewActions(\n    id=\"fleet_actions\",\n    items=(\n        GridViewExportAction(id=\"pdf\", format=\"pdf\", target=\"fleet_table\"),\n        GridViewExportAction(id=\"xlsx\", format=\"xlsx\", target=\"fleet_table\"),\n    ),\n)",
            "spec": spec,
            "rows": rows,
            "controls_reference": controls_reference,
        }

    # 13. Filters: Faceted Filtering Lab
    if slug == "filters":
        filters_page = load_filter_lab_page(request)
        return {
            "group": "Filtering",
            "title": "Filters",
            "description": "Single select closes immediately. Multiselect batches quick checkbox choices for 350 ms, then updates the server/faceted result and reopens the menu after an HTMX swap.",
            "how_it_works": "The host owns filter parsing and facets; the spec describes options, scope, target, and current selection.",
            "python_contract": "GridViewFilters(id=\"sales_filters\", schema=(GridViewFilter(type=\"multiselect\", ...),), target=\"sales_table\")",
            "spec": filters_page.spec,
            "rows": filters_page.rows,
        }

    # 14. KPI Cards: Executive Financial Metrics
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
            "group": "Analytics",
            "title": "KPI and cards",
            "description": "KPI values aggregate the current host row slice; cards summarize important operational states.",
            "how_it_works": "The host supplies rows and aggregate inputs. The spec declares label, aggregate, formatting, tone, and placement.",
            "python_contract": "GridViewKpi(items=(KpiSpec(label=\"Revenue\", aggregate=\"sum\", column_key=\"amount\", format=\"currency\"),))",
            "spec": spec,
            "rows": get_saas_accounts()[:6],
        }

    # 15. Charts: ECharts Visualization
    if slug == "charts":
        dashboard = load_dashboard_page(request)
        return {
            "group": "Analytics",
            "title": "Charts",
            "description": "Charts receive host-computed datasets and render after their scope exists. The example includes bar, line, and donut variants in the dashboard.",
            "how_it_works": "The host shapes chart points; the spec declares type, axes, series, and layout.",
            "python_contract": "GridViewCharts(charts=(GridViewChart(id=\"trend\", type=\"line\", x=\"date\", y=(\"amount\",), data=points),))",
            "spec": dashboard.spec,
            "rows": dashboard.rows,
        }

    # 16. Layout: Tabs & Asymmetric Split
    if slug == "layout":
        composition_spec = build_composition_spec()
        return {
            "group": "Layout",
            "title": "Tabs and layout areas",
            "description": "One layout spec declares isolated KPI, chart, table, and asymmetric split panes. Tabs activate a declared area; they do not navigate to a new host page.",
            "how_it_works": "The host owns data and explanatory copy. The spec owns block placement, active tab state, areas, and surfaces.",
            "python_contract": "GridViewLayout(root=GridViewArea(id=\"root\", areas=(GridViewArea(id=\"composition_tables_area\", blocks=(\"composition_orders\",)),)))",
            "spec": composition_spec,
            "rows": get_sales(),
        }

    # 17. Inline Edit: Workflows
    if slug == "inline-edit":
        workflow_spec, workflow_rows = load_workflow_page()
        return {
            "group": "Workflows",
            "title": "Inline editing",
            "description": "Edit status exposes a real POST JSON boundary and returns an explicit success/error result. Sample data resets on refresh.",
            "how_it_works": "The host validates the edit endpoint and permissions. The spec declares editable fields, editor options, and commit endpoint.",
            "python_contract": "GridViewTableEdit(mode=\"row\", commit_endpoint=\"/workflows/edit/{id}/\", confirm=True)",
            "spec": workflow_spec,
            "rows": workflow_rows,
        }

    return None
