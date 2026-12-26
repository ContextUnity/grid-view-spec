"""Examples in the documentation import names that the package has."""

from __future__ import annotations

import ast
import re
from importlib import import_module
from pathlib import Path

_REPO = Path(__file__).resolve().parents[1]
_PAGES = (
    _REPO / "README.md",
    *(
        page
        for page in sorted((_REPO / "docs").rglob("*.md"))
        # Plans name what is gone, and the changelog says so.
        if not {"milestones", "plans", "memories", "llm"} & set(page.parts)
        and page.name != "changelog.md"
    ),
)
_IMPORT = re.compile(r"^ *(from grid_view_spec[\w.]* import (?:\([^)]*\)|[^\n(]+))", re.MULTILINE)


def _missing(statement: str) -> list[str]:
    node = ast.parse(statement).body[0]
    assert isinstance(node, ast.ImportFrom) and node.module
    try:
        module = import_module(node.module)
    except ModuleNotFoundError:
        return [node.module]
    found: list[str] = []
    for alias in node.names:
        if not hasattr(module, alias.name):
            try:
                import_module(f"{node.module}.{alias.name}")
            except ModuleNotFoundError:
                found.append(f"{node.module}.{alias.name}")
    return found


def test_imports_in_the_documentation_exist() -> None:
    missing = {
        f"{page.relative_to(_REPO)}: {name}"
        for page in _PAGES
        for statement in _IMPORT.findall(page.read_text(encoding="utf-8"))
        for name in _missing(statement.replace("…", "").rstrip(" ,"))
    }
    assert not missing
