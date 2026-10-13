"""Route and rendered-contract regressions for the standalone Django demo."""

from __future__ import annotations

from django.test import Client, SimpleTestCase

from demo.showcases.ag_grid import build_ag_grid_spec
from demo.showcases.catalog import build_composition_spec
from demo.showcases.dashboard import build_dashboard_spec
from demo.showcases.example_dashboard import load_example_dashboard
from demo.showcases.formatters import build_formatter_showcase
from demo.showcases.simple_table import build_simple_table_spec
from demo.showcases.workflows import build_workflow_spec


class DemoRoutesTests(SimpleTestCase):
    def setUp(self) -> None:
        self.client = Client()

    def test_every_showcase_renders_a_validated_spec_and_runtime_markers(self) -> None:
        for builder in (
            build_simple_table_spec,
            build_ag_grid_spec,
            build_composition_spec,
            build_workflow_spec,
        ):
            self.assertTrue(builder().id)
        self.assertTrue(build_dashboard_spec().id)
        self.assertTrue(build_formatter_showcase()[0].id)
        for path in (
            "/",
            "/example/",
            "/simple/",
            "/formatters/",
            "/data-grid/",
            "/filters/",
            "/collections/",
            "/workflows/",
            "/composition/",
            "/products/",
            "/product-tree/",
            "/schema/",
            "/mcp/",
            "/install/",
        ):
            response = self.client.get(path)
            self.assertEqual(response.status_code, 200, path)
        html = self.client.get("/simple/").content.decode()
        self.assertIn("data-cm-grid-view-spec", html)
        self.assertIn("gridviewspec", html)

    def test_formatter_showcase_renders_locale_time_and_timezone_values(self) -> None:
        response = self.client.get("/formatters/")
        self.assertEqual(response.status_code, 200)
        html = response.content.decode()
        self.assertIn("13.10.2026 15:25:06", html)
        self.assertIn("10/13/2026 08:25:06", html)
        self.assertIn("14:05:06", html)
        self.assertIn("2026-10-13T12:25:06Z", html)
        self.assertIn("America/New_York", html)

    def test_ag_grid_date_column_emits_the_formatter_runtime_config(self) -> None:
        html = self.client.get("/data-grid/").content.decode()
        self.assertIn('"dateTimeFormatter"', html)
        self.assertIn('"locale": "en-US"', html)
        self.assertIn(r'"emptyValue": "\u003cinvalid date\u003e"', html)

    def test_ag_grid_page_registers_named_preset_hooks_for_host_layout(self) -> None:
        html = self.client.get("/data-grid/").content.decode()
        self.assertIn("setPageStateHooks", html)
        self.assertIn("getPageState: () => ({ inspector:", html)
        self.assertIn("applyPageState: (pageState)", html)
        self.assertIn("sales_grid_table", html)

    def test_every_demo_page_exposes_the_exact_spec_that_renders_its_body(self) -> None:
        for path in (
            "/example/",
            "/simple/",
            "/formatters/",
            "/data-grid/",
            "/filters/",
            "/collections/",
            "/workflows/",
            "/composition/",
            "/schema/",
            "/install/",
        ):
            html = self.client.get(path).content.decode()
            self.assertTrue(
                "rendered spec (exact wire contract)" in html.lower() or "Full spec JSON" in html,
                path,
            )

    def test_product_examples_use_shared_shell_and_dataset(self) -> None:
        catalog = self.client.get("/products/").content.decode()
        tree = self.client.get("/product-tree/").content.decode()
        for html, path in ((catalog, "/products/"), (tree, "/product-tree/")):
            self.assertIn('data-cm-grid-view-spec', html)
            self.assertIn('class="contract"', html)
            self.assertIn('class="element-nav"', html)
            self.assertIn(f'href="{path}" class="element-nav-link is-active"', html)
            self.assertIn('class="showcase-highlights-block"', html)
            self.assertIn('class="showcase-boundary-grid"', html)
        self.assertIn('data-cm-search-mode="smart"', catalog)
        self.assertIn('data-catalog-details', catalog)
        self.assertNotIn('data-cm-tab-id=', catalog)
        self.assertIn('data-cm-nav-tree="product_tree"', tree)
        self.assertIn('data-cm-nav-draggable="1"', tree)
        self.assertIn('id="product-tree-details"', tree)
        self.assertNotIn('<dialog', tree)
        self.assertIn('Wireless Mouse 1', catalog)
        self.assertIn('Wireless Mouse 1', tree)
        self.assertEqual(self.client.get("/all-in/").status_code, 404)

    def test_product_tree_details_use_the_shared_dataset(self) -> None:
        product = self.client.get("/product-tree/details/A-100-1/")
        self.assertEqual(product.status_code, 200)
        self.assertContains(product, "Wireless Mouse 1")
        self.assertContains(product, "A-100-1")
        self.assertContains(self.client.get("/product-tree/details/C-301-1/"), "<dd>0</dd>", html=True)
        category = self.client.get("/product-tree/details/category:Accessories/")
        self.assertEqual(category.status_code, 200)
        self.assertContains(category, "Accessories")
        self.assertContains(category, "9")
        self.assertEqual(self.client.get("/product-tree/details/missing/").status_code, 404)

    def test_product_tree_move_updates_category_counts_and_details(self) -> None:
        response = self.client.post(
            "/product-tree/move/",
            {"source_id": "A-100-1", "target_id": "category:Displays", "position": "inside"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("demo_product_tree", response.cookies)
        self.assertContains(self.client.get("/product-tree/details/A-100-1/"), "Displays")
        self.assertContains(self.client.get("/product-tree/details/category:Accessories/"), "<dd>8</dd>", html=True)
        self.assertContains(self.client.get("/product-tree/details/category:Displays/"), "<dd>4</dd>", html=True)
        self.assertIn('data-parent-id="category:Displays"', self.client.get("/product-tree/").content.decode())
        after_product = self.client.post(
            "/product-tree/move/",
            {"source_id": "B-220-1", "target_id": "D-410-1", "position": "after"},
        )
        self.assertEqual(after_product.status_code, 200)
        self.assertEqual(after_product.json()["products"]["Displays"][:3], ["D-410-1", "B-220-1", "D-410-2"])
        category_move = self.client.post(
            "/product-tree/move/",
            {"source_id": "category:Accessories", "target_id": "category:Peripherals", "position": "after"},
        )
        self.assertEqual(category_move.status_code, 200)
        self.assertEqual(category_move.json()["categories"][-1], "Accessories")
        invalid = self.client.post(
            "/product-tree/move/",
            {"source_id": "category:Accessories", "target_id": "A-100-1", "position": "after"},
        )
        self.assertEqual(invalid.status_code, 400)

    def test_home_page_contains_developer_resources_hub(self) -> None:
        html = self.client.get("/").content.decode()
        for text in (
            "Developer Resources",
            "Documentation",
            "Model Context Protocol (MCP)",
            "Installation",
            "Guide",
            "Schema Renderer",
            "Elements Catalog",
            'href="/mcp/"',
            'href="/install/"',
            'href="/schema/"',
            'href="/elements/tables/"',
            'href="/collections/"',
        ):
            self.assertIn(text, html)

    def test_home_mission_headings_follow_the_document_outline(self) -> None:
        response = self.client.get("/")
        for title in (
            "Clean Architectural Boundary",
            "Zero UI Boilerplate",
            "Universal Wire Contract",
        ):
            self.assertContains(response, f"<h3>{title}</h3>", html=True)
            self.assertNotContains(response, f"<h4>{title}</h4>", html=True)

    def test_mcp_page_renders_tools_and_agent_workflows(self) -> None:
        html = self.client.get("/mcp/").content.decode()
        for text in (
            "Model Context Protocol (MCP) Server",
            "gridviewspec-mcp",
            'pip install "grid-view-spec[mcp]"',
            "gridview_catalog",
            "gridview_schema",
            "gridview_validate",
            "gridview_normalize",
            "gridview_examples",
            "gridview_apply_patch",
        ):
            self.assertIn(text, html)

    def test_install_page_contains_the_complete_django_path(self) -> None:
        html = self.client.get("/install/").content.decode()
        for text in (
            "grid-view-spec[django]",
            "grid_view_spec.backends.django",
            "def orders_list",
            "render_grid_view_spec spec rows",
        ):
            self.assertIn(text, html)

    def test_ag_grid_host_api_filters_sorts_and_paginates(self) -> None:
        response = self.client.get(
            "/data-grid/rows/?startRow=0&endRow=2&q=west&sort=[%7B%22colId%22:%22amount%22,%22sort%22:%22desc%22%7D]"
        )
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["lastRow"], 300)
        self.assertEqual(len(payload["data"]), 2)
        self.assertGreaterEqual(
            payload["data"][0]["amount"], payload["data"][1]["amount"]
        )

    def test_ag_grid_host_api_applies_set_and_text_column_filters(self) -> None:
        response = self.client.get(
            "/data-grid/rows/?startRow=0&endRow=100&filters=%7B%22region%22%3A%7B%22values%22%3A%5B%22West%22%5D%7D%2C%22product%22%3A%7B%22filter%22%3A%22Mouse%22%7D%7D"
        )
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["lastRow"], 100)
        self.assertTrue(all(row["region"] == "West" and "Mouse" in row["product"] for row in payload["data"]))

    def test_example_dashboard_global_search_rebuilds_the_analytics_section(self) -> None:
        response = self.client.get("/example/?q=mouse")
        html = response.content.decode()
        page = load_example_dashboard(response.wsgi_request)
        self.assertIn('value="mouse"', html)
        self.assertIn("Mouse", html)
        self.assertTrue(all(row["product"] == "Mouse" for row in page.analytics_rows))
        self.assertIn('&quot;title&quot;: &quot;Order value by date&quot;', html)
        tail = self.client.get("/data-grid/rows/?startRow=900&endRow=1000").json()
        self.assertEqual(tail["lastRow"], 1000)
        self.assertEqual(len(tail["data"]), 100)

    def test_example_dashboard_has_separate_local_and_global_data_surfaces(self) -> None:
        html = self.client.get("/example/").content.decode()
        self.assertIn('id="cm-spec-example_orders_section"', html)
        self.assertIn('id="cm-spec-example_analytics_section"', html)
        self.assertIn('data-cm-search-backend="client"', html)
        self.assertIn('data-cm-search-backend="server"', html)
        orders_markup = html.split('id="cm-spec-example_orders_section"', 1)[1].split(
            'id="cm-spec-example_analytics_section"', 1
        )[0]
        self.assertNotIn("cm-export-btn", orders_markup)
        for contract_id in (
            '&quot;id&quot;: &quot;example_orders_section&quot;',
            '&quot;id&quot;: &quot;example_analytics_section&quot;',
            '&quot;id&quot;: &quot;orders_overview_row&quot;',
            '&quot;id&quot;: &quot;analytics_summary_row&quot;',
        ):
            self.assertIn(contract_id, html)

    def test_ag_grid_toolbar_has_region_filter_and_current_slice_exports(self) -> None:
        html = self.client.get("/data-grid/?region=West").content.decode()
        self.assertIn('data-filter-id="region"', html)
        self.assertIn('data-filter-type="multiselect"', html)
        self.assertIn('"agFilter": "smart"', html)
        self.assertIn('href="/grid/export/pdf/?builder=sales_grid', html)
        self.assertIn('href="/grid/export/xlsx/?builder=sales_grid', html)
        payload = self.client.get("/data-grid/rows/?startRow=0&endRow=100&region=West").json()
        self.assertEqual(payload["lastRow"], 300)
        self.assertTrue(all(row["region"] == "West" for row in payload["data"]))

    def test_ag_grid_page_exposes_scoped_browser_local_page_state_demo(self) -> None:
        html = self.client.get("/data-grid/").content.decode()
        self.assertIn('data-cm-page-state-scope="ag-grid-showcase"', html)
        self.assertIn('data-page-state-demo', html)
        self.assertIn('data-page-state-toggle', html)
        self.assertIn('GridView.PageState.forRoot', html)

    def test_simple_table_server_contract_has_smart_search_filter_page_size_and_exports(
        self,
    ) -> None:
        response = self.client.get("/simple/?q=mouse+1&category=Accessories&page_size=10")
        self.assertEqual(response.status_code, 200)
        html = response.content.decode()
        self.assertIn("Wireless Mouse 1", html)
        self.assertNotIn("USB-C Hub 1", html)
        self.assertIn('page_size=10', html)
        self.assertIn('Per page', html)
        self.assertIn('href="/grid/export/pdf/?builder=products_simple', html)
        self.assertIn('href="/grid/export/xlsx/?builder=products_simple', html)
        self.assertIn('data-filter-param="category"', html)

    def test_theme_toggle_is_available(
        self,
    ) -> None:
        html = self.client.get("/example/").content.decode()
        self.assertIn('id="theme-toggle"', html)

    def test_install_combines_django_integration_and_legacy_route_redirects(self) -> None:
        response = self.client.get("/integration/")
        self.assertRedirects(response, "/install/", fetch_redirect_response=False)
        html = self.client.get("/install/").content.decode()
        for text in (
            "Register the backend and load its assets once",
            "Build the data in the host, declare the interface in the spec",
            "Reuse one request-aware loader",
        ):
            self.assertIn(text, html)

    def test_install_page_and_footer_expose_distribution_and_host_setup(self) -> None:
        html = self.client.get("/install/").content.decode()
        for text in (
            "https://pypi.org/project/grid-view-spec/",
            "https://github.com/alpiua/grid-view-spec",
            "grid_view_spec.backends.django",
            "Starlette",
            "grid-view-spec[django]",
            "grid-view-spec[starlette]",
            "page_route(spec, rows)",
            "not optimized for mobile devices",
        ):
            self.assertIn(text, html)

    def test_showcase_pages_only_display_concrete_implementation_contracts(self) -> None:
        expected_contract_lines = {
            "/simple/": "page = load_simple_table_page(request)",
            "/data-grid/": "spec, rows = load_ag_grid_page(request)",
            "/filters/": "page = load_filter_lab_page(request)",
            "/workflows/": "spec, rows = load_workflow_page()",
            "/composition/": "spec = build_composition_spec()",
            "/products/": "spec, rows = build_product_catalog_spec(request)",
            "/product-tree/": "spec, records = build_product_tree_spec()",
            "/example/": "&quot;id&quot;: &quot;example_orders_section&quot;",
        }
        for path, line in expected_contract_lines.items():
            html = self.client.get(path).content.decode()
            self.assertIn("rendered spec (exact wire contract)", html.lower(), path)
            self.assertIn(line if path == "/example/" else "&quot;layout&quot;", html, path)
            contract_markup = html.split('<details class="contract"', maxsplit=1)[1].split(
                "</details>", maxsplit=1
            )[0]
            self.assertNotIn("…", contract_markup, path)
            self.assertNotIn("...", contract_markup, path)

    def test_composition_contract_contains_its_actual_layout_and_blocks(self) -> None:
        html = self.client.get("/composition/").content.decode()
        contract_markup = html.split('<details class="contract"', maxsplit=1)[1].split(
            "</details>", maxsplit=1
        )[0]
        for value in (
            '&quot;id&quot;: &quot;composition&quot;',
            '&quot;id&quot;: &quot;root&quot;',
            '&quot;composition_kpi_area&quot;',
            '&quot;composition_charts_area&quot;',
            '&quot;composition_tables_area&quot;',
            '&quot;composition_mixed_area&quot;',
            '&quot;composition_tabs&quot;',
            '&quot;composition_orders&quot;',
        ):
            self.assertIn(value, contract_markup)

    def test_schema_renderer_decodes_wire_json_into_tabs_chart_table_and_filters(self) -> None:
        html = self.client.get("/schema/").content.decode()
        for text in (
            'data-cm-tab-id="visual"',
            'data-cm-tab-id="table"',
            'data-block-id="schema_chart"',
            'data-block-id="schema_table"',
            "Wire JSON sent to",
            "Full spec JSON",
            "All defaults resolved",
            "&quot;id&quot;: &quot;schema_renderer&quot;",
            "Typed spec",
            "Where each tab gets its values",
            "schema_table.rows + schema_table.columns",
            "schema_table.rows + schema_table.columns",
            'data-block-id="schema_header"',
            'data-block-id="schema_toolbar"',
            'class="cm-export-btn cm-export-btn--pdf"',
            'class="cm-export-btn cm-export-btn--xlsx"',
            'id="col-selector-btn-schema_table"',
            'data-filter-id="schema_state_filter"',
            'class="schema-json-expand"',
            "AI analytics assistant",
            "MCP or external producer",
        ):
            self.assertIn(text, html)

    def test_fragment_lazy_form_and_export_routes(self) -> None:
        fragment = self.client.get("/filters/fragment/?status=shipped")
        self.assertEqual(fragment.status_code, 200)
        self.assertIn('data-filter-param="region"', fragment.content.decode())
        lazy = self.client.get(
            "/grid/lazy/?page=demo-composition&block_id=composition_kpi"
        )
        self.assertEqual(lazy.status_code, 200)
        self.assertIn("composition_kpi", lazy.content.decode())
        self.assertEqual(
            self.client.post(
                "/workflows/edit/1/",
                data='{"status": "shipped"}',
                content_type="application/json",
            ).json()["status"],
            "ok",
        )
        self.assertEqual(
            self.client.get("/grid/export/pdf/?builder=sales_dashboard").status_code,
            200,
        )
        self.assertEqual(
            self.client.get("/grid/export/xlsx/?builder=sales_dashboard").status_code,
            200,
        )
        self.assertEqual(
            self.client.get("/grid/export/pdf/?builder=sales_grid&region=West").status_code,
            200,
        )
        self.assertEqual(
            self.client.get("/grid/export/xlsx/?builder=schema_renderer&state=Ready").status_code,
            200,
        )
        self.assertEqual(
            self.client.get("/grid/export/pdf/?builder=example_dashboard").status_code,
            200,
        )

    def test_components_catalogue_and_example_dashboard_render_distinct_live_surfaces(self) -> None:
        components = self.client.get("/").content.decode()
        for slug in (
            "tables", "ag-grid", "columns", "currency-formatting", "column-filters", "pagination", "column-settings", "tree",
            "toolbar", "toolbar-inline", "toolbar-panel", "smart-search", "saved-searches", "exports", "toolbar-icons",
            "filters", "kpi-cards", "charts", "layout", "inline-edit", "gallery",
        ):
            page = self.client.get(f"/elements/{slug}/")
            self.assertEqual(page.status_code, 200, slug)
            self.assertIn("How it works", page.content.decode())
            self.assertIn("Minimal Python contract", page.content.decode())

        currency = self.client.get("/elements/currency-formatting/").content.decode()
        for value in (
            "1 234,50 ₴",
            "$1,234.50",
            "1.234,50 €",
            "¥1,235",
            "1 234,50",
            "Rejected text",
            "Not supplied",
        ):
            self.assertIn(value, currency)
        self.assertIn("de-DE", currency)

        localized_currency = self.client.get(
            "/elements/currency-formatting/", HTTP_ACCEPT_LANGUAGE="uk"
        ).content.decode()
        self.assertIn("Форматування валют", localized_currency)
        self.assertIn("de-DE", localized_currency)
        self.assertIn("Прокрутіть горизонтально, щоб побачити всі вісім прикладів валют.", localized_currency)

        tree = self.client.get("/elements/tree/").content.decode()
        self.assertIn('data-cm-nav-tree="taxonomy_tree"', tree)
        self.assertIn("Wireless Mouse 1", tree)
        self.assertIn("GridViewNav renders", tree)

        catalog = self.client.get("/products/").content.decode()
        self.assertIn('data-area-id="catalog_filters_area"', catalog)
        self.assertIn('data-area-id="catalog_details_area"', catalog)
        localized_catalog = self.client.get("/products/", HTTP_ACCEPT_LANGUAGE="uk").content.decode()
        self.assertIn("Каталог товарів", localized_catalog)
        self.assertIn("Wireless Mouse 1", localized_catalog)
        localized_product_tree = self.client.get("/product-tree/", HTTP_ACCEPT_LANGUAGE="uk").content.decode()
        self.assertIn("Дерево товарів", localized_product_tree)

        localized_tree = self.client.get("/elements/tree/", HTTP_ACCEPT_LANGUAGE="uk").content.decode()
        self.assertIn("Дерево товарів", localized_tree)
        
        toolbar_page = self.client.get("/elements/toolbar/").content.decode()
        self.assertIn("controls-reference-section", toolbar_page)
        self.assertIn("controls-reference-list", toolbar_page)
        self.assertIn("Smart Search Input &amp; Evaluator", toolbar_page)
        self.assertIn("Bookmark Query (🔖)", toolbar_page)
        self.assertIn("PDF Document Export Action (📄)", toolbar_page)
        self.assertIn("Excel Spreadsheet (.xlsx) Export Action (📊)", toolbar_page)
        self.assertIn("Column Settings Gear Modal (⚙️)", toolbar_page)
        self.assertIn("search-rules-table", toolbar_page)
        self.assertIn("Numeric comparisons", toolbar_page)

        self.assertIn('/elements/tables/', components)
        self.assertIn('/example/', components)
        self.assertIn('/schema/', components)
        self.assertIn('/install/', components)
        self.assertIn('/products/', components)
        self.assertIn('/product-tree/', components)
        example = self.client.get("/example/?region=West&status=shipped").content.decode()
        for block_id in (
            "orders_kpi",
            "orders_toolbar",
            "example_orders",
            "orders_status_chart",
            "analytics_toolbar",
            "example_worklist",
            "analytics_trend_chart",
            "analytics_kpi",
            "stock_by_category",
        ):
            self.assertIn(f'data-block-id="{block_id}"', example)
        self.assertTrue(load_example_dashboard(self.client.get("/example/").wsgi_request).spec.id)

    def test_simple_and_ag_grid_settings_use_the_portaled_runtime_contract(
        self,
    ) -> None:
        for path, table_id in (
            ("/simple/", "products_table"),
            ("/data-grid/", "sales_grid_table"),
        ):
            html = self.client.get(path).content.decode()
            self.assertIn(f'id="col-selector-btn-{table_id}"', html)
            self.assertIn(f'id="col-selector-panel-{table_id}"', html)
            self.assertIn("cm-col-selector-backdrop", html)

    def test_i18n_language_switching_renders_ukrainian(self) -> None:
        # Default English
        res_en = self.client.get("/")
        self.assertIn("Home", res_en.content.decode())
        self.assertIn("Examples", res_en.content.decode())
        self.assertIn("Elements", res_en.content.decode())
        self.assertIn("Declarative, typed UI for data-heavy applications", res_en.content.decode())

        # Switch to Ukrainian via django_language cookie
        self.client.cookies["django_language"] = "uk"
        
        # 1. Homepage in Ukrainian
        res_uk = self.client.get("/")
        content_uk = res_uk.content.decode()
        self.assertIn("Головна", content_uk)
        self.assertIn("Приклади", content_uk)
        self.assertIn("Елементи", content_uk)
        self.assertIn("Декларативний, типізований UI для додатків із великими обсягами даних", content_uk)
        self.assertIn("Чисті архітектурні межі", content_uk)
        self.assertIn("Жодного шаблонного UI-коду", content_uk)
        self.assertIn("Табличні бекенди", content_uk)

        # 2. Elements page in Ukrainian
        elem_uk = self.client.get("/elements/toolbar/").content.decode()
        self.assertIn("Каталог елементів", elem_uk)
        self.assertIn("Будівельні блоки", elem_uk)
        self.assertIn("Живий попередній перегляд", elem_uk)
        self.assertIn("Як це працює", elem_uk)
        self.assertIn("Мінімальний контракт Python", elem_uk)
        self.assertIn("Поле розумного пошуку та обчислення", elem_uk)
        self.assertIn("Довідник контролів та дій панелі інструментів", elem_uk)
        self.assertIn("Зона відповідальності хост-додатку", elem_uk)
        self.assertIn("Зона відповідальності GridViewSpec", elem_uk)

        # 3. Schema Renderer in Ukrainian
        schema_uk = self.client.get("/schema/").content.decode()
        self.assertIn("Рендерер схем та компілятор A2UI", schema_uk)
        self.assertIn("4-етапний конвеєр виконання", schema_uk)
        self.assertIn("Вхідний JSON", schema_uk)
        self.assertIn("Повний JSON специфікації", schema_uk)

        # 4. MCP page in Ukrainian
        mcp_uk = self.client.get("/mcp/").content.decode()
        self.assertIn("Сервер Model Context Protocol (MCP)", mcp_uk)
        self.assertIn("Доступні інструменти MCP", mcp_uk)
        self.assertIn("Каталог компонентів", mcp_uk)

        # 5. Example dashboard & simple table in Ukrainian
        example_uk = self.client.get("/example/").content.decode()
        self.assertIn("Фінансовий SaaS дашборд", example_uk)
        self.assertIn("Візуальні тренди ECharts", example_uk)
        self.assertIn("Хост-додаток (Ваш бекенд Django)", example_uk)
        self.assertIn("GridViewSpec (Декларативний шар UI)", example_uk)

        simple_uk = self.client.get("/simple/").content.decode()
        self.assertIn("Проста таблиця та розумний пошук", simple_uk)
        self.assertIn("Розумний пошуковий запит", simple_uk)
        self.assertIn("Модальне вікно налаштування колонок", simple_uk)

        # 6. Info Blocks, Cards, Actions, and Layout guide in Ukrainian
        info_uk = self.client.get("/elements/info-blocks/").content.decode()
        self.assertIn("Інфо-плашки та сповіщення", info_uk)
        self.assertIn("Семантичні плашки сповіщень та банери", info_uk)

        cards_uk = self.client.get("/elements/cards/").content.decode()
        self.assertIn("Картки та статус", cards_uk)
        self.assertIn("Стилі представлення карток", cards_uk)

        actions_uk = self.client.get("/elements/actions/").content.decode()
        self.assertIn("Панелі дій та модальні вікна", actions_uk)
        self.assertIn("Типи дій та тригери", actions_uk)

        layout_uk = self.client.get("/elements/layout/").content.decode()
        self.assertIn("Двигун розмітки та дерево областей", layout_uk)
        self.assertIn("Як збирається розмітка в GridViewSpec", layout_uk)
        self.assertIn("Візуальна діаграма ієрархії", layout_uk)
        self.assertIn("Порівняння 5 типів областей", layout_uk)
        self.assertIn("Готові продакшн-рецепти розмітки на Python", layout_uk)
