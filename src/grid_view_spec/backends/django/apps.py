from pathlib import Path

import grid_view_spec
from django.apps import AppConfig


class GridViewSpecDjangoConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "grid_view_spec.backends.django"
    label = "grid_view_spec_django"
    path = str(Path(grid_view_spec.__file__).resolve().parent)
    verbose_name = "Grid View Spec (Django)"

    def ready(self) -> None:
        from django.core.checks import register
        from grid_view_spec.backends.django.checks import check_settings

        register(check_settings)
