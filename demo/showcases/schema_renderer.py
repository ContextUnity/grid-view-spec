"""Wire JSON playground: decode a JSON document, validate it, render it.

This is the path a non-Python producer (an agent, a stored report definition)
uses: the document arrives as JSON, never as Python constructors.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field

from grid_view_spec import GridViewSpec, spec_from_wire, validate_spec
from grid_view_spec.types.content import GridViewTemplate
from grid_view_spec.types.result import GridViewDiagnostic, GridViewPolicy
from grid_view_spec.types.table_v2 import GridViewTable

from demo.data import get_orders, get_recent_orders
from demo.showcases.shared import CHART_THEME, STATUS_LABELS, USD, USD_WHOLE

MAX_DOCUMENT_BYTES = 200_000
# Documents on this page come from the visitor: no raw HTML, and template blocks are rejected below.
PLAYGROUND_POLICY = GridViewPolicy(allow_template_file=False, allow_raw_html=False)
_USD_WIRE = {"currency": USD.currency, "locale": USD.locale, "precision": USD.precision}


def build_sample_document() -> dict[str, object]:
    """A small sales summary as plain JSON, filled from the shared sample data."""
    orders = get_orders()
    rows = [
        {key: order[key] for key in ("number", "customer", "region", "amount", "status")}
        for order in get_recent_orders(60)[::6]
    ]
    return {
        "id": "wire_sample",
        "blocks": [
            {
                "id": "totals",
                "type": "kpi",
                "presentation": "cards",
                "items": [
                    {"label": "Revenue", "value": USD_WHOLE.format(sum(order["amount"] for order in orders))},
                    {"label": "Orders", "value": f"{len(orders):,}"},
                ],
            },
            {
                "id": "region_chart",
                "type": "charts",
                "charts": [
                    {
                        "id": "amount_by_region",
                        "type": "bar",
                        "title": "Listed orders by region",
                        # No "data": the chart sums the rows of the table below, per region.
                        "options": {
                            "height": 240,
                            "group_by": "region",
                            "value_key": "amount",
                            "aggregate": "sum",
                            **CHART_THEME,
                        },
                    }
                ],
            },
            {
                "id": "orders_toolbar",
                "type": "toolbar",
                "target": "orders",
                "search": {"bind": "orders", "backend": "client", "saved": False},
            },
            {
                "id": "orders",
                "type": "table",
                "backend": "simple",
                "striped": True,
                "columns": [
                    {"id": "number", "label": "Order", "field": "number"},
                    {"id": "customer", "label": "Customer", "field": "customer"},
                    {"id": "region", "label": "Region", "field": "region"},
                    {
                        "id": "amount",
                        "label": "Amount",
                        "field": "amount",
                        "type": "currency",
                        "align": "right",
                        "currency_formatter": _USD_WIRE,
                    },
                    {
                        "id": "status",
                        "label": "Status",
                        "field": "status",
                        "renderer": "badge",
                        "extra": {"badge_labels": STATUS_LABELS},
                    },
                ],
                "rows": rows,
            },
        ],
        "layout": {
            "root": {
                "id": "root",
                "blocks": ["totals", "region_chart", "orders_toolbar", "orders"],
            }
        },
    }


def sample_json() -> str:
    return json.dumps(build_sample_document(), indent=2, ensure_ascii=False)


def broken_reference_json() -> str:
    """The sample with a layout entry that points at a block that does not exist."""
    document = build_sample_document()
    document["layout"] = {"root": {"id": "root", "blocks": ["totals", "missing_block", "orders"]}}
    return json.dumps(document, indent=2, ensure_ascii=False)


def malformed_json() -> str:
    """The sample cut off in the middle, so it is not JSON at all."""
    text = sample_json()
    return text[: text.index('"region_chart"')]


@dataclass(frozen=True, slots=True)
class WireResult:
    """Outcome of one decode → validate run; ``spec`` is set only when it may be rendered."""

    spec: GridViewSpec | None = None
    diagnostics: tuple[GridViewDiagnostic, ...] = field(default_factory=tuple)
    stage: str = ""  # the step that failed: "parse", "decode", "validate"; empty on success

    @property
    def ok(self) -> bool:
        return self.spec is not None


def _failure(stage: str, code: str, message: str) -> WireResult:
    return WireResult(diagnostics=(GridViewDiagnostic(severity="error", code=code, message=message),), stage=stage)


def process_wire_json(text: str) -> WireResult:
    """Parse, decode, and validate a wire document. Never raises on bad input."""
    if len(text.encode()) > MAX_DOCUMENT_BYTES:
        return _failure("parse", "DOCUMENT_TOO_LARGE", f"The document is larger than {MAX_DOCUMENT_BYTES // 1000} kB.")
    try:
        raw = json.loads(text)
    except json.JSONDecodeError as exc:
        return _failure("parse", "INVALID_JSON", f"{exc.msg} (line {exc.lineno}, column {exc.colno})")
    if not isinstance(raw, dict):
        return _failure("parse", "INVALID_JSON", "The document must be a JSON object with id, blocks, and layout.")
    if not raw.get("id") or not raw.get("blocks"):
        return _failure("decode", "INVALID_WIRE", "The document needs a non-empty id and at least one block.")

    try:
        decoded = spec_from_wire(raw)
    except Exception as exc:  # noqa: BLE001 - arbitrary visitor input must not become a 500
        return _failure("decode", "INVALID_WIRE", f"{type(exc).__name__}: {exc}")
    if not decoded.ok or decoded.spec is None:
        # spec_from_wire validates too; only INVALID_WIRE means the shape itself could not be read.
        shape_error = any(item.code == "INVALID_WIRE" for item in decoded.diagnostics)
        return WireResult(diagnostics=decoded.diagnostics, stage="decode" if shape_error else "validate")

    spec = decoded.spec
    if any(isinstance(block, GridViewTemplate) for block in spec.blocks):
        return _failure("validate", "PLAYGROUND_TEMPLATE", "Template blocks are switched off on this page.")
    if any(isinstance(block, GridViewTable) and block.backend == "ag_grid" for block in spec.blocks):
        return _failure(
            "validate",
            "PLAYGROUND_BACKEND",
            'This page loads only the simple-table and chart bundles; use "backend": "simple".',
        )
    validated = validate_spec(spec, policy=PLAYGROUND_POLICY)
    if not validated.ok:
        return WireResult(diagnostics=validated.diagnostics, stage="validate")
    return WireResult(spec=spec, diagnostics=(*decoded.diagnostics, *validated.diagnostics))


@dataclass(frozen=True, slots=True)
class SchemaRendererPage:
    spec: GridViewSpec
    wire_json: str


def load_schema_renderer_page() -> SchemaRendererPage:
    """The sample document, decoded and validated (also used by the export builder)."""
    text = sample_json()
    result = process_wire_json(text)
    assert result.spec is not None, result.diagnostics
    return SchemaRendererPage(spec=result.spec, wire_json=text)
