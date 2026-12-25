from django.urls import path

from demo import views

urlpatterns = [
    path("", views.index, name="demo_index"),
    path("elements/<slug:slug>/", views.elements, name="demo_elements"),
    path("example/", views.example_dashboard, name="demo_example_dashboard"),
    path("simple/", views.simple_table, name="demo_simple_table"),
    path("simple/fragment/", views.simple_table_fragment, name="demo_simple_table_fragment"),
    path("formatters/", views.formatters, name="demo_formatters"),
    path("data-grid/", views.ag_grid, name="demo_ag_grid"),
    path("data-grid/rows/", views.ag_grid_rows, name="demo_ag_grid_rows"),
    path("collections/", views.collections_showcase, name="demo_collections"),
    path("collections/products/rows/", views.collections_products_rows, name="demo_collections_products_rows"),
    path("collections/products/assign/", views.collections_products_assign, name="demo_collections_products_assign"),
    path("filters/", views.filters, name="demo_filters"),
    path("filters/fragment/", views.filters_fragment, name="demo_filters_fragment"),
    path("workflows/", views.workflows, name="demo_workflows"),
    path("workflows/edit/<int:order_id>/", views.sample_edit, name="demo_edit"),
    path("editing/", views.editing, name="demo_editing"),
    path("editing/rows/", views.editing_grid_rows, name="demo_editing_rows"),
    path("editing/save/<str:row_id>/", views.editing_save, name="demo_editing_save"),
    path("composition/", views.composition, name="demo_composition"),
    path("products/", views.product_catalog, name="demo_product_catalog"),
    path("product-tree/", views.product_tree, name="demo_product_tree"),
    path("product-tree/details/<str:item_id>/", views.product_tree_details, name="demo_product_tree_details"),
    path("product-tree/move/", views.product_tree_move, name="demo_product_tree_move"),
    path("schema/", views.schema_renderer, name="demo_schema_renderer"),
    path("schema/render/", views.schema_render, name="demo_schema_render"),
    path("mcp/", views.mcp_server, name="demo_mcp"),
    path("integration/", views.integration, name="demo_integration"),
    path("install/", views.install, name="demo_install"),
]
