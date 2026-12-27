"""Site navigation: one declaration drives the sidebar on every page."""

from __future__ import annotations

from django.http import HttpRequest
from django.urls import reverse
from django.utils.translation import gettext_lazy as _
from grid_view_spec import __version__

DOCS_URL = "https://gridviewspec.contextunity.com/docs/"
GITHUB_URL = "https://github.com/ContextUnity/grid-view-spec"
PYPI_URL = "https://pypi.org/project/grid-view-spec/"

# (group label, ((url name, url args, label, hint), ...))
_NAV = (
    (
        _("Start"),
        (
            ("demo_index", (), _("Overview"), ""),
            ("demo_install", (), _("Install"), ""),
        ),
    ),
    (
        _("Showcases"),
        (
            ("demo_example_dashboard", (), _("Sales dashboard"), ""),
            ("demo_ag_grid", (), _("Orders grid"), _("AG Grid")),
            ("demo_simple_table", (), _("Product table"), _("HTML")),
            ("demo_filters", (), _("Faceted filters"), _("HTMX")),
            ("demo_workflows", (), _("Inline editing"), ""),
            ("demo_editing", (), _("Editor types"), ""),
            ("demo_product_catalog", (), _("Master–detail"), ""),
            ("demo_product_tree", (), _("Tree navigation"), _("Drag & drop")),
            ("demo_collections", (), _("Batch assignment"), _("Drag & drop")),
            ("demo_composition", (), _("Tabs & split layouts"), ""),
            ("demo_formatters", (), _("Dates & currencies"), ""),
        ),
    ),
    (
        _("Reference"),
        (
            ("demo_elements", ("tables",), _("Component catalog"), ""),
            ("demo_schema_renderer", (), _("Wire JSON renderer"), ""),
            ("demo_mcp", (), _("MCP server"), ""),
        ),
    ),
)


def navigation(request: HttpRequest) -> dict[str, object]:
    """Template context: nav groups with the current page marked."""
    match = request.resolver_match
    current = match.url_name if match else ""
    groups = [
        {
            "label": group_label,
            "items": [
                {
                    "url": reverse(url_name, args=args),
                    "label": label,
                    "hint": hint,
                    "active": url_name == current,
                }
                for url_name, args, label, hint in items
            ],
        }
        for group_label, items in _NAV
    ]
    return {
        "site_nav": groups,
        "package_version": __version__,
        "docs_url_root": DOCS_URL,
        "github_url": GITHUB_URL,
        "pypi_url": PYPI_URL,
    }
