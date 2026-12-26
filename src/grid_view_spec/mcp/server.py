"""The gridview_* tools and the CLI entry of the MCP server."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Callable, Mapping
from inspect import cleandoc
from typing import TypeGuard, TypeVar

from grid_view_spec.mcp.a2ui import run_a2ui_catalog, run_apply_patch
from grid_view_spec.mcp.catalog import run_catalog
from grid_view_spec.mcp.envelope import McpEnvelope
from grid_view_spec.mcp.examples import run_examples
from grid_view_spec.mcp.normalize import run_normalize
from grid_view_spec.mcp.schema import run_schema
from grid_view_spec.mcp.stdio import McpServer, McpTool, ToolInputError
from grid_view_spec.mcp.validate import run_validate
from grid_view_spec.types.result import GridViewPolicy
from grid_view_spec.types.wire import is_object_list, is_wire_mapping

DEFAULT_POLICY = GridViewPolicy()

_T = TypeVar("_T")
_Arguments = Mapping[str, object]
_TEXT: _Arguments = {"type": "string"}
_OBJECT: _Arguments = {"type": "object", "additionalProperties": True}


def _is_text(value: object) -> TypeGuard[str]:
    return isinstance(value, str)


def _read(
    arguments: _Arguments, name: str, accepts: Callable[[object], TypeGuard[_T]], kind: str
) -> _T:
    value = arguments[name]
    if not accepts(value):
        raise ToolInputError(f"{name}: must be {kind}, not {type(value).__name__}")
    return value


def _spec(arguments: _Arguments) -> _Arguments:
    return _read(arguments, "spec", is_wire_mapping, "an object")


def build_server(policy: GridViewPolicy = DEFAULT_POLICY) -> McpServer:
    """Create the server with all gridview_* tools."""

    def normalize(arguments: _Arguments) -> McpEnvelope:
        given = arguments["policy"]
        if given is not None:
            given = _read(arguments, "policy", is_wire_mapping, "an object or null")
        return run_normalize(_spec(arguments), policy=given, server_policy=policy)

    def apply_patch(arguments: _Arguments) -> McpEnvelope:
        patch = _read(arguments, "patch", is_object_list, "an array")
        return run_apply_patch(_spec(arguments), patch, policy=policy)

    return McpServer(
        name="gridviewspec-mcp",
        instructions=(
            "Read-mostly MCP server for GridViewSpec: catalog (includes host "
            "backends, GridViewHost protocol, HTTP routes for prefs/export), "
            "schema, validation, normalization, fixture examples, and A2UI "
            "patch/catalog. No Django runtime."
        ),
        tools=(
            McpTool(
                "gridview_catalog",
                cleandoc("""
                Return block types, registries, rules, and host integration contract.

                Includes ``enums`` (accepted values), ``diagnostic_codes``,
                host_backends, host_protocol (GridViewHost), http_routes
                (prefs/export/lazy), and table_backends for Django vs Starlette wiring.
                """),
                {},
                lambda _: run_catalog(),
            ),
            McpTool(
                "gridview_schema",
                cleandoc("""
                Return JSON Schema for GridViewSpec or a $defs block target.

                Use ``target`` (not ``path``). Resolves GridViewSpec root or any
                ``$defs`` entry (e.g. GridViewToolbar, GridViewHeader, GridViewTable).
                Nested shapes have their own targets: GridViewColumn, GridViewEditor,
                GridViewTableEdit, GridViewDataSource, KpiSpec, GridViewChart,
                CurrencyFormatter. Call gridview_catalog for the full ``schema_targets`` list.
                """),
                {"target": {**_TEXT, "default": "GridViewSpec"}},
                lambda given: run_schema(target=_read(given, "target", _is_text, "text")),
            ),
            McpTool(
                "gridview_validate",
                cleandoc("""
                Validate a GridViewSpec wire object and return structural diagnostics.

                ``data.spec`` is the decoded spec re-encoded with defaults filled in, not
                the input verbatim. An unknown block type or enum value answers
                ``INVALID_WIRE``; codes are listed in gridview_catalog ``diagnostic_codes``.
                """),
                {"spec": _OBJECT},
                lambda given: run_validate(_spec(given), policy=policy),
            ),
            McpTool(
                "gridview_normalize",
                "Apply deterministic defaults and stable ordering to a GridViewSpec.",
                {
                    "spec": _OBJECT,
                    "policy": {"anyOf": [_OBJECT, {"type": "null"}], "default": None},
                },
                normalize,
            ),
            McpTool(
                "gridview_examples",
                cleandoc("""
                Return a fixture-backed example GridViewSpec for a known case id.

                Case ids are listed in gridview_catalog ``example_cases``; e.g.
                minimal_valid_spec, rich_spec, inline_edit_table (editor types and commit).
                """),
                {"case": _TEXT},
                lambda given: run_examples(case=_read(given, "case", _is_text, "text")),
            ),
            McpTool(
                "gridview_a2ui_catalog",
                "Return A2UI projection catalog for GridViewSpec.",
                {},
                lambda _: run_a2ui_catalog(),
            ),
            McpTool(
                "gridview_apply_patch",
                "Apply validated A2UI patch ops; delegates to apply_a2ui_patch.",
                {"spec": _OBJECT, "patch": {"type": "array", "items": {}}},
                apply_patch,
            ),
        ),
    )


def build_policy_from_args(args: argparse.Namespace) -> GridViewPolicy:
    return GridViewPolicy(
        allow_template_file=not args.policy_disallow_template_file,
        allow_raw_html=args.policy_allow_raw_html,
        allow_trusted_css_vars=args.policy_allow_trusted_css_vars,
        strict_unknown_config=args.policy_strict_unknown_config,
        allow_template_assets=args.policy_allow_template_assets,
        allow_external_endpoints=args.policy_allow_external_endpoints,
    )


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="gridviewspec-mcp",
        description="GridViewSpec MCP server (stdio transport).",
    )
    parser.add_argument(
        "--policy-allow-raw-html",
        action="store_true",
        default=False,
        help="Allow GridViewTemplate mode=raw HTML in validation policy.",
    )
    parser.add_argument(
        "--policy-allow-trusted-css-vars",
        action="store_true",
        default=False,
        help="Allow GridViewTrustedStyle.css_vars in validation policy.",
    )
    parser.add_argument(
        "--policy-allow-template-assets",
        action="store_true",
        default=False,
        help="Allow script and style assets in config and blocks.",
    )
    parser.add_argument(
        "--policy-allow-external-endpoints",
        action="store_true",
        default=False,
        help="Allow form and table commit endpoints on another site.",
    )
    parser.add_argument(
        "--policy-strict-unknown-config",
        action="store_true",
        default=False,
        help="Treat unknown config/extra keys as validation errors.",
    )
    parser.add_argument(
        "--policy-disallow-template-file",
        action="store_true",
        default=False,
        help="Reject GridViewTemplate mode=file (default allows template files).",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_arg_parser()
    args = parser.parse_args(argv)
    build_server(build_policy_from_args(args)).run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
