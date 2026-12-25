# Chat visualizer

How a chat application turns SQL (or other tabular) results into an interactive grid in the browser.

The host application owns routing, prompts, graph wiring, and the message envelope. This package
provides spec validation, HTML rendering, and the browser runtime.

## Flow

```
User question
  → Host: run query, build spec in Python
  → Host: validate_spec, then render_grid_view_spec(spec, rows, host=…)
  → SSE or JSON: { "type": "grid_view_html", "html": … }
                 or { "type": "grid_view_spec", "spec": …, "rows": … }
  → Browser: insert the HTML, then GridView.boot(element)
```

**Rule:** row data and KPI numbers always come from the query result in Python. The LLM must not
emit numeric KPI values or row arrays in the layout JSON.

## Recommended: planner-driven presenter

Use a graph with planning, SQL execution, and verification — not a separate “layout LLM” unless you
need model-chosen charts.

1. **Planner** returns SQL and presentation hints only.  
2. **SQL step** produces `columns` and `rows`.  
3. **Verifier** checks the result (optional loop).

### Planner output

```json
{
  "sql": "SELECT name AS customer_name, COUNT(*) AS total_orders FROM …",
  "purpose": "Customers with the most orders",
  "format": "table"
}
```

| `format` | Typical blocks |
|----------|----------------|
| `table` | title, KPIs, table |
| `report` | title, KPIs, chart, table |
| `chart` | title, KPIs, chart, table |
| `answer` | title, KPIs |

Do **not** put in planner output: `rows`, KPI values, a full grid spec, or `echarts_option`.

### Python presenter

```python
from collections.abc import Mapping, Sequence

from grid_view_spec import GridViewSpec, spec_to_wire, validate_spec
from grid_view_spec.types import (
    GridViewArea,
    GridViewColumn,
    GridViewLayout,
    GridViewTable,
)


def present_grid(purpose: str, columns: Sequence[str], rows: Sequence[Mapping[str, object]]):
    spec = GridViewSpec(
        id="analytics",
        blocks=(
            GridViewTable(
                id="result_table",
                backend="simple",
                columns=tuple(
                    GridViewColumn(id=c, label=c.replace("_", " ").title(), field=c)
                    for c in columns
                ),
            ),
        ),
        layout=GridViewLayout(root=GridViewArea(id="root", blocks=("result_table",))),
    )
    result = validate_spec(spec)
    if not result.ok:
        raise ValueError([d.message for d in result.diagnostics])
    return {
        "type": "grid_view_spec",
        "title": purpose,
        "spec": spec_to_wire(spec),
        "rows": list(rows),
    }
```

The sample covers `format: "table"`. For the other formats add `GridViewKpi` and `GridViewCharts`
blocks to `blocks` and to the layout area. `KpiSpec(aggregate=…, column_key=…)` and `GridViewChart`
compute their values from `rows`.

The browser runtime does not build a page from spec JSON. Render the spec on the server with
`{% render_grid_view_spec spec rows %}` or `render_grid_view_spec(spec, rows, host=…)` and send the HTML.
The wire form is for storage and for a later render: `spec_from_wire` turns it back into a spec.

## Frontend

```javascript
wrap.innerHTML = message.html;
GridView.boot(wrap);
```

HTMX swaps boot by themselves. Load the bundles on the chat page before the first message:

```django
{% grid_view_spec_assets part='css' force_ag_grid=True %}
{% grid_view_spec_assets part='js' force_core=True force_charts=True force_ag_grid=True %}
```

Drop `force_ag_grid` when answers use `backend="simple"` tables only.

### KPI and chart artifact

`GridView.init({ root, artifact })` fills containers that already exist under `root`:

| `artifact` key | Target |
|----------------|--------|
| `kpis`, `layout.kpiColumns` | `[data-cm-kpi-root]` |
| `charts`, `rows` | `[data-cm-chart-id="<chart id>"]`, one per chart |

It creates no table and no containers. Use it only when the chat page has its own KPI and chart markup.

## Optional visualizer LLM

A second LLM node may emit layout JSON **without rows or numbers**:

```json
{
  "view": {
    "grid_id": "analytics-result",
    "columns": [{ "key": "customer_name", "label": "Customer" }],
    "layout": { "blocks": ["title", "kpis", "table"] }
  }
}
```

This shape is a host convention; the package has no parser for it. The host presenter maps it onto a
`GridViewSpec`, so aggregates come from the SQL rows, not the model. When the model emits
`GridViewSpec` wire directly, decode it with `spec_from_wire`, which validates it.

## Choosing an approach

| Approach | LLM emits | Python builds |
|----------|-----------|---------------|
| Planner + presenter (recommended) | `sql`, `purpose`, `format` | `GridViewSpec` blocks + layout |
| Visualizer LLM | `{ "view": … }` structure only | Spec via host presenter |

## Related

- [GridViewSpec contract](../spec/index.md)  
- [MCP server](mcp-server.md) — validate specs in the IDE
