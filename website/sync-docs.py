#!/usr/bin/env python3
"""Generate content/docs/ and the downloadable files of the site from docs/.

NAV is the published navigation. A page under docs/ that is neither in NAV nor in UNPUBLISHED stops
the build.
"""

from __future__ import annotations

import shutil
import sys
from dataclasses import dataclass
from pathlib import Path

SITE = Path(__file__).resolve().parent
REPO = SITE.parent
DOCS = REPO / "docs"
OUT = SITE / "content" / "docs"
ASSETS = SITE / "static" / "docs-assets"
BUNDLE = "llm/grid-view-spec-llm-context.md"
GITHUB_BLOB = "https://github.com/ContextUnity/grid-view-spec/blob/main"
GITHUB_RAW = "https://raw.githubusercontent.com/ContextUnity/grid-view-spec/main"
UNPUBLISHED = ("AGENTS.md", "memories/", "milestones/", "plans/", "runbooks/", BUNDLE)

sys.path.insert(0, str(SITE / "themes" / "contextunity"))
from site_markdown import (  # noqa: E402
    convert_github_alerts,
    escape_zola_shortcodes,
    rewrite_links,
    strip_and_parse_frontmatter,
    yaml_quote,
)


@dataclass(frozen=True, slots=True)
class Section:
    """One sidebar group: a page of docs/ as its index, or a title with an intro sentence."""

    slug: str
    title: str
    pages: tuple[tuple[str, str], ...]
    index: str = ""
    intro: str = ""


NAV = (
    Section(
        "getting-started",
        "Getting started",
        (("getting-started.md", "Quickstart"), ("demo.md", "Demo application")),
        intro="Install the package, render a first page, and run the demo application.",
    ),
    Section(
        "concepts",
        "Concepts",
        (
            ("concepts/overview.md", "Architecture overview"),
            ("concepts/data-vs-spec.md", "Data vs spec"),
            ("concepts/backends.md", "Backends"),
        ),
        intro="What the spec describes, what your application keeps, and how a page renders.",
    ),
    Section(
        "spec",
        "Spec contract",
        (("spec/layout.md", "Layout"), ("spec/validation.md", "Validation and wire format")),
        index="spec/index.md",
    ),
    Section(
        "blocks",
        "Blocks",
        (
            ("blocks/composer.md", "Composer checklist"),
            ("blocks/header-nav.md", "Header and navigation"),
            ("blocks/toolbar-filters-actions.md", "Toolbar, filters, actions"),
            ("blocks/forms.md", "Forms"),
            ("blocks/overlays-tabs.md", "Overlays and tabs"),
            ("blocks/template-content.md", "Template and content"),
            ("blocks/content-callout.md", "Content callout and banner"),
            ("blocks/dialogs-notifications.md", "Dialogs and notifications"),
        ),
        index="blocks/index.md",
    ),
    Section(
        "tables",
        "Tables",
        (
            ("tables/simple-table.md", "Simple table"),
            ("tables/ag-grid.md", "AG Grid"),
            ("tables/columns.md", "Columns and renderers"),
            ("tables/editing.md", "Inline editing"),
            ("tables/settings.md", "Column settings"),
        ),
        index="tables/index.md",
    ),
    Section(
        "filtering",
        "Filtering",
        (
            ("filtering/semantics.md", "Filter semantics"),
            ("filtering/server.md", "Server filtering"),
            ("filtering/facets.md", "Faceted filtering"),
        ),
        intro="Search syntax, filter channels, database filtering, and live option counts.",
    ),
    Section(
        "visualization",
        "Visualization",
        (
            ("visualization/kpi-charts.md", "KPI and charts"),
            ("visualization/cards-gallery.md", "Cards and gallery"),
        ),
        intro="Numbers, charts, cards, and images computed from the rows of your application.",
    ),
    Section(
        "integration",
        "Integration",
        (
            ("integration/host-contract.md", "Host contract"),
            ("integration/django.md", "Django"),
            ("integration/django-host-extensions.md", "Django host extensions"),
            ("integration/theming.md", "Theming with CSS tokens"),
            ("integration/htmx-assets.md", "Assets and HTMX"),
            ("integration/runtime.md", "JavaScript runtime"),
            ("guides/i18n.md", "Internationalization"),
            ("guides/host-dependency-policy.md", "Host dependency policy"),
        ),
        intro="Connect the package to a web framework: routes, assets, theme, and translations.",
    ),
    Section(
        "export",
        "Export",
        (
            ("export/page-pattern.md", "Page pattern"),
            ("export/pdf.md", "PDF"),
            ("export/xlsx.md", "XLSX"),
        ),
        intro="Build PDF and XLSX files from the same loader that renders the page.",
    ),
    Section(
        "persistence",
        "Persistence",
        (
            ("persistence/page-state.md", "Page state"),
            ("persistence/preferences.md", "Saved preferences"),
        ),
        intro="Keep filters, column layouts, and saved searches between visits.",
    ),
    Section(
        "tools",
        "AI tools",
        (
            ("tools/mcp-server.md", "MCP server"),
            ("tools/chat-visualizer.md", "Chat visualizer"),
            ("llm/context.md", "LLM context bundle"),
            ("llm/skill.md", "Agent skill"),
        ),
        intro="Let coding agents and chat assistants write, check, and patch specs.",
    ),
    Section(
        "reference",
        "Reference",
        (
            ("reference/python-types.md", "Python types"),
            ("reference/template-tags.md", "Template tags"),
            ("reference/javascript.md", "JavaScript API"),
            ("reference/json-schema.md", "JSON Schema"),
        ),
        intro="Types, template tags, the browser API, and the JSON Schema.",
    ),
    Section(
        "project",
        "Project",
        (
            ("changelog.md", "Changelog"),
            ("maintainers/gridviewspec-architecture.md", "Maintainer architecture"),
        ),
        intro="Release notes and the internal architecture for maintainers.",
    ),
)


