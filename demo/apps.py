from django.apps import AppConfig


class DemoConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "demo"

    def ready(self) -> None:
        # Register export builders so /grid/export/xlsx/?builder=... works.
        # We import inside ready to avoid circular import issues at startup.
        from demo.export import register_demo_exports  # type: ignore
        from demo.showcases.catalog import build_composition_spec

        from grid_view_spec.backends.django.lazy import register_lazy_page_loader

        register_demo_exports()

        def composition_loader(host, request):
            return build_composition_spec(), (), "composition_cards"

        register_lazy_page_loader("demo-composition", composition_loader)
