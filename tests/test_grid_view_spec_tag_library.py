"""Django finds the tag library and the templates of the package without a ``TEMPLATES`` entry."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from django.http import HttpRequest
from django.template import engines
from pytest_django.fixtures import SettingsWrapper

_APP_LOADER = "django.template.loaders.app_directories.Loader"
_DIR_LOADER = "django.template.loaders.filesystem.Loader"
_PAGE = "{% load grid_view_spec %}{% grid_view_spec_assets part='js' %}"


@pytest.mark.parametrize("override", ["", "application", "directory"])
@pytest.mark.parametrize("loaders", ["app_dirs", "explicit", "cached"])
def test_a_project_template_replaces_the_one_of_the_package(
    settings: SettingsWrapper,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    override: str,
    loaders: str,
) -> None:
    templates = tmp_path / "own_assets" / "templates"
    (templates / "grid_view/assets").mkdir(parents=True)
    (templates / "grid_view/assets/js.html").write_text("own {{ assets.scripts|length }}")
    (tmp_path / "own_assets/__init__.py").touch()
    monkeypatch.setattr(sys, "path", [str(tmp_path), *sys.path])
    monkeypatch.delitem(sys.modules, "own_assets", raising=False)
    if override == "application":
        settings.INSTALLED_APPS = ["own_assets", *settings.INSTALLED_APPS]
    explicit = [_DIR_LOADER, _APP_LOADER]
    options = {
        "app_dirs": {},
        "explicit": {"loaders": explicit},
        "cached": {"loaders": [("django.template.loaders.cached.Loader", explicit)]},
    }
    settings.TEMPLATES = [
        {
            "BACKEND": "django.template.backends.django.DjangoTemplates",
            "APP_DIRS": loaders == "app_dirs",
            "DIRS": [templates] if override == "directory" else [],
            "OPTIONS": options[loaders],
        }
    ]

    html = engines["django"].from_string(_PAGE).render({"request": HttpRequest()})

    assert html == "own 1" if override else "gridviewspec.min.js" in html
