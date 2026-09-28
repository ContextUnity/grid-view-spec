"""Small validated specs reused by non-table showcase pages."""

from __future__ import annotations

from grid_view_spec import GridViewSpec, validate_spec
from grid_view_spec.types.content import (
    GridViewCard,
    GridViewCards,
    GridViewChart,
    GridViewCharts,
    GridViewContent,
    GridViewKpi,
    GridViewTab,
    GridViewTabs,
    GridViewTemplate,
    KpiSpec,
)
from grid_view_spec.types.layout import GridViewArea, GridViewLayout, GridViewStyle
from grid_view_spec.types.table_v2 import GridViewColumn, GridViewTable


def build_composition_spec() -> GridViewSpec:
    spec = GridViewSpec(
        id="composition",
        blocks=(
            GridViewContent(
                id="composition_callout",
                role="callout",
                tone="info",
                body="Switch tabs to inspect different layout compositions: KPI, charts, two tables, and an asymmetric split. Each pane is declared in this one spec.",
            ),
            GridViewTabs(
                id="composition_tabs",
                tabs=(
                    GridViewTab(id="kpi", label="KPI", area="composition_kpi_area", active=True),
                    GridViewTab(id="charts", label="Charts", area="composition_charts_area"),
                    GridViewTab(id="tables", label="Tables", area="composition_tables_area"),
                    GridViewTab(id="mixed", label="Mixed layout", area="composition_mixed_area"),
                ),
            ),
            GridViewKpi(id="composition_kpi", presentation="cards", items=(
                KpiSpec(label="Revenue", column_key="amount", aggregate="sum", format="currency"),
                KpiSpec(label="Orders", column_key="id", aggregate="count", format="number"),
                KpiSpec(label="Units", column_key="qty", aggregate="sum", format="number"),
            )),
            GridViewCharts(id="composition_charts", presentation="grid", charts=(
                GridViewChart(id="composition_line", type="line", title="Order value", x="date", y=("amount",), data=(
                    {"date": "2026-06-10", "amount": 267}, {"date": "2026-06-15", "amount": 280}, {"date": "2026-06-20", "amount": 360},
                )),
                GridViewChart(id="composition_donut", type="donut", title="Order mix", x="status", y=("qty",), data=(
                    {"status": "Shipped", "qty": 7}, {"status": "Pending", "qty": 3},
                )),
            )),
            GridViewTable(id="composition_orders", title="Recent orders", backend="simple", striped=True, rows=(
                {"order": "#1042", "region": "West", "amount": 360}, {"order": "#1043", "region": "East", "amount": 248},
            ), columns=(
                GridViewColumn(id="order", label="Order", field="order"), GridViewColumn(id="region", label="Region", field="region"), GridViewColumn(id="amount", label="Amount", field="amount", type="currency", align="right"),
            )),
            GridViewTable(id="composition_products", title="Stock watch", backend="simple", striped=True, rows=(
                {"product": "Mouse", "stock": 45}, {"product": "Keyboard", "stock": 0}, {"product": "Monitor", "stock": 7},
            ), columns=(
                GridViewColumn(id="product", label="Product", field="product"), GridViewColumn(id="stock", label="Stock", field="stock", type="number", align="right"),
            )),
            GridViewContent(
                id="composition_primary_block",
                role="callout",
                tone="info",
                body="Primary area: a wide operational table gives the user room to scan records.",
            ),
            GridViewContent(
                id="composition_secondary_block",
                role="callout",
                tone="warning",
                body="Secondary area: a narrower status block sits beside it. The host owns data; the layout declares placement.",
            ),
        ),
        layout=GridViewLayout(
            root=GridViewArea(
                id="root",
                blocks=("composition_callout", "composition_tabs"),
                areas=(
                    GridViewArea(id="composition_kpi_area", blocks=("composition_kpi",)),
                    GridViewArea(id="composition_charts_area", blocks=("composition_charts",)),
                    GridViewArea(id="composition_tables_area", blocks=("composition_orders", "composition_products")),
                    GridViewArea(id="composition_mixed_area", type="split", areas=(
                        GridViewArea(id="composition_primary_area", blocks=("composition_primary_block", "composition_orders"), style=GridViewStyle(width="full", surface="card")),
                        GridViewArea(id="composition_secondary_area", blocks=("composition_secondary_block", "composition_products"), style=GridViewStyle(width="content", surface="panel")),
                    )),
                ),
            )
        ),
    )
    result = validate_spec(spec)
    assert result.ok, [item.message for item in result.diagnostics]
    return spec


