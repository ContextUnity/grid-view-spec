"""Template tags that render a spec and load its assets."""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING

from django import template
from django.core.exceptions import BadRequest
from django.utils.safestring import SafeString, mark_safe
from grid_view_spec.backends.django.assets import (
    build_assets_context,
    mark_assets_from_spec,
)
from grid_view_spec.backends.django.host import DjangoGridViewHost
from grid_view_spec.backends.jinja2.renderer import render_html
from grid_view_spec.search.plan import InvalidQueryError
from grid_view_spec.types.json import RowDict
from grid_view_spec.types.spec import GridViewSpec

if TYPE_CHECKING:
    from django.http import HttpRequest

register = template.Library()


@register.simple_tag(takes_context=True)
def render_grid_view_spec(
    context: template.Context,
    spec: GridViewSpec,
    rows: Sequence[RowDict] | None = None,
) -> str:
    request: HttpRequest = context["request"]
    mark_assets_from_spec(request, spec)
    host = DjangoGridViewHost(request)
    try:
        html = render_html(spec, rows or (), host=host)
    except InvalidQueryError as exc:
        raise BadRequest(str(exc)) from exc  # Django answers with 400
    return mark_safe(html)


@register.simple_tag(takes_context=True)
def grid_view_spec_assets(
    context: template.Context,
    *,
    part: str = "js",
    force_core: bool = False,
    force_ag_grid: bool = False,
    force_charts: bool = False,
) -> SafeString:
    """Emit GridViewSpec assets. ``part='css'`` in ``<head>``; default ``js`` before ``</body>``."""
    request = context.get("request")
    ctx = build_assets_context(
        request,
        part=part,
        force_core=force_core,
        force_ag_grid=force_ag_grid,
        force_charts=force_charts,
    )
    template_name = (
        "grid_view/assets/css.html"
        if part == "css"
        else "grid_view/assets/ag_grid_js.html"
        if part == "ag_grid"
        else "grid_view/assets/js.html"
    )
    tmpl = context.template
    if tmpl is None:
        raise ValueError("grid_view_spec_assets requires a template context with an engine")
    html = tmpl.engine.get_template(template_name).render(template.Context(ctx))
    return mark_safe(html)
