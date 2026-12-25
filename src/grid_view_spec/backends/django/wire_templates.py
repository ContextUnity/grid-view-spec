"""Wire GridViewSpec Django template tags and asset partials into host ``TEMPLATES``."""

from __future__ import annotations

from pathlib import Path

import grid_view_spec
from grid_view_spec.types.wire import is_object_dict, is_object_list

_GRID_VIEW_SPEC_TEMPLATE_DIR = Path(grid_view_spec.__file__).resolve().parent / "templates"
_GRID_VIEW_SPEC_TAG_LIBRARY = "grid_view_spec.backends.django.templatetags"
_TAG_LIBRARY_NAME = "grid_view_spec"


def wire_grid_view_spec_templates(templates: list[dict[str, object]]) -> None:
    """Register asset partials (``grid_view/assets/*.html``) and ``{% load grid_view_spec %}``.

    Called from :class:`grid_view_spec.backends.django.apps.GridViewSpecDjangoConfig`
    on startup so hosts only need ``grid_view_spec.backends.django`` in ``INSTALLED_APPS``.
    """
    for backend in templates:
        if backend.get("BACKEND") != "django.template.backends.django.DjangoTemplates":
            continue
        configured_dirs = backend.get("DIRS")
        dirs = list(configured_dirs) if is_object_list(configured_dirs) else []
        if _GRID_VIEW_SPEC_TEMPLATE_DIR not in dirs:
            dirs.append(_GRID_VIEW_SPEC_TEMPLATE_DIR)
            backend["DIRS"] = dirs
        options = backend.setdefault("OPTIONS", {})
        if not is_object_dict(options):
            raise TypeError("TEMPLATES OPTIONS must be a dict")
        configured = options.get("libraries")
        libraries = dict(configured) if is_object_dict(configured) else {}
        libraries.setdefault(_TAG_LIBRARY_NAME, _GRID_VIEW_SPEC_TAG_LIBRARY)
        options["libraries"] = libraries