def _build_static_page_spec(
    *,
    spec_id: str,
    callout: str,
    cards: tuple[GridViewCard, ...],
) -> GridViewSpec:
    """Build a real, self-contained spec for a host-shell page."""
    spec = GridViewSpec(
        id=spec_id,
        blocks=(
            GridViewContent(
                id=f"{spec_id}_callout",
                role="callout",
                tone="info",
                body=callout,
            ),
            GridViewCards(id=f"{spec_id}_cards", cards=cards),
        ),
        layout=GridViewLayout(
            root=GridViewArea(
                id="root",
                blocks=(f"{spec_id}_callout", f"{spec_id}_cards"),
            )
        ),
    )
    result = validate_spec(spec)
    assert result.ok, [item.message for item in result.diagnostics]
    return spec


def _build_document_page_spec(*, spec_id: str, callout: str, html: str) -> GridViewSpec:
    """Declare a documentation page as a spec-owned raw template block."""
    spec = GridViewSpec(
        id=spec_id,
        blocks=(
            GridViewContent(
                id=f"{spec_id}_callout",
                role="callout",
                tone="info",
                body=callout,
            ),
            GridViewTemplate(
                id=f"{spec_id}_guide",
                mode="raw",
                html=html,
            ),
        ),
        layout=GridViewLayout(
            root=GridViewArea(
                id="root",
                blocks=(f"{spec_id}_callout", f"{spec_id}_guide"),
            )
        ),
    )
    result = validate_spec(spec)
    assert result.ok, [item.message for item in result.diagnostics]
    return spec


def build_home_spec() -> GridViewSpec:
    return _build_static_page_spec(
        spec_id="home",
        callout="GridViewSpec is a typed Python contract for structure. This Django host owns data, permissions, routes, and files; GridViewSpec validates, renders, and boots the interface.",
        cards=(
            GridViewCard(id="elements", title="Elements", subtitle="Tables, columns, toolbar controls, filters, charts, layouts, and editing — explained one by one.", value="Explore", href="/elements/tables/"),
            GridViewCard(id="example", title="Example dashboard", subtitle="A complete analytical composition: KPI, charts, tables, filters, and current-slice exports.", value="Open", href="/example/"),
            GridViewCard(id="schema", title="Schema", subtitle="Wire JSON becomes a validated spec, then a live interface. Inspect every stage.", value="Open", href="/schema/"),
            GridViewCard(id="install", title="Install & integration", subtitle="PyPI installation and concrete Django or Starlette host setup.", value="Read", href="/install/"),
        ),
    )


def build_integration_spec() -> GridViewSpec:
    return _build_document_page_spec(
        spec_id="integration",
        callout="Django connection checklist: the host owns requests, loaders, and fragment responses; GridViewSpec validates and renders structure, then boots each scope.",
        html="""
<article class="demo-docs">
  <section><p class="eyebrow">Django lifecycle</p><h2>Register the Django app</h2><p>Register the backend once, mount its package URLs, and keep generated assets in the host shell. Page loaders read request values and return a validated spec plus host-owned rows.</p>
  <pre class="code-block"># settings.py
INSTALLED_APPS += ["grid_view_spec.backends.django"]

# urls.py
path("grid/", include("grid_view_spec.backends.django.urls"))</pre></section>
  <section><p class="eyebrow">Assets and HTMX</p><h2>Load assets once in the base template</h2><p>CSS belongs in <code>&lt;head&gt;</code>; the core runtime belongs before <code>&lt;/body&gt;</code>. Provide HTMX for fragment UX: when it swaps a bounded fragment, the runtime receives <code>htmx:afterSwap</code> and initializes only the new scope. Without HTMX, controls use ordinary navigation.</p>
  <pre class="code-block">{% load grid_view_spec %}
{% grid_view_spec_assets part="css" %}
{% grid_view_spec_assets part="js" force_core=True %}</pre></section>
  <section><p class="eyebrow">Request-aware exports</p><h2>Keep loaders request-aware</h2><p>Return a bounded fragment for HTMX filters. Pass <code>ctx.request</code> into the same loader used by the page so PDF and XLSX align with the user’s current search, filters, sorting, and selected columns.</p>
  <pre class="code-block">def export_job(ctx):
    page = load_dashboard_page(ctx.request)
    return page.spec, page.rows</pre></section>
</article>
""",
    )


