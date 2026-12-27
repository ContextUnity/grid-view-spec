---
name: grid-view-spec-docs
description: grid-view-spec — declarative GridViewSpec pages, tables, AG-Grid, KPI, ECharts, export. Use for integration or render-contract changes; load the optional LLM bundle only when deep doc detail is needed.
---

# grid-view-spec — agent skill

Brief for coding agents working with **grid-view-spec** (PyPI `grid-view-spec`, module `grid_view_spec`).

**Docs site:** https://gridviewspec.contextunity.com/

---

## What this is

Framework-agnostic **GridViewSpec** renderer with optional Django backend: declarative pages (blocks + layout), Simple Table, AG-Grid infinite datasource, KPI, ECharts, PDF/XLSX export. **Rows** come from SQL/ORM in Python; specs describe **structure only**.

**Host contract (canonical):** [docs/integration/host-contract.md](../../../docs/integration/host-contract.md) — `GridViewHost`, prefs, export. MCP: `gridview_catalog` → `host_backends`, `host_protocol`, `http_routes`.

---

## When to use which mode

| Need | Use | Docs |
|------|-----|------|
| List + sort/search/export, no SPA | `GridViewTable(backend="simple")` | https://gridviewspec.contextunity.com/docs/tables/simple-table/ |
| Large/infinite grid, saved searches | `GridViewTable(backend="ag_grid")` + `GridPreference` | https://gridviewspec.contextunity.com/docs/tables/ag-grid/ |
| KPI + charts + table, one spec | `GridViewSpec` blocks + layout | https://gridviewspec.contextunity.com/docs/spec/ |
| Host app typing | `grid_view_spec.types` | https://gridviewspec.contextunity.com/docs/reference/python-types/ |
| MCP authoring | `grid-view-spec-mcp` skill + `gridview_validate` | https://gridviewspec.contextunity.com/docs/tools/mcp-server/ |

---

## Connect (Django host, minimal)

```bash
pip install "grid-view-spec[django]"
```

```python
INSTALLED_APPS += ["grid_view_spec.backends.django"]
GRID_VIEW_SPEC_GUARD = "myapp.access.grid_guard"  # opens export, lazy, and filter values
```

```python
urlpatterns = [
    path("", include("grid_view_spec.backends.django.urls")),  # names grid_view_spec:*
]
```

```django
{% load grid_view_spec %}
{% grid_view_spec_assets part='css' %}
{% render_grid_view_spec page.spec page.rows %}
{% grid_view_spec_assets part='js' force_core=True %}
```

For AG-Grid supplement after HTMX swap: `{% grid_view_spec_assets part='ag_grid' %}`.

https://gridviewspec.contextunity.com/docs/getting-started/quickstart/

---

## Host wiring invariants

1. **`GridViewHost`** supplies translate, url_for, prefs, filters — never embedded in spec JSON.
2. **Prefs:** `migrate grid_view_spec_django`; URL name `grid_view_spec:grid_prefs`.
3. **Export:** register builders in host `AppConfig.ready()`; `GRID_VIEW_SPEC_GUARD` decides who can export.
4. **Assets:** `{% grid_view_spec_assets %}` once per page (CSS + JS).
5. KPI/chart values only from Python `rows`, not from layout JSON.
6. AG Grid ships as a vendored static file; `GRID_VIEW_SPEC_AG_GRID_CDN_URL` overrides it. Use `part='ag_grid'` for a partial that brings an AG Grid table after the main JS ran.

---

## Python entry points

```python
from grid_view_spec.types import GridViewSpec, RowDict
from grid_view_spec.render import render_grid_view_spec
from grid_view_spec.backends.django.models import GridPreference
```

**Typing reference:** https://gridviewspec.contextunity.com/docs/reference/python-types/

Tags / JS: https://gridviewspec.contextunity.com/docs/reference/template-tags/ · https://gridviewspec.contextunity.com/docs/reference/javascript/

---

## Full LLM bundle (optional)

- Repo: `docs/llm/grid-view-spec-llm-context.md`
- Regenerate: `uv run python scripts/build_llm_context.py`

Load only when section links above are insufficient.