def page_path(section: Section, source: str) -> str:
    name = "quickstart.md" if source == "getting-started.md" else Path(source).name
    return f"{section.slug}/{name}"


def build_routes() -> dict[str, str]:
    routes = {"docs/index.md": "@/docs/_index.md", f"docs/{BUNDLE}": f"/{BUNDLE}"}
    for section in NAV:
        if section.index:
            routes[f"docs/{section.index}"] = f"@/docs/{section.slug}/_index.md"
        for source, _ in section.pages:
            routes[f"docs/{source}"] = f"@/docs/{page_path(section, source)}"
    for asset in (DOCS / "assets").iterdir():
        routes[f"docs/assets/{asset.name}"] = f"/docs-assets/{asset.name}"
    return routes


def check_coverage(routes: dict[str, str]) -> None:
    missing = [
        rel
        for rel in (path.relative_to(DOCS).as_posix() for path in sorted(DOCS.rglob("*.md")))
        if not rel.startswith(UNPUBLISHED) and f"docs/{rel}" not in routes
    ]
    if missing:
        raise SystemExit(
            f"Add these pages to NAV or UNPUBLISHED in website/sync-docs.py: {', '.join(missing)}"
        )


def convert(source: str, routes: dict[str, str]) -> str:
    _, body = strip_and_parse_frontmatter((DOCS / source).read_text(encoding="utf-8"))
    body = rewrite_links(
        body,
        Path("docs") / source,
        repo_root=REPO,
        routes=routes,
        github_blob=GITHUB_BLOB,
        github_raw=GITHUB_RAW,
    )
    return escape_zola_shortcodes(convert_github_alerts(body)).lstrip("\n")


def write_page(rel: str, *, title: str, weight: int, body: str) -> None:
    lines = [f"title: {yaml_quote(title)}", f"weight: {weight}", 'insert_anchor_links: "right"']
    if rel.endswith("_index.md"):
        lines += ['sort_by: "weight"', 'template: "docs_section.html"']
    else:
        lines.append('template: "docs_page.html"')
    path = OUT / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("---\n" + "\n".join(lines) + "\n---\n\n" + body, encoding="utf-8")


def main() -> None:
    routes = build_routes()
    check_coverage(routes)
    for generated in (OUT, ASSETS):
        shutil.rmtree(generated, ignore_errors=True)
    shutil.copytree(DOCS / "assets", ASSETS)
    bundle = SITE / "static" / BUNDLE
    bundle.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(DOCS / BUNDLE, bundle)

    write_page("_index.md", title="Documentation", weight=1, body=convert("index.md", routes))
    for position, section in enumerate(NAV, start=1):
        body = (
            convert(section.index, routes)
            if section.index
            else f"# {section.title}\n\n{section.intro}\n"
        )
        write_page(
            f"{section.slug}/_index.md", title=section.title, weight=position * 10, body=body
        )
        for order, (source, title) in enumerate(section.pages, start=1):
            write_page(
                page_path(section, source),
                title=title,
                weight=order * 10,
                body=convert(source, routes),
            )
    print(f"Synced {sum(1 for _ in OUT.rglob('*.md'))} documentation pages")


if __name__ == "__main__":
    main()
