"""Package routes; the names are the route ids that every host shares.

Mount them at any prefix::

    path("", include("grid_view_spec.backends.django.urls"))
    # POST /grid/preferences/, GET /grid/export/pdf/?builder=…, …

Inside another namespace, name the whole path in ``GRID_VIEW_SPEC_URL_NAMESPACE``.
"""

from __future__ import annotations

from django.urls import URLPattern, URLResolver, path
from grid_view_spec.backends.django import views
from grid_view_spec.hosts.base import (
    ROUTE_EXPORT_PDF,
    ROUTE_EXPORT_XLSX,
    ROUTE_FILTER_DICTIONARY,
    ROUTE_GRID_PREFS,
    ROUTE_LAZY,
)

app_name = "grid_view_spec"
urlpatterns: list[URLPattern | URLResolver] = [
    path("grid/preferences/", views.save_grid_prefs, name=ROUTE_GRID_PREFS),
    path("grid/export/pdf/", views.export_pdf, name=ROUTE_EXPORT_PDF),
    path("grid/export/xlsx/", views.export_xlsx, name=ROUTE_EXPORT_XLSX),
    path("grid/lazy/", views.load_lazy_block, name=ROUTE_LAZY),
    path("grid/filter-dictionary/", views.column_filter_dictionary, name=ROUTE_FILTER_DICTIONARY),
]
