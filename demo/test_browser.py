"""Browser regression for the package-owned column-settings lifecycle."""

from __future__ import annotations

from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from selenium import webdriver
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait


class ColumnSettingsBrowserTests(StaticLiveServerTestCase):
    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        options = Options()
        options.add_argument("--headless=new")
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--window-size=1440,1000")
        cls.browser = webdriver.Chrome(options=options)
        cls.wait = WebDriverWait(cls.browser, 10)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.browser.quit()
        super().tearDownClass()

    def setUp(self) -> None:
        self.browser.set_window_size(1440, 1000)
        self.browser.get(self.live_server_url)
        self.browser.delete_all_cookies()
        self.browser.execute_script("localStorage.clear(); sessionStorage.clear();")

    def _panel_is_visible(self, table_id: str) -> bool:
        panel = self.browser.find_element(By.ID, f"col-selector-panel-{table_id}")
        return "is-hidden" not in panel.get_attribute("class")

    @staticmethod
    def _column_label(browser: webdriver.Chrome, label: str):
        for item in browser.find_elements(
            By.CSS_SELECTOR, ".cm-col-settings-chip-label"
        ):
            if item.get_attribute("textContent") == label:
                return item
        return False

    @staticmethod
    def _column_is_hidden_in_settings_panel(
        browser: webdriver.Chrome, table_id: str, column_id: str
    ) -> bool:
        chip = browser.find_element(
            By.CSS_SELECTOR,
            f"#col-checkboxes-{table_id} [data-cm-column-key='{column_id}']",
        )
        return "is-off" in chip.get_attribute("class")

    def test_ag_grid_date_formatter_uses_the_declared_locale(self) -> None:
        self.browser.get(f"{self.live_server_url}/data-grid/")
        date_cell = self.wait.until(
            lambda browser: next(
                (
                    cell
                    for cell in browser.find_elements(By.CSS_SELECTOR, '.ag-cell[col-id="date"]')
                    if cell.text.strip()
                ),
                False,
            )
        )
        self.assertRegex(date_cell.text, r"^06/\d{2}/2026$")
        self.browser.execute_script(
            "const host = window.GridView.byId.get('sales_grid_table');"
            "const rowIndex = Number(arguments[0].closest('.ag-row').getAttribute('row-index'));"
            "const row = host.gridApi.getDisplayedRowAtIndex(rowIndex);"
            "row.setDataValue('date', 'not-a-date');"
            "host.gridApi.refreshCells({ rowNodes: [row], columns: ['date'], force: true });",
            date_cell,
        )
        fallback_cell = self.wait.until(
            lambda browser: next(
                (
                    cell
                    for cell in browser.find_elements(By.CSS_SELECTOR, '.ag-cell[col-id="date"]')
                    if cell.text.strip() == "<invalid date>"
                ),
                False,
            )
        )
        self.assertFalse(fallback_cell.find_elements(By.CSS_SELECTOR, "invalid"))

    def test_host_controls_meet_touch_targets_and_nav_disclosure_is_accessible(self) -> None:
        self.browser.set_window_size(390, 844)
        self.browser.get(f"{self.live_server_url}/")
        home_sizes = self.browser.execute_script(
            "const box = selector => { const r = document.querySelector(selector).getBoundingClientRect(); return [r.width, r.height]; };"
            "return {theme: box('#theme-toggle'), copy: box('.copy-btn')};"
        )
        self.assertGreaterEqual(home_sizes["theme"][0], 44)
        self.assertGreaterEqual(home_sizes["theme"][1], 44)
        self.assertGreaterEqual(home_sizes["copy"][0], 44)
        self.assertGreaterEqual(home_sizes["copy"][1], 44)

        self.browser.get(f"{self.live_server_url}/schema/")
        expand_size = self.browser.execute_script(
            "const r = document.querySelector('.schema-json-expand').getBoundingClientRect();"
            "return [r.width, r.height];"
        )
        self.assertGreaterEqual(expand_size[0], 44)
        self.assertGreaterEqual(expand_size[1], 44)

        self.browser.get(f"{self.live_server_url}/example/")
        trigger = self.browser.find_element(
            By.CSS_SELECTOR, 'button.element-nav-mobile-bar[aria-controls="examples-nav-content"]'
        )
        self.assertEqual(trigger.tag_name, "button")
        self.assertEqual(trigger.get_attribute("aria-expanded"), "false")
        trigger.send_keys(Keys.SPACE)
        self.wait.until(lambda _: trigger.get_attribute("aria-expanded") == "true")
        content = self.browser.find_element(By.ID, "examples-nav-content")
        self.assertTrue(content.is_displayed())
        trigger.send_keys(Keys.ENTER)
        self.wait.until(lambda _: trigger.get_attribute("aria-expanded") == "false")
        self.assertFalse(content.is_displayed())

    def test_reduced_motion_keeps_host_state_changes_instant(self) -> None:
        self.browser.execute_cdp_cmd(
            "Emulation.setEmulatedMedia",
            {"features": [{"name": "prefers-reduced-motion", "value": "reduce"}]},
        )
        try:
            self.browser.get(f"{self.live_server_url}/elements/tables/")
            durations = self.browser.execute_script(
                "return getComputedStyle(document.querySelector('.inspector-tab')).transitionDuration;"
            )
            self.assertTrue(all(float(value.removesuffix("s")) == 0 for value in durations.split(",")))
        finally:
            self.browser.execute_cdp_cmd("Emulation.setEmulatedMedia", {"features": []})

    def _exercise_settings(
        self, path: str, table_id: str, column_id: str, column_label: str
    ) -> None:
        self.browser.get(f"{self.live_server_url}{path}")
        if path == "/data-grid/":
            self.wait.until(
                lambda browser: "Mouse" in browser.find_element(
                    By.CSS_SELECTOR, ".cm-ag-grid-root"
                ).text
            )
        button = self.wait.until(
            lambda browser: browser.find_element(By.ID, f"col-selector-btn-{table_id}")
        )
        button.click()
        self.wait.until(lambda _: self._panel_is_visible(table_id))

        product = self.wait.until(
            lambda browser: self._column_label(browser, column_label)
        )
        product.click()
        self.wait.until(
            lambda browser: self._column_is_hidden_in_settings_panel(browser, table_id, column_id)
        )

        self.browser.refresh()
        self.wait.until(
            lambda browser: browser.find_element(By.ID, f"col-selector-btn-{table_id}")
        ).click()
        self.wait.until(lambda _: self._panel_is_visible(table_id))
        self.wait.until(
            lambda browser: self._column_is_hidden_in_settings_panel(browser, table_id, column_id)
        )
        self.browser.find_element(By.TAG_NAME, "body").send_keys(Keys.ESCAPE)
        self.wait.until(lambda _: not self._panel_is_visible(table_id))

        self.browser.find_element(By.ID, f"col-selector-btn-{table_id}").click()
        self.wait.until(lambda _: self._panel_is_visible(table_id))
        self.browser.find_element(
            By.CSS_SELECTOR, f"#col-selector-panel-{table_id} .cm-col-selector-close"
        ).click()
        self.wait.until(lambda _: not self._panel_is_visible(table_id))

    def test_simple_table_settings_modal_persists_and_dismisses(self) -> None:
        self._exercise_settings("/simple/", "products_table", "name", "Product")

    def test_simple_table_drag_reorder_columns(self) -> None:
        self.browser.get(f"{self.live_server_url}/simple/")
        self.wait.until(
            lambda browser: browser.find_element(By.ID, "col-selector-btn-products_table")
        ).click()
        self.wait.until(lambda _: self._panel_is_visible("products_table"))
        pills = self.wait.until(
            lambda browser: browser.find_elements(
                By.CSS_SELECTOR, "#col-order-list-products_table .cm-col-order-pill"
            )
        )
        self.assertGreater(len(pills), 1)
        first_col = pills[0].get_attribute("data-colid")
        second_col = pills[1].get_attribute("data-colid")
        # Reorder via drag & drop or Sortable event
        from selenium.webdriver.common.action_chains import ActionChains
        ActionChains(self.browser).click_and_hold(pills[0]).move_to_element(pills[1]).move_by_offset(20, 0).release().perform()
        self.wait.until(
            lambda browser: [
                pill.get_attribute("data-colid")
                for pill in browser.find_elements(
                    By.CSS_SELECTOR, "#col-order-list-products_table .cm-col-order-pill"
                )
            ][:2]
            == [second_col, first_col]
        )
        # Close modal
        self.browser.find_element(
            By.CSS_SELECTOR, "#col-selector-panel-products_table .cm-col-selector-close"
        ).click()
        self.wait.until(lambda _: not self._panel_is_visible("products_table"))

    def test_ag_grid_settings_modal_persists_and_dismisses(self) -> None:
        self.browser.get(f"{self.live_server_url}/data-grid/")
        self.wait.until(
            lambda browser: "Mouse" in browser.find_element(By.CSS_SELECTOR, ".cm-ag-grid-root").text
        )
        self._exercise_settings("/data-grid/", "sales_grid_table", "product", "Product")

    def test_ag_grid_host_page_state_persists_and_resets(self) -> None:
        self.browser.get(f"{self.live_server_url}/data-grid/")
        self.browser.refresh()
        toggle = self.wait.until(
            lambda browser: browser.find_element(By.CSS_SELECTOR, "[data-page-state-toggle]")
        )
        toggle.click()
        width = self.browser.find_element(By.CSS_SELECTOR, "[data-page-state-width]")
        self.browser.execute_script(
            "arguments[0].value = '480';"
            "arguments[0].dispatchEvent(new Event('input', { bubbles: true }));",
            width,
        )
        self.browser.refresh()
        inspector = self.wait.until(
            lambda browser: browser.find_element(By.CSS_SELECTOR, "[data-page-state-inspector]")
        )
        self.assertTrue(inspector.is_displayed())
        self.assertEqual(inspector.value_of_css_property("width"), "480px")
        self.browser.find_element(By.CSS_SELECTOR, "[data-page-state-reset]").click()
        self.assertFalse(inspector.is_displayed())

    def test_ag_grid_named_preset_restores_host_inspector_state(self) -> None:
        self.browser.get(f"{self.live_server_url}/data-grid/")
        self.wait.until(
            lambda browser: browser.find_element(By.ID, "col-selector-btn-sales_grid_table")
        ).click()
        self.wait.until(
            lambda browser: "Preset layout hooks are ready"
            in browser.find_element(By.CSS_SELECTOR, "[data-page-state-preset-status]").text
        )
        result = self.browser.execute_script(
            "const toggle = document.querySelector('[data-page-state-toggle]');"
            "const width = document.querySelector('[data-page-state-width]');"
            "const changeWidth = value => { width.value = String(value); width.dispatchEvent(new Event('input', { bubbles: true })); };"
            "toggle.click(); changeWidth(470);"
            "const settings = window.GridView.byId.get('sales_grid_table')._colSettings;"
            "settings.savePreset('Host inspector test');"
            "toggle.click(); changeWidth(300);"
            "settings.applyPreset('Host inspector test');"
            "return { open: !document.querySelector('[data-page-state-inspector]').hidden,"
            " width: document.querySelector('[data-page-state-inspector]').style.width };"
        )
        self.assertTrue(result["open"])
        self.assertEqual(result["width"], "470px")

    def test_ag_grid_quick_filter_typing_reloads_without_error(self) -> None:
        self.browser.get(f"{self.live_server_url}/data-grid/")
        self.wait.until(
            lambda browser: "Mouse" in browser.find_element(By.CSS_SELECTOR, ".cm-ag-grid-root").text
        )
        search = self.wait.until(
            lambda browser: browser.find_element(By.CSS_SELECTOR, "[data-cm-toolbar-search]")
        )
        search.send_keys("Keyboard")
        self.wait.until(
            lambda browser: "Keyboard" in browser.find_element(By.CSS_SELECTOR, ".cm-ag-grid-root").text
            and "Hub" not in browser.find_element(By.CSS_SELECTOR, ".cm-ag-grid-root").text
        )

    def test_mobile_toolbar_single_row_and_filters_dropdown(self) -> None:
        self.browser.set_window_size(375, 667)
        try:
            self.browser.get(f"{self.live_server_url}/data-grid/")
            toggle = self.wait.until(
                lambda browser: browser.find_element(By.CSS_SELECTOR, "[data-cm-filters-toggle]")
            )
            self.assertTrue(toggle.is_displayed())
            center = self.browser.find_element(By.CSS_SELECTOR, ".cm-toolbar-center")
            self.assertFalse(center.is_displayed())
            toggle.click()
            self.wait.until(lambda _: center.is_displayed())

            # Check title is properly translated
            title = center.find_element(By.CSS_SELECTOR, ".cm-toolbar-filters-mobile-title").text
            self.assertIn(title, ("Фільтри", "Filters"))

            # Check multiselect panel opens right below trigger, not at bottom of window
            trigger = center.find_element(By.CSS_SELECTOR, ".cm-multiselect-trigger")
            trigger.click()
            panel = self.wait.until(
                lambda _: center.find_element(By.CSS_SELECTOR, ".cm-multiselect-panel")
            )
            self.assertTrue(panel.is_displayed())
            self.assertGreaterEqual(panel.location["y"], trigger.location["y"])
            self.assertLessEqual(panel.location["y"] - trigger.location["y"], 50)

            # Test close button
            close_btn = center.find_element(By.CSS_SELECTOR, "[data-cm-filters-close]")
            close_btn.click()
            self.wait.until(lambda _: not center.is_displayed())

            # Re-open and test reset button
            toggle.click()
            self.wait.until(lambda _: center.is_displayed())
            trigger.click()
            panel = self.wait.until(
                lambda _: center.find_element(By.CSS_SELECTOR, ".cm-multiselect-panel")
            )
            east_option = panel.find_element(By.CSS_SELECTOR, "input[value='East']")
            east_option.click()

            reset_btn = self.wait.until(
                lambda browser: browser.find_element(By.CSS_SELECTOR, ".cm-toolbar-clear-all:not(.is-hidden)")
            )
            self.assertTrue(reset_btn.is_displayed())
            reset_btn.click()
            self.wait.until(
                lambda browser: len(browser.find_elements(By.CSS_SELECTOR, ".cm-toolbar-clear-all:not(.is-hidden)")) == 0
            )
        finally:
            self.browser.set_window_size(1400, 900)

    def test_ag_grid_loads_a_later_infinite_scroll_block(self) -> None:
        self.browser.get(f"{self.live_server_url}/data-grid/")
        viewport = self.wait.until(
            lambda browser: browser.find_element(By.CSS_SELECTOR, ".ag-body-viewport")
        )
        self.wait.until(
            lambda browser: "Mouse" in browser.find_element(By.CSS_SELECTOR, ".cm-ag-grid-root").text
        )
        self.wait.until(
            lambda browser: len(
                browser.find_elements(By.CSS_SELECTOR, 'link[data-cm-ag-grid-asset="1"]')
            )
            == 3
        )
        self.browser.execute_script(
            "arguments[0].scrollTop = arguments[0].scrollHeight;", viewport
        )

        def has_later_block(browser: webdriver.Chrome) -> bool:
            starts = browser.execute_script(
                "return performance.getEntriesByType('resource')"
                ".map((entry) => entry.name)"
                ".filter((name) => name.includes('/data-grid/rows/'))"
                ".map((name) => new URL(name).searchParams.get('startRow'));"
            )
            return any(start is not None and int(start) > 0 for start in starts)

        self.wait.until(has_later_block)

    def test_ag_grid_region_set_filter_reloads_rows_and_exposes_exports(self) -> None:
        self.browser.get(f"{self.live_server_url}/data-grid/")
        self.wait.until(
            lambda browser: "Mouse" in browser.find_element(By.CSS_SELECTOR, ".cm-ag-grid-root").text
        )
        self.assertEqual(
            len(self.browser.find_elements(By.CSS_SELECTOR, ".cm-export-btn--pdf")), 1
        )
        region = self.browser.find_element(By.CSS_SELECTOR, '[data-filter-id="region"]')
        self.assertEqual(region.get_attribute("data-filter-type"), "multiselect")
        region.find_element(By.CSS_SELECTOR, ".cm-multiselect-trigger").click()
        self.assertFalse(region.find_elements(By.CSS_SELECTOR, "[data-cm-multiselect-apply]"))
        self.assertFalse(region.find_elements(By.CSS_SELECTOR, "[data-cm-multiselect-clear]"))
        region.find_element(By.CSS_SELECTOR, 'input[value="West"]').find_element(By.XPATH, "..").click()
        self.wait.until(lambda browser: "region=West" in browser.current_url)
        self.wait.until(
            lambda browser: any(
                "region=West" in entry["name"]
                for entry in browser.execute_script(
                    "return performance.getEntriesByType('resource').map((entry) => ({name: entry.name}));"
                )
                if "/data-grid/rows/" in entry["name"]
            )
        )
        self.wait.until(
            lambda browser: "West" in browser.find_element(By.CSS_SELECTOR, ".cm-ag-grid-root").text
            and "East" not in browser.find_element(By.CSS_SELECTOR, ".cm-ag-grid-root").text
        )

    def test_theme_toggle_persists_in_browser_storage(self) -> None:
        self.browser.get(f"{self.live_server_url}/simple/")
        button = self.browser.find_element(By.ID, "theme-toggle")
        button.click()
        self.wait.until(
            lambda browser: browser.execute_script(
                "return document.documentElement.dataset.theme === 'dark'"
            )
        )
        self.browser.refresh()
        self.wait.until(
            lambda browser: browser.execute_script(
                "return localStorage.getItem('grid-view-spec-demo-theme') === 'dark'"
            )
        )
        self.browser.find_element(By.CSS_SELECTOR, '.site-nav a[href="/elements/tables/"]').click()
        self.wait.until(
            lambda browser: browser.execute_script(
                "return document.documentElement.dataset.theme === 'dark'"
            )
        )

    def test_header_centers_navigation_and_exposes_an_icon_theme_toggle(self) -> None:
        self.browser.get(f"{self.live_server_url}/schema/")
        metrics = self.browser.execute_script(
            "const header = document.querySelector('.site-header').getBoundingClientRect();"
            "const nav = document.querySelector('.site-nav').getBoundingClientRect();"
            "return { headerCenter: header.left + header.width / 2, navCenter: nav.left + nav.width / 2,"
            "  icons: document.querySelectorAll('#theme-toggle svg').length,"
            "  label: document.querySelector('#theme-toggle').getAttribute('aria-label') };"
        )
        self.assertLess(abs(metrics["headerCenter"] - metrics["navCenter"]), 2)
        self.assertEqual(metrics["icons"], 2)
        self.assertIn("theme", metrics["label"])

    def test_components_catalogue_sidebar_moves_to_the_live_section(self) -> None:
        self.browser.get(f"{self.live_server_url}/elements/tables/")
        sidebar = self.browser.find_element(By.CSS_SELECTOR, ".element-nav")
        groups = self.browser.execute_script(
            "return [...arguments[0].querySelectorAll('p')].map((item) => item.textContent.trim());",
            sidebar,
        )
        self.assertEqual(groups.count("Tables"), 1)
        self.assertTrue(any("Toolbar" in g for g in groups))
        wrapper = self.browser.find_element(By.CSS_SELECTOR, ".element-docs .demo-render-wrapper")
        self.assertNotEqual(wrapper.value_of_css_property("padding-top"), "0px")
        link = self.wait.until(
            lambda browser: browser.find_element(
                By.CSS_SELECTOR, '.element-nav a[href="/elements/ag-grid/"]'
            )
        )
        link.click()
        self.wait.until(lambda browser: "/elements/ag-grid/" in browser.current_url)
        heading = self.browser.find_element(By.CSS_SELECTOR, ".element-docs h2")
        self.assertEqual(heading.text, "AG Grid")

    def test_client_search_clear_and_saved_empty_state(self) -> None:
        self.browser.get(f"{self.live_server_url}/elements/toolbar/")
        search = self.browser.find_element(By.CSS_SELECTOR, "input[data-cm-search-backend=client]")
        row_selector = "#block-fleet_table .cm-row:not([hidden])"
        initial_count = len(self.browser.find_elements(By.CSS_SELECTOR, row_selector))
        search.send_keys("zz-no-fleet-match")
        filtered_count = len(self.browser.find_elements(By.CSS_SELECTOR, row_selector))
        clear = self.browser.find_element(By.CSS_SELECTOR, ".cm-toolbar-search-clear")
        x_was_visible = clear.is_displayed()
        if x_was_visible:
            clear.click()
        query = search.get_attribute("value")
        restored_count = len(self.browser.find_elements(By.CSS_SELECTOR, row_selector))
        self.browser.find_element(By.ID, "cm-saved-searches-btn-fleet_toolbar").click()
        empty = self.browser.find_element(By.CSS_SELECTOR, ".cm-toolbar-search-saved-empty")
        empty_visible = self.wait.until(lambda _: empty.is_displayed())
        font_size = float(empty.value_of_css_property("font-size").removesuffix("px"))
        self.assertEqual(
            (filtered_count, empty_visible and font_size <= 12,
             x_was_visible, query, restored_count),
            (0, True, True, "", initial_count),
        )

    def test_column_settings_drawer_tab_exposes_columns(self) -> None:
        self.browser.get(f"{self.live_server_url}/elements/column-settings/")
        panel = self.browser.find_element(By.CSS_SELECTOR, "aside.cm-filter-drawer-panel")
        self.wait.until(lambda _: panel.is_displayed())
        tab = panel.find_element(By.CSS_SELECTOR, "[data-cm-filter-drawer-tab=settings]")
        tab.click()
        control = panel.find_element(By.CSS_SELECTOR, ".cm-col-settings-chip-label")
        self.assertTrue(control.is_displayed())

    def test_actions_alert_and_toast_buttons_emit_notices(self) -> None:
        self.browser.get(f"{self.live_server_url}/elements/actions/")
        exports = self.browser.find_elements(By.CSS_SELECTOR, 'a[data-action-id="export_pdf"]')
        icon = exports[0].find_elements(By.CSS_SELECTOR, "svg") if exports else []
        observed = [bool(icon and icon[0].is_displayed()), bool(
            exports and (exports[0].get_attribute("aria-label") or exports[0].get_attribute("title"))
        )]
        for action, tone in (("demo-alert-interceptor", "error"), ("demo-push-toast", "success")):
            buttons = self.browser.find_elements(By.CSS_SELECTOR, f'[data-cm-action="{action}"]')
            visible = False
            if buttons:
                buttons[0].click()
                visible = self.wait.until(lambda browser, selected_tone=tone: any(
                    toast.is_displayed()
                    for toast in browser.find_elements(
                        By.CSS_SELECTOR, f".cm-toast-{selected_tone}"
                    )
                ))
            observed.append(visible)
        self.assertEqual(observed, [True, True, True, True])

    def test_simple_table_smart_search_reloads_the_host_result_set(self) -> None:
        self.browser.get(f"{self.live_server_url}/simple/")
        search = self.browser.find_element(By.CSS_SELECTOR, "[data-cm-toolbar-search]")
        search.send_keys("mouse 1")
        self.wait.until(
            lambda browser: "q=mouse+1" in browser.current_url
            or "q=mouse%201" in browser.current_url
        )
        source = self.browser.page_source
        self.assertIn("A-100-1", source)
        self.assertNotIn("B-220-1", source)

    def test_example_dashboard_global_search_rebuilds_its_analytics_section(self) -> None:
        self.browser.get(f"{self.live_server_url}/example/")
        search = self.browser.find_element(
            By.CSS_SELECTOR,
            '#cm-spec-example_analytics_section [data-cm-toolbar-search]',
        )
        search.send_keys("mouse")
        self.wait.until(
            lambda browser: "q=mouse" in browser.current_url
        )
        self.wait.until(
            lambda browser: "Mouse" in browser.find_element(By.ID, "block-example_worklist").text
        )
        self.assertNotIn("Hub", self.browser.find_element(By.ID, "block-example_worklist").text)
        self.assertEqual(
            self.browser.execute_script(
                "return JSON.parse(document.querySelector('[data-cm-chart-id=orders_trend]').dataset.cmChartConfig).title;"
            ),
            "Order value by date",
        )

    def test_example_dashboard_binds_each_visual_to_its_own_row_slice(self) -> None:
        self.browser.get(f"{self.live_server_url}/example/")
        orders_table = self.wait.until(
            lambda browser: browser.find_element(By.ID, "block-example_orders")
        )
        self.wait.until(
            lambda _: len(orders_table.find_elements(By.CSS_SELECTOR, ".cm-row")) == 10
        )
        table_metrics = self.browser.execute_script(
            "const block = document.getElementById('block-example_orders');"
            "const table = block.querySelector('table');"
            "const shell = block.querySelector('.cm-table-shell');"
            "return {block: getComputedStyle(block).display, shell: getComputedStyle(shell).display, "
            "table: getComputedStyle(table).display, blockHeight: block.getBoundingClientRect().height, "
            "shellHeight: shell.getBoundingClientRect().height, tableHeight: table.getBoundingClientRect().height};"
        )
        self.assertGreater(orders_table.size["height"], 100, table_metrics)

        donut_data = self.wait.until(
            lambda browser: browser.execute_script(
                "const root = document.querySelector('[data-cm-chart-id=status_mix] [data-cm-chart-root]');"
                "const chart = root && root._cmChartInstance;"
                "return chart ? chart.getOption().series[0].data.map(({name, value}) => ({name, value})) : null;"
            )
        )
        self.assertEqual(
            donut_data,
            [{"name": "shipped", "value": 58}, {"name": "pending", "value": 19}],
        )

        trend_values = self.browser.execute_script(
            "const root = document.querySelector('[data-cm-chart-id=orders_trend] [data-cm-chart-root]');"
            "const chart = root && root._cmChartInstance;"
            "return chart ? chart.getOption().series[0].data : null;"
        )
        self.assertIsNotNone(trend_values)
        self.assertEqual(len(trend_values), 10, trend_values)
        self.assertTrue(all(value > 0 for value in trend_values), trend_values)

        kpi_values = self.browser.execute_script(
            "return [...document.querySelectorAll('#block-analytics_kpi .cm-kpi-value')]"
            ".map((node) => node.textContent.trim());"
        )
        self.assertEqual(kpi_values, ["4 360", "10", "77", "436"])

    def test_example_dashboard_local_search_filters_its_table_and_donut(self) -> None:
        self.browser.get(f"{self.live_server_url}/example/")
        search = self.browser.find_element(
            By.CSS_SELECTOR,
            '#cm-spec-example_orders_section [data-cm-toolbar-search]',
        )
        search.send_keys("mouse")
        self.wait.until(
            lambda browser: len(
                browser.find_elements(
                    By.CSS_SELECTOR,
                    "#block-example_orders .cm-row:not([hidden])",
                )
            )
            == 2
        )
        donut_data = self.browser.execute_script(
            "const root = document.querySelector('[data-cm-chart-id=status_mix] [data-cm-chart-root]');"
            "return root._cmChartInstance.getOption().series[0].data.map(({name, value}) => ({name, value}));"
        )
        chart_state = self.browser.execute_script(
            "const wrap = document.querySelector('[data-cm-chart-id=status_mix]');"
            "const table = document.querySelector('#cm-table-example_orders [data-cm-table]');"
            "return {rows: wrap.dataset.cmChartRows, ready: wrap.dataset.cmChartReady, "
            "source: JSON.parse(wrap.dataset.cmChartConfig).dataSource, "
            "chartRows: table.querySelectorAll('[data-cm-chart-row]').length, "
            "chartApi: Boolean(window.GridView && window.GridView.Charts)};"
        )
        self.assertEqual(donut_data, [{"name": "shipped", "value": 32}], chart_state)

    def test_example_dashboard_status_filter_filters_the_local_table(self) -> None:
        self.browser.get(f"{self.live_server_url}/example/")
        widget = self.browser.find_element(
            By.CSS_SELECTOR,
            '#cm-spec-example_orders_section [data-filter-id="orders_status"]',
        )
        widget.find_element(By.CSS_SELECTOR, ".cm-multiselect-trigger").click()
        widget.find_element(By.CSS_SELECTOR, 'input[value="pending"]').click()
        self.wait.until(
            lambda browser: len(
                browser.find_elements(
                    By.CSS_SELECTOR,
                    "#block-example_orders .cm-row:not([hidden])",
                )
            )
            == 3
        )
        clear = self.wait.until(
            lambda browser: browser.find_element(
                By.CSS_SELECTOR,
                '#block-orders_toolbar .cm-toolbar-clear-all:not(.is-hidden)',
            )
        )
        self.assertTrue(clear.is_displayed())
        clear.click()
        self.wait.until(
            lambda browser: len(
                browser.find_elements(
                    By.CSS_SELECTOR,
                    "#block-example_orders .cm-row:not([hidden])",
                )
            )
            == 10
        )

    def test_filter_lab_applies_checkbox_changes_immediately_without_multiselect_actions(self) -> None:
        self.browser.get(f"{self.live_server_url}/filters/")
        main = self.browser.find_element(By.ID, "main-content")
        widget = self.browser.find_element(By.CSS_SELECTOR, '[data-filter-id="region"]')
        widget.find_element(By.CSS_SELECTOR, ".cm-multiselect-trigger").click()
        self.assertFalse(widget.find_elements(By.CSS_SELECTOR, "[data-cm-multiselect-apply]"))
        self.assertFalse(widget.find_elements(By.CSS_SELECTOR, "[data-cm-multiselect-clear]"))
        widget.find_element(By.CSS_SELECTOR, 'input[value="West"]').click()
        self.wait.until(lambda browser: "region=West" in browser.current_url)
        self.assertEqual(main.get_attribute("id"), "main-content")
        self.assertIn("Matching orders", self.browser.page_source)
        widget = self.browser.find_element(By.CSS_SELECTOR, '[data-filter-id="region"]')
        panel = widget.find_element(By.CSS_SELECTOR, ".cm-multiselect-panel")
        if "is-open" not in panel.get_attribute("class"):
            widget.find_element(By.CSS_SELECTOR, ".cm-multiselect-trigger").click()
        widget.find_element(By.CSS_SELECTOR, 'input[value="West"]').click()
        self.wait.until(lambda browser: "region=West" not in browser.current_url)
        status = self.browser.find_element(By.CSS_SELECTOR, '[data-filter-id="status"]')
        status.find_element(By.CSS_SELECTOR, ".cm-multiselect-trigger").click()
        self.wait.until(
            lambda browser: "is-open" in browser.find_element(
                By.CSS_SELECTOR, '[data-filter-id="status"] .cm-multiselect-panel'
            ).get_attribute("class")
        )
        status.find_element(By.CSS_SELECTOR, 'input[value="pending"]').find_element(
            By.XPATH, ".."
        ).click()
        self.wait.until(lambda browser: "status=pending" in browser.current_url)
        clear = self.wait.until(
            lambda browser: next(
                (
                    button
                    for button in browser.find_elements(
                        By.CSS_SELECTOR, '[data-cm-grid-action="clearAllFilters"]'
                    )
                    if button.is_displayed()
                ),
                False,
            )
        )
        clear.click()
        self.wait.until(lambda browser: "status=pending" not in browser.current_url)

    def test_multiselect_batches_choices_and_reopens_after_a_faceted_swap(self) -> None:
        self.browser.get(f"{self.live_server_url}/filters/")
        region = self.browser.find_element(By.CSS_SELECTOR, '[data-filter-id="region"]')
        region.find_element(By.CSS_SELECTOR, ".cm-multiselect-trigger").click()
        region.find_element(By.CSS_SELECTOR, 'input[value="East"]').click()
        region.find_element(By.CSS_SELECTOR, 'input[value="South"]').click()
        self.wait.until(
            lambda browser: "region=East%2CSouth" in browser.current_url
            or "region=East,South" in browser.current_url
        )
        self.wait.until(
            lambda browser: "is-open" in browser.find_element(
                By.CSS_SELECTOR, '[data-filter-id="region"] .cm-multiselect-panel'
            ).get_attribute("class")
        )

    def test_filter_lab_facet_counts_exclude_their_own_filter(self) -> None:
        self.browser.get(f"{self.live_server_url}/filters/")
        status = self.browser.find_element(By.CSS_SELECTOR, '[data-filter-id="status"]')
        status.find_element(By.CSS_SELECTOR, ".cm-multiselect-trigger").click()
        status.find_element(By.CSS_SELECTOR, 'input[value="pending"]').find_element(
            By.XPATH, ".."
        ).click()
        self.wait.until(lambda browser: "status=pending" in browser.current_url)
        self.wait.until(
            lambda browser: len(
                browser.find_elements(
                    By.CSS_SELECTOR, "#block-filter_lab_preview .cm-row:not([hidden])"
                )
            ) == 3
        )
        cases = (
            ("status-only", None, 3, (2, 0, 0, 1), (7, 3)),
            ("region-only", "region=West", 3, (3, 3, 2, 2), (1, 2)),
            ("combined", "region=West&status=shipped", 1, (1, 3, 2, 1), (1, 2)),
            ("zero-result", "region=South&status=pending", 0, (2, 0, 0, 1), (2, 0)),
            ("multi-select", "region=West,East&status=pending", 2, (2, 0, 0, 1), (4, 2)),
        )
        for name, query, expected_rows, expected_regions, expected_statuses in cases:
            with self.subTest(state=name):
                if query is not None:
                    self.browser.get(f"{self.live_server_url}/filters/?{query}")
                rows = self.browser.find_elements(
                    By.CSS_SELECTOR, "#block-filter_lab_preview .cm-row:not([hidden])"
                )
                self.assertEqual(len(rows), expected_rows)
                for filter_id, values, expected in (
                    ("region", ("West", "East", "South", "North"), expected_regions),
                    ("status", ("shipped", "pending"), expected_statuses),
                ):
                    counts = tuple(
                        int(
                            self.browser.find_element(
                                By.CSS_SELECTOR,
                                f'[data-filter-id="{filter_id}"] input[value="{value}"]',
                            ).get_attribute("data-cm-facet-count")
                        )
                        for value in values
                    )
                    self.assertEqual(counts, expected, f"{name}: {filter_id}")

    def test_collections_upc_sort_changes_the_infinite_result_order(self) -> None:
        self.browser.get(f"{self.live_server_url}/collections/")
        first_upc = lambda browser: browser.execute_script(
            "return document.querySelector("
            "'.cm-ag-grid-root .ag-row [col-id=\"upc\"]')?.textContent?.trim() || '';"
        )
        self.wait.until(lambda browser: first_upc(browser) == "Z002AB01-001")
        header_selector = '.cm-ag-grid-root .ag-header-cell[col-id="upc"] .ag-header-cell-text'
        self.browser.find_element(By.CSS_SELECTOR, header_selector).click()
        self.wait.until(lambda browser: first_upc(browser) == "A073AA00-007")
        self.browser.find_element(By.CSS_SELECTOR, header_selector).click()
        self.wait.until(lambda browser: first_upc(browser) == "Z002AB01-113")

    def test_workflow_exposes_an_edit_status_control(self) -> None:
        self.browser.get(f"{self.live_server_url}/workflows/")
        edit = self.wait.until(
            lambda browser: browser.find_element(By.CSS_SELECTOR, ".cm-table-edit-toggle")
        )
        self.assertEqual(edit.get_attribute("aria-label"), "Edit")
        edit.click()
        self.wait.until(
            lambda browser: browser.find_element(By.CSS_SELECTOR, ".cm-table-edit-done").is_displayed()
        )

    def test_composition_tabs_are_live(self) -> None:
        self.browser.get(f"{self.live_server_url}/composition/")
        self.browser.find_element(
            By.CSS_SELECTOR, '[data-cm-tab-id="tables"]'
        ).click()
        self.wait.until(
            lambda browser: browser.find_element(
                By.CSS_SELECTOR, '[data-cm-tab-id="tables"]'
            ).get_attribute("aria-selected")
            == "true"
        )
        self.assertTrue(self.browser.find_element(By.ID, "block-composition_orders").is_displayed())

    def test_column_settings_drawer_sits_beside_its_table(self) -> None:
        self.browser.get(f"{self.live_server_url}/elements/column-settings/")
        metrics = self.browser.execute_script(
            "const drawer = document.querySelector('[data-area-id=\"patient_filters_area\"]').getBoundingClientRect();"
            "const table = document.querySelector('[data-area-id=\"patient_table_area\"]').getBoundingClientRect();"
            "return { drawerRight: drawer.right, tableLeft: table.left, tableWidth: table.width };"
        )
        self.assertLess(metrics["drawerRight"], metrics["tableLeft"])
        self.assertGreater(metrics["tableWidth"], 300)

    def test_product_tree_shows_selected_details_beside_native_tree(self) -> None:
        self.browser.get(f"{self.live_server_url}/product-tree/")
        self.browser.find_element(
            By.CSS_SELECTOR, '[data-node-id="A-100-1"] button[hx-get]'
        ).click()
        details = self.browser.find_element(By.ID, "product-tree-details")
        self.wait.until(lambda _: "Wireless Mouse 1" in details.text)
        self.assertIn("A-100-1", details.text)
        positions = self.browser.execute_script(
            "const tree=document.querySelector('[data-cm-nav-tree=product_tree]').getBoundingClientRect();"
            "const detail=document.querySelector('#product-tree-details').getBoundingClientRect();"
            "const root=document.querySelector('[data-spec-id=product_tree_showcase] [data-area-id=root]').getBoundingClientRect();"
            "return {treeRight:tree.right, detailLeft:detail.left, detailRight:detail.right, rootRight:root.right};"
        )
        self.assertLessEqual(positions["treeRight"], positions["detailLeft"])
        self.assertLessEqual(positions["detailRight"], positions["rootRight"] + 1)
        self.browser.find_element(
            By.CSS_SELECTOR, '[data-node-id="category:Accessories"] button[hx-get]'
        ).click()
        self.wait.until(lambda _: "Accessories" in details.text and "9" in details.text)

    def test_product_tree_has_visible_hierarchy_and_reorders_on_drop(self) -> None:
        self.browser.get(f"{self.live_server_url}/product-tree/")
        category = self.browser.find_element(By.CSS_SELECTOR, '[data-node-id="category:Accessories"]')
        children = category.find_element(By.CSS_SELECTOR, ".cm-nav-tree-children")
        self.assertGreater(float(children.value_of_css_property("margin-left").removesuffix("px")), 0)
        self.assertEqual(children.value_of_css_property("border-left-style"), "solid")
        category.find_element(By.CSS_SELECTOR, ".cm-nav-tree-toggle").click()
        self.assertEqual(children.value_of_css_property("display"), "none")
        category.find_element(By.CSS_SELECTOR, ".cm-nav-tree-toggle").click()
        self.assertNotEqual(children.value_of_css_property("display"), "none")
        source = category.find_element(By.CSS_SELECTOR, '[data-node-id="A-100-1"] > .cm-nav-tree-row')
        target = self.browser.find_element(By.CSS_SELECTOR, '[data-node-id="category:Displays"] > .cm-nav-tree-row')
        self.wait.until(lambda _: source.get_attribute("draggable") == "true")
        self.browser.execute_script("arguments[0].scrollIntoView({block: 'center'});", target)
        ActionChains(self.browser).drag_and_drop(source, target).perform()
        moved = '[data-node-id="category:Displays"] > .cm-nav-tree-children > [data-node-id="A-100-1"]'
        self.wait.until(lambda browser: bool(browser.find_elements(By.CSS_SELECTOR, moved)))
        self.browser.find_element(By.CSS_SELECTOR, f'{moved} button[hx-get]').click()
        self.wait.until(lambda browser: "Displays" in browser.find_element(By.ID, "product-tree-details").text)
        rejected = self.browser.execute_script(
            "const tree=document.querySelector('[data-cm-nav-tree=product_tree]');"
            "const source=tree.querySelector('[data-node-id=\"category:Accessories\"] > .cm-nav-tree-row');"
            "const target=tree.querySelector('[data-node-id=\"D-410-1\"] > .cm-nav-tree-row');"
            "const transfer=new DataTransfer();"
            "source.dispatchEvent(new DragEvent('dragstart',{bubbles:true,dataTransfer:transfer}));"
            "target.dispatchEvent(new DragEvent('drop',{bubbles:true,dataTransfer:transfer}));"
            "source.dispatchEvent(new DragEvent('dragend',{bubbles:true,dataTransfer:transfer}));"
            "return source.parentElement.parentElement.classList.contains('cm-nav-tree-items');"
        )
        self.assertTrue(rejected)


    def test_product_catalog_search_and_row_details(self) -> None:
        self.browser.get(f"{self.live_server_url}/products/")
        search = self.browser.find_element(
            By.CSS_SELECTOR, "#block-catalog_toolbar [data-cm-toolbar-search]"
        )
        search.send_keys("Keyboard")
        self.wait.until(
            lambda browser: len(browser.find_elements(
                By.CSS_SELECTOR, "#block-catalog_table .cm-row:not([hidden])"
            )) == 3
        )
        self.browser.find_element(
            By.CSS_SELECTOR, '#block-catalog_table [data-cm-row-id="C-301-2"]'
        ).click()
        self.assertEqual(
            self.browser.find_element(By.ID, "catalog-details-title").text,
            "Mechanical Keyboard 2",
        )

    def test_product_catalog_combined_filters_select_matching_details(self) -> None:
        self.browser.get(
            f"{self.live_server_url}/products/?category=Peripherals&availability=Out%20of%20stock"
        )
        rows = self.browser.find_elements(
            By.CSS_SELECTOR, "#block-catalog_table .cm-row:not([hidden])"
        )
        self.assertEqual(len(rows), 3, [row.text for row in rows])
        self.assertTrue(all("Mechanical Keyboard" in row.text for row in rows))
        self.assertEqual(
            self.browser.find_element(By.ID, "catalog-details-title").text,
            "Mechanical Keyboard 1",
        )


    def test_currency_preview_fits_desktop_and_hints_horizontal_scroll_on_mobile(self) -> None:
        self.browser.set_window_size(1440, 900)
        self.browser.get(f"{self.live_server_url}/elements/currency-formatting/")
        desktop = self.browser.execute_script(
            "const view = document.querySelector('.cm-table-viewport');"
            "return {client:view.clientWidth, scroll:view.scrollWidth, headers:[...view.querySelectorAll('th')].map(x=>x.innerText)};"
        )
        self.assertLessEqual(desktop["scroll"], desktop["client"] + 1)
        self.assertEqual(len(desktop["headers"]), 8)

        self.browser.set_window_size(390, 844)
        self.browser.get(f"{self.live_server_url}/elements/currency-formatting/")
        hint = self.browser.find_element(By.CSS_SELECTOR, ".currency-scroll-hint")
        self.wait.until(lambda _: hint.is_displayed())
        self.assertIn("horizontally", hint.text.lower())
        visible_last_column = self.browser.execute_script(
            "const view=document.querySelector('.cm-table-viewport');view.scrollLeft=view.scrollWidth;"
            "const cell=view.querySelector('tbody td:last-child'), box=cell.getBoundingClientRect(), viewport=view.getBoundingClientRect();"
            "return box.right <= viewport.right + 1;"
        )
        self.assertTrue(visible_last_column)

    def test_product_examples_fit_mobile_viewport(self) -> None:
        self.browser.set_window_size(390, 844)
        for path in ("/products/", "/product-tree/"):
            with self.subTest(path=path):
                self.browser.get(f"{self.live_server_url}{path}")
                metrics = self.browser.execute_script(
                    "return {width:document.documentElement.scrollWidth, viewport:innerWidth};"
                )
                self.assertLessEqual(metrics["width"], metrics["viewport"] + 1, metrics)


    def test_schema_renderer_tabs_switch_between_live_schema_blocks(self) -> None:
        self.browser.get(f"{self.live_server_url}/schema/")
        for tab_id, block_id in (("table", "schema_table"),):
            self.browser.find_element(By.CSS_SELECTOR, f'[data-cm-tab-id="{tab_id}"]').click()
            self.wait.until(
                lambda browser, selected_tab_id=tab_id: browser.find_element(
                    By.CSS_SELECTOR, f'[data-cm-tab-id="{selected_tab_id}"]'
                ).get_attribute("aria-selected")
                == "true"
            )
            self.assertTrue(
                self.browser.find_element(By.ID, f"block-{block_id}").is_displayed()
            )
        state = self.browser.find_element(By.CSS_SELECTOR, '[data-filter-id="schema_state_filter"]')
        state.find_element(By.CSS_SELECTOR, ".cm-multiselect-trigger").click()
        state.find_element(By.CSS_SELECTOR, 'input[value="Ready"]').find_element(By.XPATH, "..").click()

        self.wait.until(
            lambda browser: len(
                [row for row in browser.find_elements(By.CSS_SELECTOR, "#cm-table-schema_table .cm-row") if row.is_displayed()]
            )
            == 1
        )

        self.browser.find_element(By.CSS_SELECTOR, '[data-cm-tab-id="visual"]').click()
        self.wait.until(
            lambda browser: browser.find_element(
                By.CSS_SELECTOR, '[data-cm-tab-id="visual"]'
            ).get_attribute("aria-selected")
            == "true"
        )
        self.assertTrue(self.browser.find_element(By.ID, "block-schema_chart").is_displayed())

    def test_schema_json_is_highlighted_and_can_expand(self) -> None:
        self.browser.get(f"{self.live_server_url}/schema/")
        code = self.wait.until(
            lambda browser: browser.find_element(By.CSS_SELECTOR, ".schema-json-code")
        )
        self.wait.until(lambda browser: bool(code.find_elements(By.CSS_SELECTOR, ".json-key")))
        expand = self.browser.find_element(By.CSS_SELECTOR, ".schema-json-expand")
        expand.click()
        self.wait.until(
            lambda browser: bool(
                browser.execute_script(
                    "return document.fullscreenElement || document.querySelector('.schema-wire.is-expanded');"
                )
            )
        )

    def test_exact_contract_json_is_highlighted_and_scrolls_inside_its_block(self) -> None:
        self.browser.get(f"{self.live_server_url}/composition/")
        self.browser.find_element(By.CSS_SELECTOR, ".contract summary").click()
        code = self.wait.until(
            lambda browser: browser.find_element(By.CSS_SELECTOR, ".contract .code-block")
        )
        self.wait.until(lambda _: bool(code.find_elements(By.CSS_SELECTOR, ".json-key")))
        self.assertNotIn("\n\n", code.get_attribute("textContent"))
        metrics = self.browser.execute_script(
            "const code = document.querySelector('.contract .code-block');"
            "const panel = document.querySelector('.contract');"
            "const codeBox = code.getBoundingClientRect();"
            "const panelBox = panel.getBoundingClientRect();"
            "return { overflowX: getComputedStyle(code).overflowX,"
            "  withinPanel: codeBox.right <= panelBox.right + 1 };"
        )
        self.assertIn(metrics["overflowX"], {"auto", "scroll"})
        self.assertTrue(metrics["withinPanel"])

    def test_element_docs_python_and_json_tabs_are_syntax_highlighted(self) -> None:
        self.browser.get(f"{self.live_server_url}/elements/layout/")
        # 1. Check layout guide inline recipe code highlighting
        self.wait.until(
            lambda browser: bool(browser.find_elements(By.CSS_SELECTOR, ".layout-guide-section .py-class"))
        )
        # 2. Switch to Python Spec tab
        py_tab = self.browser.find_element(By.CSS_SELECTOR, '[data-tab-target="tab-python"]')
        self.browser.execute_script("arguments[0].click();", py_tab)
        py_pane = self.browser.find_element(By.ID, "tab-python")
        self.wait.until(lambda _: py_pane.is_displayed())
        self.wait.until(
            lambda browser: bool(py_pane.find_elements(By.CSS_SELECTOR, ".py-class"))
        )
        # 3. Switch to Wire JSON tab
        wire_tab = self.browser.find_element(By.CSS_SELECTOR, '[data-tab-target="tab-wire"]')
        self.browser.execute_script("arguments[0].click();", wire_tab)
        wire_pane = self.browser.find_element(By.ID, "tab-wire")
        self.wait.until(lambda _: wire_pane.is_displayed())
        self.wait.until(
            lambda browser: bool(wire_pane.find_elements(By.CSS_SELECTOR, ".json-key"))
        )
