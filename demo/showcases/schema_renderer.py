"""A live page rendered from a JSON wire schema rather than Python block constructors."""

from __future__ import annotations

import json
from dataclasses import dataclass

from grid_view_spec import GridViewSpec, spec_from_wire, spec_to_wire, validate_spec

SCHEMA_WIRE: dict[str, object] = {
    "id": "schema_renderer",
    "meta": {
        "title": "Schema renderer",
        "description": "Two live views decoded from one JSON contract.",
    },
    "blocks": [
        {
            "id": "schema_header",
            "type": "header",
            "title": "Revenue operations",
            "subtitle": "A complete interactive screen assembled directly from this wire JSON.",
        },
        {
            "id": "schema_toolbar",
            "type": "toolbar",
            "target": "schema_table",
            "filters": "schema_filters",
            "actions": "schema_actions",
            "clear_all": True,
            "search": {"param": "q", "backend": "client", "bind": "schema_table", "saved": False},
        },
        {
            "id": "schema_actions",
            "type": "actions",
            "items": [
                {
                    "id": "schema_pdf",
                    "type": "export",
                    "label": "PDF",
                    "format": "pdf",
                    "target": "schema_table",
                    "params": {"builder": "schema_renderer"},
                },
                {
                    "id": "schema_xlsx",
                    "type": "export",
                    "label": "XLSX",
                    "format": "xlsx",
                    "target": "schema_table",
                    "params": {"builder": "schema_renderer"},
                },
            ],
        },
        {
            "id": "schema_tabs",
            "type": "tabs",
            "tabs": [
                {"id": "visual", "label": "Chart + chips", "area": "schema_visual", "active": True},
                {"id": "table", "label": "Table", "area": "schema_table_area"},
            ],
        },
        {
            "id": "schema_visual_source",
            "type": "content",
            "role": "callout",
            "tone": "info",
            "body": "Loaded from schema_chart.charts[0].data and schema_status_chips.groups[0].items in this JSON response.",
        },
        {
            "id": "schema_chart",
            "type": "charts",
            "charts": [
                {
                    "id": "revenue_by_channel",
                    "type": "bar",
                    "title": "Revenue by channel",
                    "x": "channel",
                    "y": ["revenue"],
                    "data": [
                        {"channel": "Direct", "revenue": 12600},
                        {"channel": "Partners", "revenue": 8400},
                        {"channel": "Marketplace", "revenue": 6100},
                    ],
                }
            ],
        },
        {
            "id": "schema_status_chips",
            "type": "card_groups",
            "groups": [
                {"id": "signals", "title": "Live signals", "count": 3, "items": ["Validated", "Interactive", "Export-ready"]}
            ],
        },
        {
            "id": "schema_table_source",
            "type": "content",
            "role": "callout",
            "tone": "info",
            "body": "Loaded from schema_table.rows in this JSON response; the table renderer binds each row to its declared columns.",
        },
        {
            "id": "schema_table",
            "type": "table",
            "backend": "simple",
            "striped": True,
            "settings": {"columns": True, "order": True},
            "columns": [
                {"id": "channel", "label": "Channel", "field": "channel"},
                {"id": "owner", "label": "Owner", "field": "owner"},
                {"id": "revenue", "label": "Revenue", "field": "revenue", "type": "currency", "align": "right"},
                {
                    "id": "state",
                    "label": "State",
                    "field": "state",
                    "renderer": "badge",
                    "extra": {"badges": {"Ready": "badge-success", "Review": "badge-warning", "Paused": "badge-muted"}},
                },
            ],
            "rows": [
                {"channel": "Direct", "owner": "Mina", "revenue": 12600, "state": "Ready"},
                {"channel": "Partners", "owner": "Omar", "revenue": 8400, "state": "Review"},
                {"channel": "Marketplace", "owner": "Theo", "revenue": 6100, "state": "Paused"},
            ],
        },
        {
            "id": "schema_filters",
            "type": "filters",
            "target": "schema_table",
            "navigate_on_change": False,
            "schema": [
                {
                    "id": "schema_state_filter",
                    "label": "State",
                    "param": "state",
                    "type": "select",
                    "scope": "client",
                    "options": [
                        {"value": "Ready", "label": "Ready"},
                        {"value": "Review", "label": "Review"},
                        {"value": "Paused", "label": "Paused"},
                    ],
                },
                {
                    "id": "schema_channel_filter",
                    "label": "Channel",
                    "param": "channel",
                    "type": "multiselect",
                    "scope": "client",
                    "options": [
                        {"value": "Direct", "label": "Direct"},
                        {"value": "Partners", "label": "Partners"},
                        {"value": "Marketplace", "label": "Marketplace"},
                    ],
                },
            ],
            "state": {"values": {}},
        },
    ],
    "layout": {
        "root": {
            "id": "root",
            "blocks": ["schema_header", "schema_tabs"],
            "areas": [
                {"id": "schema_visual", "blocks": ["schema_visual_source", "schema_chart", "schema_status_chips"]},
                {"id": "schema_table_area", "blocks": ["schema_table_source", "schema_toolbar", "schema_table"]},
            ],
        }
    },
}


@dataclass(frozen=True, slots=True)
class SchemaRendererPage:
    spec: GridViewSpec
    wire_json: str
    full_spec_json: str
    data_sources: tuple[dict[str, str], ...]


def load_schema_renderer_page() -> SchemaRendererPage:
    """Decode, normalize, validate, and return a schema supplied as wire JSON."""
    decoded = spec_from_wire(SCHEMA_WIRE)
    assert decoded.ok and decoded.spec is not None, decoded.diagnostics
    validated = validate_spec(decoded.spec)
    assert validated.ok, validated.diagnostics
    return SchemaRendererPage(
        spec=decoded.spec,
        wire_json=json.dumps(SCHEMA_WIRE, indent=2, sort_keys=True),
        full_spec_json=json.dumps(spec_to_wire(decoded.spec), indent=2, sort_keys=True),
        data_sources=(
            {
                "tab": "Chart + chips",
                "source": "schema_chart.charts[0].data + schema_status_chips.groups[0].items",
                "result": "GridViewCharts binds chart points; card groups render the status chips.",
            },
            {
                "tab": "Table",
                "source": "schema_table.rows + schema_table.columns",
                "result": "The table renderer binds rows to columns, formats currency, and renders state badges.",
            },
        ),
    )