def build_install_spec() -> GridViewSpec:
    return _build_document_page_spec(
        spec_id="install",
        callout="GridViewSpec is installed into your host application. Your application keeps ownership of authentication, queries, permissions, persistence, and file delivery; the package validates, renders, and boots the declared interface.",
        html="""
<article class="demo-docs">
  <section><p class="eyebrow">PyPI Package &amp; Extras</p><h2>Install GridViewSpec from PyPI</h2><p>GridViewSpec is published as a standard Python package on PyPI. Install the core specification engine or choose modular extras tailored to your runtime architecture:</p><pre class="code-block"># 1. Django application (template tags, routes, assets &amp; UI runtime)
pip install "grid-view-spec[django]"

# 2. Model Context Protocol (MCP) server for AI coding assistants
pip install "grid-view-spec[mcp]"

# 3. Starlette or FastAPI ASGI integration
pip install "grid-view-spec[starlette]"

# 4. Complete bundle (all backends, MCP server, PDF &amp; XLSX exporters)
pip install "grid-view-spec[all]"</pre><p>The published package, release history, and hashes are on <a href="https://pypi.org/project/grid-view-spec/" target="_blank" rel="noreferrer">PyPI</a>. Source, examples, issue tracker, and full documentation live in the <a href="https://github.com/alpiua/grid-view-spec" target="_blank" rel="noreferrer">GitHub repository</a>.</p></section>
  <section><p class="eyebrow">Django · one-time setup</p><h2>Register the backend and load its assets once</h2><p>Add the Django backend to the application that renders the page, migrate its optional preference storage, and mount the package URLs when you use its preference or export routes. CSS belongs in the document head; the core runtime belongs once at the end of the body. It automatically boots the page scope and any HTMX fragment swapped later.</p><pre class="code-block"># settings.py
INSTALLED_APPS += ["grid_view_spec.backends.django"]

# urls.py
path("grid/", include("grid_view_spec.backends.django.urls"))

# terminal
python manage.py migrate grid_view_spec_django

{# base.html #}
{% load grid_view_spec %}
{% grid_view_spec_assets part='css' %}
{% grid_view_spec_assets part='js' force_core=True %}</pre></section>
  <section><p class="eyebrow">Django · first page</p><h2>Build the data in the host, declare the interface in the spec</h2><p>The view is still an ordinary Django view. It applies tenancy and permissions, queries its own models, serializes just the rows needed by the page, validates the spec at the rendering boundary, and passes both values to the template.</p><pre class="code-block">def orders_list(request):
    rows = load_authorized_orders(request.user)
    spec = build_orders_spec()
    result = validate_spec(spec)
    assert result.ok, [item.message for item in result.diagnostics]
    return render(request, "orders.html", {"spec": spec, "rows": rows})

{# orders.html #}
{% load grid_view_spec %}
{% render_grid_view_spec spec rows %}</pre><p>Do not put database access, authorization, or business rules into GridViewSpec. The spec describes table columns, toolbars, filters, layout, charts, actions, and their IDs; Django remains the owner of data and policy.</p></section>
  <section><p class="eyebrow">Starlette / FastAPI</p><h2>Mount a page route and static assets</h2><p>The ASGI integration renders the same validated spec and host-owned rows. Mount static assets once. Your route still owns authentication, data loading, durable preferences, and any PDF/XLSX response endpoint.</p><pre class="code-block">from starlette.routing import Route
from grid_view_spec.backends.starlette.routes import page_route
from grid_view_spec.backends.starlette.static import grid_static_mount

Route("/orders", page_route(spec, rows))
grid_static_mount()</pre></section>
  <section><p class="eyebrow">Filtering, HTMX, and exports</p><h2>Reuse one request-aware loader</h2><p>For a server-backed toolbar or filter, read the values in the host loader and return a bounded fragment when the request is from HTMX. The package listens for <code>htmx:afterSwap</code> and initializes that fragment. Use the same loader for exports so a downloaded PDF or XLSX represents the active search, filters, sorting, and visible columns.</p><pre class="code-block">def export_job(ctx):
    page = load_dashboard_page(ctx.request)
    return page.spec, page.rows</pre></section>
  <section><p class="eyebrow">Where to go next</p><h2>Start small, then compose</h2><p>Open <a href="/elements/tables/">Elements</a> for the live contracts behind tables, columns, toolbar controls, filters, charts, and layout. Open the <a href="/example/">Example dashboard</a> to see those blocks composed together, or <a href="/schema/">Schema</a> to see an external JSON payload decoded, validated, and rendered.</p></section>
</article>
""",
    )
