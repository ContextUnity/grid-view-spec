"""Jinja2 environment for the package spec block templates."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape
from markupsafe import Markup

from grid_view_spec.types.link_url import is_safe_link_url, is_same_site_url

_PACKAGE_ROOT = Path(__file__).resolve().parents[1]
_TEMPLATE_DIR = _PACKAGE_ROOT / "templates" / "grid_view" / "spec"


@lru_cache(maxsize=1)
def grid_view_jinja_env() -> Environment:
    """Return a cached Jinja2 environment for ``templates/grid_view/spec/``.

    Template helpers (``column_filter_wire``, ``action_href`` …) are passed as
    render-context variables at ``template.render`` time, not as env globals.
    """
    loader = FileSystemLoader(str(_TEMPLATE_DIR))
    env = Environment(
        loader=loader,
        autoescape=select_autoescape(default_for_string=True, default=True),
        trim_blocks=True,
        lstrip_blocks=True,
    )
    env.filters["link_attr"] = link_attr
    env.tests["same_site_url"] = is_same_site_url
    return env


def link_attr(url: object, name: str = "href") -> Markup:
    """``name="url"`` for a URL a link may carry, else nothing.

    An empty ``href`` stays, because it links to the present page.
    """
    text = "" if url is None else str(url)
    if not is_safe_link_url(text) or (not text and name != "href"):
        return Markup("")
    return Markup('{}="{}"').format(Markup(name), text)


def template_dir_exists() -> bool:
    return _TEMPLATE_DIR.is_dir()
