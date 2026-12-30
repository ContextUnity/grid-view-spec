"""Browser interaction tests: every showcase is exercised the way a visitor would use it."""

from __future__ import annotations

import json
from collections import Counter

from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.test import modify_settings
from grid_view_spec.backends.django.conf import echarts_url
from selenium import webdriver
from selenium.common.exceptions import TimeoutException
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import Select, WebDriverWait

from demo.data import get_orders, get_products, get_recent_orders
from demo.tests import ALL_PATHS, usd

THEME_KEY = "grid-view-spec-demo-theme"
# True once the page has finished booting: every visible chart is drawn and every grid has rows.
PAGE_SETTLED = """
const visible = (el) => el.offsetParent !== null;
return document.readyState === "complete"
  && typeof window.GridView === "object"
  && [...document.querySelectorAll("[data-cm-chart-root]")].filter(visible).every((el) => el.querySelector("canvas"))
  && [...document.querySelectorAll(".cm-ag-grid-root")].filter(visible).every((el) => [...el.querySelectorAll(".ag-row .ag-cell")].some((cell) => cell.textContent.trim()));
"""

# The policy of docs/integration/htmx-assets.md, for the libraries of this site.
STRICT_POLICY = "; ".join(
    (
        "default-src 'self'",
        f"script-src 'self' https://unpkg.com/htmx.org@2.0.4 {echarts_url()}",
        "style-src 'self' 'unsafe-inline'",
        "img-src 'self' data:",
        "font-src 'self' data:",
    )
)
# Violations go to the session storage, so that a test sees those of every page it opened.
RECORD_VIOLATIONS = """
document.addEventListener("securitypolicyviolation", (event) => {
  const seen = JSON.parse(sessionStorage.getItem("csp-violations") || "[]");
  seen.push(`${location.pathname}: ${event.violatedDirective} ${event.blockedURI} ${event.sourceFile}:${event.lineNumber} ${event.sample}`);
  sessionStorage.setItem("csp-violations", JSON.stringify(seen));
});
"""


def strict_policy(get_response):
    """Middleware: every response of the site carries the strict policy."""

    def middleware(request):
        response = get_response(request)
        response["Content-Security-Policy"] = STRICT_POLICY
        return response

    return middleware


@modify_settings(MIDDLEWARE={"prepend": "demo.test_browser.strict_policy"})
class DemoBrowserTests(StaticLiveServerTestCase):
    """Every interaction also runs under the strict policy, and a violation fails its test."""

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        options = Options()
        options.add_argument("--headless=new")
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--window-size=1440,1000")
        options.set_capability("goog:loggingPrefs", {"browser": "ALL"})
        cls.browser = webdriver.Chrome(options=options)
        cls.browser.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument", {"source": RECORD_VIOLATIONS})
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

    def tearDown(self) -> None:
        self.assertEqual(self.js("return JSON.parse(sessionStorage.getItem('csp-violations') || '[]')"), [])

    # ── harness ────────────────────────────────────────────────────────────

    def open(self, path: str) -> None:
        self.browser.get(f"{self.live_server_url}{path}")
        self.wait.until(lambda browser: browser.execute_script(PAGE_SETTLED), message=f"{path} did not settle")

    def js(self, script: str, *args: object):
        return self.browser.execute_script(script, *args)

    def find(self, css: str):
        return self.browser.find_element(By.CSS_SELECTOR, css)

    def texts(self, css: str) -> list[str]:
        return self.js(
            "return [...document.querySelectorAll(arguments[0])].map((el) => el.textContent.trim().replace(/\\s+/g, ' '))",
            css,
        )

    def until_texts(self, css: str, expected: list[str]) -> None:
        try:
            self.wait.until(lambda _: self.texts(css) == expected)
        except TimeoutException:
            self.assertEqual(self.texts(css), expected)

    def until_text_in(self, css: str, expected: str) -> None:
        try:
            self.wait.until(lambda _: any(expected in text for text in self.texts(css)))
        except TimeoutException:
            self.assertIn(expected, " | ".join(self.texts(css)))

    def mark_document(self) -> None:
        """Leave a marker that only survives while the document is not reloaded."""
        self.js("window.__sameDocument = true;")

    def assert_same_document(self) -> None:
        self.assertTrue(self.js("return window.__sameDocument === true"), "the page was fully reloaded")

    def grid_column(self, column: str, rows: int = 5) -> list[str]:
        return self.js(
            "return [...Array(arguments[1]).keys()].map((index) => "
            'document.querySelector(`.ag-center-cols-container .ag-row[row-index="${index}"] [col-id="${arguments[0]}"]`)'
            "?.textContent.trim() ?? null)",
            column,
            rows,
        )

    def until_grid(self, column: str, expected: list[str]) -> None:
        """Wait until the first grid rows show ``expected`` in one column (blocks load asynchronously)."""
        try:
            self.wait.until(lambda _: self.grid_column(column, len(expected)) == expected)
        except TimeoutException:
            self.assertEqual(self.grid_column(column, len(expected)), expected)

    def toggle_option(self, param: str, value: str) -> None:
        """Tick one option of a toolbar multiselect, opening its panel first if needed."""
        widget = f'[data-filter-param="{param}"]'
        option = self.find(f'{widget} input[value="{value}"]')
        if not option.is_displayed():
            self.find(f"{widget} .cm-multiselect-trigger").click()
            self.wait.until(lambda _: option.is_displayed())
        option.find_element(By.XPATH, "..").click()

    # ── every page ─────────────────────────────────────────────────────────

    def test_every_page_loads_without_console_errors(self) -> None:
        self.browser.get_log("browser")
        for path in ALL_PATHS:
            with self.subTest(path=path):
                self.open(path)
                errors = [entry["message"] for entry in self.browser.get_log("browser") if entry["level"] == "SEVERE"]
                self.assertEqual(errors, [])

    def test_every_page_fits_a_390px_viewport(self) -> None:
        self.browser.execute_cdp_cmd(
            "Emulation.setDeviceMetricsOverride", {"width": 390, "height": 844, "deviceScaleFactor": 1, "mobile": False}
        )
        try:
            for path in ALL_PATHS:
                with self.subTest(path=path):
                    self.open(path)
                    # Fonts differ between devices, so leave room for wider glyphs.
                    self.js(
                        "document.body.insertAdjacentHTML('beforeend', '<style>*{letter-spacing:.06em!important}</style>')"
                    )
                    width, scroll_width = self.js("return [window.innerWidth, document.documentElement.scrollWidth]")
                    self.assertEqual(width, 390)
                    self.assertLessEqual(scroll_width, 390)
        finally:
            self.browser.execute_cdp_cmd("Emulation.clearDeviceMetricsOverride", {})

    def test_mobile_navigation_opens_and_closes(self) -> None:
        self.browser.execute_cdp_cmd(
            "Emulation.setDeviceMetricsOverride", {"width": 390, "height": 844, "deviceScaleFactor": 1, "mobile": False}
        )
        try:
            self.open("/simple/")
            toggle = self.find("#mobile-nav-toggle")
            nav_left = "return document.getElementById('site-nav').getBoundingClientRect().left"
            nav_right = "return document.getElementById('site-nav').getBoundingClientRect().right"
            self.assertTrue(toggle.is_displayed())
            self.assertLessEqual(self.js(nav_right), 0)
            for close in ("escape", "outside", "toggle", "link"):
                with self.subTest(close=close):
                    toggle.click()
                    self.wait.until(lambda _: self.js(nav_left) >= 0)
                    self.assertEqual(toggle.get_attribute("aria-expanded"), "true")
                    if close == "escape":
                        self.find("body").send_keys(Keys.ESCAPE)
                    elif close == "outside":
                        ActionChains(self.browser).move_to_element_with_offset(
                            self.find("body"), 180, 200
                        ).click().perform()
                    elif close == "toggle":
                        toggle.click()
                    else:
                        self.find('#site-nav a[href="/filters/"]').click()
                        self.wait.until(lambda browser: browser.current_url.endswith("/filters/"))
                        self.wait.until(lambda browser: browser.execute_script(PAGE_SETTLED))
                        toggle = self.find("#mobile-nav-toggle")
                    self.wait.until(lambda _: self.js(nav_right) <= 0)
                    self.assertEqual(toggle.get_attribute("aria-expanded"), "false")
            self.assertEqual(
                self.find("#site-nav a[aria-current=page]").get_attribute("href").split("/")[-2], "filters"
            )
        finally:
            self.browser.execute_cdp_cmd("Emulation.clearDeviceMetricsOverride", {})

    def test_copy_buttons_work_without_the_clipboard_api(self) -> None:
        self.open("/install/")
        self.js(
            "Object.defineProperty(navigator, 'clipboard', {value: undefined, configurable: true});"
            "document.addEventListener('copy', () => { window.__copied = document.activeElement.value; });"
        )
        button = self.find("[data-copy]")
        button.click()
        source = self.js("return document.querySelector(arguments[0].dataset.copy).textContent.trim()", button)
        self.wait.until(lambda _: self.js("return window.__copied") == source)
        self.assertNotEqual(button.text, button.get_attribute("data-label"))

    def test_theme_toggle_persists_and_redraws_charts(self) -> None:
        chart_state = (
            "return [...document.querySelectorAll('[data-cm-chart-root]')].map((el) => {"
            " const chart = window.echarts.getInstanceByDom(el);"
            " return chart ? [chart.id, chart.getOption().title[0].textStyle.color] : null; })"
        )
        self.open("/example/")
        self.assertEqual(self.js("return document.documentElement.dataset.theme"), "light")
        light = self.js(chart_state)
        self.assertEqual(len(light), 4)
        self.find("#theme-toggle").click()
        self.wait.until(lambda _: self.js("return document.documentElement.dataset.theme") == "dark")
        self.wait.until(lambda _: all(self.js(chart_state)))
        dark = self.js(chart_state)
        for before, after in zip(light, dark, strict=True):
            self.assertNotEqual(before[0], after[0], "the chart instance was not rebuilt")
            self.assertNotEqual(before[1], after[1], "the chart kept the light palette")
        self.assertEqual(self.js(f"return localStorage.getItem('{THEME_KEY}')"), "dark")
        self.assertEqual(self.find("#theme-toggle").get_attribute("aria-pressed"), "true")

        # The choice survives navigation, and charts on the next page start in the dark palette.
        self.open("/example/")
        self.assertEqual(self.js("return document.documentElement.dataset.theme"), "dark")
        self.assertEqual([color for _, color in self.js(chart_state)], [color for _, color in dark])
        self.find("#theme-toggle").click()
        self.wait.until(
            lambda _: [state and state[1] for state in self.js(chart_state)] == [color for _, color in light]
        )
        self.assertEqual(self.js(f"return localStorage.getItem('{THEME_KEY}')"), "light")

    def test_language_buttons_switch_the_document_language_in_place(self) -> None:
        self.open("/products/?category=Climbing")
        self.find('.lang-btn[value="uk"]').click()
        self.wait.until(lambda _: self.js("return document.documentElement.lang") == "uk")
        self.assertIn("/products/?category=Climbing", self.browser.current_url)
        self.assertIn("is-active", self.find('.lang-btn[value="uk"]').get_attribute("class"))
        self.find('.lang-btn[value="en"]').click()
        self.wait.until(lambda _: self.js("return document.documentElement.lang") == "en")

    # ── orders grid (AG Grid, infinite row model) ──────────────────────────

    def test_orders_grid_loads_sorts_filters_and_counts(self) -> None:
        orders = get_orders()
        counter = "#block-sales_grid_toolbar .cm-toolbar-counter-value"
        self.open("/data-grid/")
        self.until_grid("number", [order["number"] for order in orders[:5]])
        self.until_grid("amount", [usd(order["amount"], 2) for order in orders[:5]])
        self.until_texts(counter, [f"{len(orders):,}/{len(orders):,}"])

        header = self.find('.ag-header-cell[col-id="amount"] .ag-header-cell-label')
        amounts = sorted(order["amount"] for order in orders)
        header.click()
        self.until_grid("amount", [usd(amount, 2) for amount in amounts[:5]])
        header.click()
        self.until_grid("amount", [usd(amount, 2) for amount in amounts[:-6:-1]])

        # Column set filter: untick one region in the header menu.
        self.find('.ag-header-cell[col-id="region"] .ag-header-cell-menu-button').click()
        item = self.wait.until(
            lambda browser: next(
                (
                    label
                    for label in browser.find_elements(By.CSS_SELECTOR, ".ag-popup .cm-set-filter-item")
                    if "Asia-Pacific" in label.text
                ),
                False,
            )
        )
        self.assertIn(str(sum(order["region"] == "Asia-Pacific" for order in orders)), item.text)
        item.click()
        remaining = [order for order in orders if order["region"] != "Asia-Pacific"]
        self.until_texts(counter, [f"{len(remaining):,}/{len(orders):,}"])
        top = sorted(remaining, key=lambda order: -order["amount"])[:5]
        self.until_grid("amount", [usd(order["amount"], 2) for order in top])
        self.assertNotIn("Asia-Pacific", self.grid_column("region", 30))
        self.find("body").send_keys(Keys.ESCAPE)

        # Smart search narrows the same result further and the exports follow the grid state.
        search = self.find("#block-sales_grid_toolbar [data-cm-toolbar-search]")
        search.send_keys("bivy")
        bivy = [order for order in remaining if "Bivy" in order["product"]]
        self.until_texts(counter, [f"{len(bivy):,}/{len(orders):,}"])
        self.wait.until(lambda _: set(self.grid_column("product", 3)) == {"Featherlite 1P Bivy"})
        href = self.wait.until(
            lambda browser: next(
                (
                    link.get_attribute("href")
                    for link in browser.find_elements(By.CSS_SELECTOR, 'a[href*="/grid/export/xlsx/"]')
                    if "q=bivy" in link.get_attribute("href")
                ),
                False,
            )
        )
        self.assertIn("builder=sales_grid", href)
        self.assertIn("filters=", href)

    def test_orders_grid_fetches_later_blocks_on_scroll(self) -> None:
        self.open("/data-grid/")
        self.wait.until(lambda _: "SO-10001" in self.texts('.ag-center-cols-container [col-id="number"]'))
        self.js("document.querySelector('.ag-body-viewport').scrollTop = 36 * 1500;")
        self.wait.until(lambda _: "SO-11501" in self.texts('.ag-center-cols-container [col-id="number"]'))
        starts = self.js(
            "return performance.getEntriesByType('resource').map((entry) => new URL(entry.name))"
            ".filter((url) => url.pathname === '/data-grid/rows/').map((url) => Number(url.searchParams.get('startRow')))"
        )
        self.assertIn(0, starts)
        self.assertIn(1500, starts)

    def test_page_state_inspector_persists_across_reload(self) -> None:
        self.open("/data-grid/")
        inspector = self.find("[data-page-state-inspector]")
        self.assertFalse(inspector.is_displayed())
        self.find("[data-page-state-toggle]").click()
        self.js(
            "const range = document.querySelector('[data-page-state-width]');"
            "range.value = '480'; range.dispatchEvent(new Event('input', { bubbles: true }));"
        )
        self.assertTrue(inspector.is_displayed())

        self.open("/data-grid/")
        inspector = self.find("[data-page-state-inspector]")
        self.assertTrue(inspector.is_displayed())
        self.assertEqual(inspector.value_of_css_property("width"), "480px")
        self.assertEqual(self.find("[data-page-state-toggle]").get_attribute("aria-expanded"), "true")
        self.assertEqual(self.find("[data-page-state-width]").get_attribute("value"), "480")

        self.find("[data-page-state-reset]").click()
        self.assertFalse(inspector.is_displayed())
        self.open("/data-grid/")
        self.assertFalse(self.find("[data-page-state-inspector]").is_displayed())

    # ── server-rendered tables ─────────────────────────────────────────────

    def test_product_table_hidden_column_persists_across_reload(self) -> None:
        header = '#block-products_table th[data-cm-col-key="category"]'
        chip = '#col-checkboxes-products_table [data-cm-column-key="category"]'

        def panel_open(_: object) -> bool:
            return "is-hidden" not in self.find("#col-selector-panel-products_table").get_attribute("class")

        self.open("/simple/")
        self.assertTrue(self.find(header).is_displayed())
        self.find("#col-selector-btn-products_table").click()
        self.wait.until(panel_open)
        self.find(f"{chip} .cm-col-settings-chip-label").click()
        self.wait.until(lambda _: "is-off" in self.find(chip).get_attribute("class"))
        self.wait.until(lambda _: not self.find(header).is_displayed())
        self.find("body").send_keys(Keys.ESCAPE)
        self.wait.until(lambda _: not panel_open(None))

        self.open("/simple/")
        self.assertFalse(self.find(header).is_displayed())
        self.assertTrue(self.find('#block-products_table th[data-cm-col-key="name"]').is_displayed())
        self.find("#col-selector-btn-products_table").click()
        self.wait.until(panel_open)
        self.assertIn("is-off", self.find(chip).get_attribute("class"))
        self.find('#col-selector-panel-products_table [data-cm-col-action="reset"]').click()
        self.wait.until(lambda _: self.find(header).is_displayed())

    def test_product_table_search_and_paging_swap_only_the_table(self) -> None:
        products = get_products()
        skus = '#block-products_table tbody tr[data-cm-row-id] td[data-cm-col-key="sku"]'
        self.open("/simple/")
        self.mark_document()
        self.until_texts(skus, [product["sku"] for product in products[:10]])
        self.find('#block-products_table a[aria-label="Page 2"]').click()
        self.until_texts(skus, [product["sku"] for product in products[10:20]])
        self.assertIn("page=2", self.browser.current_url)

        search = self.find("#block-products_toolbar [data-cm-toolbar-search]")
        search.send_keys("category:Climbing", Keys.ENTER)
        self.until_texts(skus, [product["sku"] for product in products if product["category"] == "Climbing"])
        self.assertIn("q=category", self.browser.current_url)
        self.assert_same_document()

    def test_dashboard_filter_recomputes_kpis_charts_and_orders_without_reload(self) -> None:
        orders = tuple(reversed(get_orders()))
        europe = [order for order in orders if order["region"] == "Europe"]
        kpis = "#dashboard-summary .cm-kpi-value"
        numbers = '#dashboard-orders tbody tr[data-cm-row-id] td[data-cm-col-key="number"]'
        trend = (
            # The monthly revenue line is the first chart of the dashboard.
            "const chart = window.echarts.getInstanceByDom(document.querySelector('#dashboard-summary [data-cm-chart-root]'));"
            "return chart ? chart.getOption().series[0].data.reduce((sum, point) => sum + Number(point?.value ?? point), 0) : null"
        )
        self.open("/example/")
        self.mark_document()
        self.assertEqual(self.texts(kpis)[:2], [usd(sum(o["amount"] for o in orders)), "2,400"])
        total_trend = self.js(trend)

        self.toggle_option("region", "Europe")
        self.until_texts(
            kpis,
            [
                usd(sum(o["amount"] for o in europe)),
                f"{len(europe):,}",
                usd(sum(o["amount"] for o in europe) / len(europe), 2),
                f"{sum(o['status'] == 'returned' for o in europe) / len(europe):.1%}",
            ],
        )
        self.until_texts(numbers, [order["number"] for order in europe[:10]])
        self.wait.until(lambda _: (self.js(trend) or total_trend) < total_trend)
        self.assertIn("region=Europe", self.browser.current_url)
        self.assertEqual(
            int(self.find('[data-filter-param="status"] input[value="returned"]').get_attribute("data-cm-facet-count")),
            sum(order["status"] == "returned" for order in europe),
        )

        self.find('#dashboard-orders a[aria-label="Page 2"]').click()
        self.until_texts(numbers, [order["number"] for order in europe[10:20]])
        self.assertEqual(self.texts(kpis)[1], f"{len(europe):,}")
        self.assert_same_document()

    def test_faceted_filters_update_counts_cards_and_rows(self) -> None:
        sample = get_recent_orders(400)
        europe = [order for order in sample if order["region"] == "Europe"]
        shipped = [order for order in europe if order["status"] == "shipped"]

        def counts(param: str) -> dict[str, int]:
            return dict(
                self.js(
                    'return [...document.querySelectorAll(`[data-filter-param="${arguments[0]}"] input[data-cm-facet-count]`)]'
                    ".map((input) => [input.value, Number(input.dataset.cmFacetCount)])",
                    param,
                )
            )

        def expect(param: str, rows: list) -> None:
            expected = Counter(order[param] for order in rows)
            try:
                self.wait.until(lambda _: {k: v for k, v in counts(param).items() if v} == expected)
            except TimeoutException:
                self.assertEqual({k: v for k, v in counts(param).items() if v}, dict(expected))

        self.open("/filters/")
        self.mark_document()
        expect("status", list(sample))
        self.toggle_option("region", "Europe")
        expect("status", europe)
        expect("region", list(sample))  # a filter never narrows its own options
        self.wait.until(
            lambda _: self.texts(".cm-kpi-value")[:2] == [f"{len(europe):,}", usd(sum(o["amount"] for o in europe))]
        )
        self.toggle_option("status", "shipped")
        expect("region", [order for order in sample if order["status"] == "shipped"])
        expect("category", shipped)
        self.until_texts(
            '#block-filter_lab_orders tbody tr[data-cm-row-id] td[data-cm-col-key="number"]',
            [order["number"] for order in shipped[:12]],
        )
        self.assertEqual(self.texts(".cm-kpi-value")[0], f"{len(shipped):,}")
        self.assertIn("region=Europe", self.browser.current_url)
        self.assertIn("status=shipped", self.browser.current_url)
        self.assert_same_document()

    def test_inline_edit_saves_an_allowed_change_and_rolls_back_a_rejected_one(self) -> None:
        self.open("/workflows/")
        pending = [
            cell.get_attribute("data-cm-row-id")
            for cell in self.browser.find_elements(By.CSS_SELECTOR, "#block-workflow_orders [data-cm-cell-edit]")
            if cell.find_element(By.CSS_SELECTOR, "select").get_attribute("value") == "pending"
        ]
        self.assertEqual(len(pending), 3)
        allowed, rejected = pending[:2]
        view = '[data-cm-cell-edit][data-cm-row-id="{}"] .cm-cell-edit-view'

        self.find(".cm-table-edit-toggle").click()
        self.wait.until(lambda _: self.find(".cm-table-edit-done").is_displayed())
        Select(self.find(f'select[data-cm-row-id="{allowed}"]')).select_by_value("processing")
        Select(self.find(f'select[data-cm-row-id="{rejected}"]')).select_by_value("delivered")
        self.find(".cm-table-edit-done").click()
        self.until_text_in(".cm-toast-error .cm-toast-message", "cannot go from Pending to Delivered")
        self.until_texts(view.format(allowed), ["Processing"])
        self.until_texts(view.format(rejected), ["Pending"])
        self.assertEqual(self.find(f'select[data-cm-row-id="{rejected}"]').get_attribute("value"), "pending")
        self.wait.until(lambda _: "badge-blue" in self.find(view.format(allowed)).get_attribute("class"))

        self.browser.get_log("browser")  # the rejected commit logs its expected 400
        self.open("/workflows/")
        self.assertEqual(self.texts(view.format(allowed)), ["Processing"])
        self.assertEqual(self.texts(view.format(rejected)), ["Pending"])
        self.find('a[href="?reset=1"]').click()
        self.until_texts(view.format(allowed), ["Pending"])

    def edit_cell(self, table: str, row_id: str, field: str):
        """Open one click-to-edit cell and return its input."""
        cell = f'#block-{table} tr[data-cm-row-id="{row_id}"] [data-cm-field="{field}"]'
        self.find(cell).click()
        editor = self.find(f"{cell} [data-cm-inline-edit]")
        self.wait.until(lambda _: editor.is_displayed())
        return editor

    def test_editor_types_save_each_cell_and_apply_the_hosts_answer(self) -> None:
        stocked = next(product for product in get_products()[:5] if product["stock"] > 0)
        sku = stocked["sku"]
        view = f'#block-editing_cells tr[data-cm-row-id="{sku}"] [data-cm-field="{{}}"] .cm-cell-edit-view'
        value_cell = f'#block-editing_cells tr[data-cm-row-id="{sku}"] td[data-cm-col-key="stock_value"]'
        other_category = next(name for name in ("Tents", "Packs") if name != stocked["category"])
        self.open("/editing/")

        name = self.edit_cell("editing_cells", sku, "name")
        name.send_keys(Keys.CONTROL, "a")
        name.send_keys("  Summit   Shelter ", Keys.ENTER)
        self.until_texts(view.format("name"), ["Summit Shelter"])

        stock = self.edit_cell("editing_cells", sku, "stock")
        stock.send_keys(Keys.CONTROL, "a")
        stock.send_keys("0", Keys.ENTER)
        self.until_text_in(".cm-toast-error .cm-toast-message", "has no stock")
        self.until_texts(view.format("stock"), [str(stocked["stock"])])
        self.browser.get_log("browser")  # the rejected commit logs its expected 400

        stock = self.edit_cell("editing_cells", sku, "stock")
        stock.send_keys(Keys.CONTROL, "a")
        stock.send_keys("7", Keys.ENTER)
        self.until_texts(view.format("stock"), ["7"])
        self.until_texts(value_cell, [usd(7 * stocked["price"], 2)])

        Select(self.edit_cell("editing_cells", sku, "category")).select_by_value(other_category)
        self.until_texts(view.format("category"), [other_category])

        self.edit_cell("editing_cells", sku, "active").click()
        self.until_texts(view.format("active"), ["—"])

        restock = self.edit_cell("editing_cells", sku, "restock")
        self.js(
            "arguments[0].value = '2027-01-15'; arguments[0].dispatchEvent(new Event('change', {bubbles: true}));",
            restock,
        )
        self.until_texts(view.format("restock"), ["01/15/2027"])

        self.open("/editing/")
        self.assertEqual(self.texts(view.format("name")), ["Summit Shelter"])
        self.assertEqual(self.texts(view.format("stock")), ["7"])
        self.assertEqual(self.texts(view.format("category")), [other_category])
        self.assertEqual(self.texts(view.format("active")), ["—"])
        self.assertEqual(self.texts(view.format("restock")), ["01/15/2027"])

    def test_editor_types_row_mode_saves_a_row_in_one_request(self) -> None:
        product = get_products()[5]
        row = f'#block-editing_rows tr[data-cm-row-id="{product["sku"]}"]'
        self.open("/editing/")
        self.js(
            "window.__posts = 0; const send = window.fetch;"
            "window.fetch = (...args) => { window.__posts += 1; return send(...args); };"
        )
        self.find("#block-editing_rows .cm-table-edit-toggle").click()
        name = self.find(f'{row} [data-cm-field="name"] input')
        self.wait.until(lambda _: name.is_displayed())
        name.send_keys(Keys.CONTROL, "a")
        name.send_keys("Ridge Pack")
        stock = self.find(f'{row} [data-cm-field="stock"] input')
        stock.send_keys(Keys.CONTROL, "a")
        stock.send_keys("33")
        self.find("#block-editing_rows .cm-table-edit-done").click()
        self.until_texts(f'{row} [data-cm-field="name"] .cm-cell-edit-view', ["Ridge Pack"])
        self.until_texts(f'{row} [data-cm-field="stock"] .cm-cell-edit-view', ["33"])
        self.until_texts(f'{row} td[data-cm-col-key="stock_value"]', [usd(33 * product["price"], 2)])
        self.assertEqual(self.js("return window.__posts"), 1)

    def test_editor_types_grid_row_edit_redraws_the_row_from_the_answer(self) -> None:
        product = get_products()[10]
        row = f'#block-editing_grid .ag-row[row-id="{product["sku"]}"]'
        self.open("/editing/")
        self.wait.until(lambda browser: browser.find_elements(By.CSS_SELECTOR, f'{row} [col-id="stock"]'))
        ActionChains(self.browser).double_click(self.find(f'{row} [col-id="stock"]')).perform()
        editor = self.find(f'{row} [col-id="stock"] input')
        editor.send_keys(Keys.CONTROL, "a")
        editor.send_keys("5", Keys.ENTER)
        self.until_texts(f'{row} [col-id="stock_value"]', [usd(5 * product["price"], 2)])
        self.open("/editing/")
        self.wait.until(lambda browser: browser.find_elements(By.CSS_SELECTOR, f'{row} [col-id="stock"]'))
        self.assertEqual(self.texts(f'{row} [col-id="stock"]'), ["5"])

    def test_master_detail_row_click_fills_the_panel(self) -> None:
        rope = next(product for product in get_products() if product["sku"] == "CLB-420")
        sold = [order for order in get_orders() if order["sku"] == "CLB-420"]
        self.open("/products/")
        self.mark_document()
        first = get_products()[0]
        self.assertEqual(self.texts("#catalog-details .detail-panel__title"), [first["name"]])
        search = self.find("#block-catalog_toolbar [data-cm-toolbar-search]")
        search.send_keys("rope")
        rows = "#block-catalog_table tr.cm-row[data-cm-row-id]:not([hidden])"
        self.wait.until(
            lambda browser: len([r for r in browser.find_elements(By.CSS_SELECTOR, rows) if r.is_displayed()]) == 1
        )
        self.find('#block-catalog_table tr[data-cm-row-id="CLB-420"]').click()
        self.until_texts("#catalog-details .detail-panel__title", [rope["name"]])
        facts = dict(zip(self.texts("#catalog-details dt"), self.texts("#catalog-details dd"), strict=True))
        self.assertEqual(facts["Price"], usd(rope["price"], 2))
        self.assertEqual(facts["Orders this year"], f"{len(sold):,}")
        self.assertEqual(facts["Revenue"], usd(sum(order["amount"] for order in sold)))
        self.assertIn("is-detail-selected", self.find('tr[data-cm-row-id="CLB-420"]').get_attribute("class"))
        self.assertNotIn("is-detail-selected", self.find(f'tr[data-cm-row-id="{first["sku"]}"]').get_attribute("class"))
        self.assert_same_document()

    # ── drag and drop, batch actions ───────────────────────────────────────

    def test_catalog_tree_opens_a_card_with_a_picture_for_the_clicked_node(self) -> None:
        self.open("/elements/tree/")
        card = "#product-tree-details"
        self.assertEqual(self.texts(f"{card} .detail-panel__title"), ["Tents"])
        for node, title, picture in (
            ("PCK-340", "Trail Running Vest 8L", "Packs"),
            ("category:Climbing", "Climbing", "Climbing"),
        ):
            with self.subTest(node=node):
                self.find(f'[data-node-id="{node}"] > .cm-nav-tree-row .cm-nav-tree-link').click()
                self.until_texts(f"{card} .detail-panel__title", [title])
                image = self.find(f"{card} .detail-panel__image")
                self.wait.until(lambda _, image=image: self.js("return arguments[0].naturalWidth > 0", image))
                self.assertEqual(image.get_attribute("alt"), picture)
                self.assertTrue(self.texts(f"{card} .detail-panel__summary")[0])

    def test_tree_drop_is_saved_when_accepted_and_undone_when_rejected(self) -> None:
        row = '[data-node-id="{}"] > .cm-nav-tree-row'
        parent_of = "return document.querySelector(`[data-node-id=\"${arguments[0]}\"]`).parentElement.closest('[data-node-id]').dataset.nodeId"
        climbing_count = f"{row.format('category:Climbing')} .cm-nav-tree-count"
        status = "[data-product-tree-status]"

        def drag(source: str, target: str) -> None:
            self.js("arguments[0].scrollIntoView({block: 'center'});", self.find(row.format(target)))
            self.wait.until(lambda _: self.find(row.format(source)).get_attribute("draggable") == "true")
            ActionChains(self.browser).drag_and_drop(
                self.find(row.format(source)), self.find(row.format(target))
            ).perform()

        self.open("/product-tree/")
        self.assertEqual(self.texts(climbing_count), ["7"])
        self.find(f"{row.format('PCK-340')} button[hx-get]").click()
        self.until_texts("#product-tree-details .detail-panel__title", ["Trail Running Vest 8L"])

        drag("PCK-340", "category:Climbing")
        self.until_texts(status, ["Move saved."])
        self.assertEqual(self.js(parent_of, "PCK-340"), "category:Climbing")
        self.assertEqual(self.texts(climbing_count), ["8"])

        self.browser.get_log("browser")
        drag("PCK-330", "category:Climbing")  # the host allows eight products per category
        self.until_texts(status, ["Move rejected; the tree is unchanged."])
        self.until_text_in(".cm-toast-error .cm-toast-message", "Climbing already holds 8 products")
        self.assertEqual(self.js(parent_of, "PCK-330"), "category:Packs")
        self.assertEqual(self.texts(climbing_count), ["8"])
        self.browser.get_log("browser")  # the rejected move logs its expected 400

        self.open("/product-tree/")
        self.assertEqual(self.js(parent_of, "PCK-340"), "category:Climbing")
        self.assertEqual(self.js(parent_of, "PCK-330"), "category:Packs")
        self.find(f"{row.format('category:Climbing')} button[hx-get]").click()
        self.until_text_in("#product-tree-details .detail-panel__sub", "8 products")
        self.find('a[href="?reset=1"]').click()
        self.wait.until(lambda _: self.js(parent_of, "PCK-340") == "category:Packs")

    def test_collections_toolbar_assignment_confirms_saves_and_notifies(self) -> None:
        summer = '[data-collection-count="summer"]'
        assign = '#block-collections_grid_toolbar [data-cm-action="demo.collections.assign"]'
        self.open("/collections/")
        before = int(self.texts(summer)[0])
        self.until_grid("collection", ["Unassigned", "Unassigned"])

        self.find(assign).click()
        self.until_text_in(".cm-toast-warning .cm-toast-message", "Tick at least one product first.")

        for index in (0, 1):
            self.find(f'.ag-row[row-index="{index}"] .ag-selection-checkbox input').click()
        Select(self.find("#block-collections_grid_toolbar select.cm-action-select")).select_by_value("summer")

        self.find(assign).click()
        self.until_text_in(".cm-dialog-root [data-cm-dialog-body]", "2 products → Summer basecamp")
        self.find(".cm-dialog-root .cm-dialog-btn-cancel").click()
        self.wait.until(lambda _: not self.find(".cm-dialog-root").is_displayed())
        self.assertEqual(self.texts(summer), [str(before)])
        self.until_grid("collection", ["Unassigned", "Unassigned"])

        self.find(assign).click()
        self.until_text_in(".cm-dialog-root [data-cm-dialog-body]", "2 products → Summer basecamp")
        self.find(".cm-dialog-root .cm-dialog-btn-confirm").click()
        self.until_text_in(".cm-toast-success .cm-toast-message", "2 assigned to Summer basecamp")
        self.until_texts(summer, [str(before + 2)])
        self.until_grid("collection", ["Summer basecamp", "Summer basecamp"])
        self.assertEqual(
            self.js("return window.GridView.byId.get('collections_grid_table').gridApi.getSelectedRows().length"), 0
        )

        self.open("/collections/")
        self.assertEqual(self.texts(summer), [str(before + 2)])
        self.until_grid("collection", ["Summer basecamp", "Summer basecamp"])

    def test_catalog_action_buttons_run_their_registered_handlers(self) -> None:
        self.open("/elements/actions/")
        self.find('#panel-live [data-action-id="notify"]').click()
        self.wait.until(lambda _: len(self.texts(".cm-toast")) == 1)
        refund = self.find('#panel-live [data-action-id="refund"]')
        self.assertFalse(refund.is_enabled())
        self.assertEqual(refund.get_attribute("title"), "Select an order first")

        self.find('#panel-live [data-action-id="archive"]').click()
        self.until_text_in(".cm-dialog-root [data-cm-dialog-title]", "Archive delivered orders?")
        self.find(".cm-dialog-root .cm-dialog-btn-cancel").click()
        self.wait.until(lambda _: not self.find(".cm-dialog-root").is_displayed())
        self.assertEqual(len(self.texts(".cm-toast")), 1)

        self.find('#panel-live [data-action-id="archive"]').click()
        self.wait.until(lambda _: self.find(".cm-dialog-root .cm-dialog-btn-confirm").is_displayed())
        self.find(".cm-dialog-root .cm-dialog-btn-confirm").click()
        self.wait.until(lambda _: len(self.texts(".cm-toast")) == 2)

    def test_catalog_elements_fulfill_interactive_contracts(self) -> None:
        # Dismissible callout hides immediately and stays dismissed on reload.
        self.open("/elements/info-blocks/")
        callout = "#panel-live #block-note_success"
        self.assertTrue(self.find(callout).is_displayed())
        self.find(f"{callout} [data-cm-content-dismiss]").click()
        self.wait.until(lambda _: not self.find(callout).is_displayed())
        self.open("/elements/info-blocks/")
        self.assertFalse(self.find(callout).is_displayed())

        # Columns catalog exposes column settings and reveals the hidden SKU column.
        self.open("/elements/columns/")
        sku_header = '#block-orders th[data-cm-col-key="sku"]'
        self.assertFalse(self.find(sku_header).is_displayed())
        self.find("#col-selector-btn-orders").click()
        self.wait.until(lambda _: "is-hidden" not in self.find("#col-selector-panel-orders").get_attribute("class"))
        self.find('#col-checkboxes-orders [data-cm-column-key="sku"] .cm-col-settings-chip-label').click()
        self.wait.until(lambda _: self.find(sku_header).is_displayed())

        # Toolbar client smart search narrows step by step and syncs q= to export links.
        self.open("/elements/toolbar/")
        search = self.find("#block-orders_toolbar [data-cm-toolbar-search]")
        visible_rows = (
            "return [...document.querySelectorAll('#block-orders tbody tr.cm-row')].filter((r) => !r.hidden).length"
        )
        for query, expected in (
            ("status:shipped", 3),
            ("status:shipped -online", 2),
            ("status:shipped -online +amount:>900", 1),
        ):
            search.clear()
            search.send_keys(query)
            self.wait.until(lambda _, want=expected: self.js(visible_rows) == want)
        pdf_href = self.find("#block-orders_toolbar .cm-export-btn--pdf").get_attribute("href")
        self.assertIn("q=status%3Ashipped", pdf_href)

        # Inline editing catalog reads the visitor cookie back on reload.
        self.open("/elements/inline-edit/")
        pending_id = next(
            cell.get_attribute("data-cm-row-id")
            for cell in self.browser.find_elements(By.CSS_SELECTOR, "#block-workflow_orders [data-cm-cell-edit]")
            if cell.find_element(By.CSS_SELECTOR, "select").get_attribute("value") == "pending"
        )
        view = f'[data-cm-cell-edit][data-cm-row-id="{pending_id}"] .cm-cell-edit-view'
        self.find("#panel-live .cm-table-edit-toggle").click()
        self.wait.until(lambda _: self.find("#panel-live .cm-table-edit-done").is_displayed())
        Select(self.find(f'select[data-cm-row-id="{pending_id}"]')).select_by_value("processing")
        self.find("#panel-live .cm-table-edit-done").click()
        self.until_texts(view, ["Processing"])
        self.open("/elements/inline-edit/")
        self.assertEqual(self.texts(view), ["Processing"])

    # ── layouts, reference pages ───────────────────────────────────────────

    def test_gallery_lightbox_closes_completely_every_way(self) -> None:
        self.open("/elements/gallery/")
        lightbox = ".cm-gallery-overlay"
        closers = {
            "escape": lambda: ActionChains(self.browser).send_keys(Keys.ESCAPE).perform(),
            "button": lambda: self.find("[data-cm-gallery-close]").click(),
            "backdrop": lambda: self.js("document.elementFromPoint(5, 500).click()"),
        }
        for name, close in closers.items():
            with self.subTest(close=name):
                self.find("[data-cm-gallery-open]").click()
                self.wait.until(lambda _: self.find(lightbox).is_displayed())
                close()
                self.wait.until(
                    lambda _: not self.find(lightbox).is_displayed(), message=f"{name} left the overlay on screen"
                )

    def test_composition_tabs_switch_panes_in_the_browser(self) -> None:
        self.open("/composition/")
        self.mark_document()
        requests = "return performance.getEntriesByType('resource').length"
        panes = {
            "overview": "composition_overview_area",
            "tables": "composition_tables_area",
            "split": "composition_split_area",
        }

        def shown() -> list[str]:
            return [name for name, area in panes.items() if self.find(f'[data-area-id="{area}"]').is_displayed()]

        def charts_drawn(tab: str) -> bool:
            charts = self.browser.find_elements(By.CSS_SELECTOR, f'[data-area-id="{panes[tab]}"] [data-cm-chart-root]')
            return all(chart.find_elements(By.CSS_SELECTOR, "canvas") for chart in charts)

        self.assertEqual(shown(), ["overview"])
        loaded = self.js(requests)
        for tab in ("tables", "split", "overview"):
            with self.subTest(tab=tab):
                self.find(f'[data-cm-tab-id="{tab}"]').click()
                self.wait.until(lambda _, tab=tab: shown() == [tab])
                self.assertEqual(self.find(f'[data-cm-tab-id="{tab}"]').get_attribute("aria-selected"), "true")
                self.wait.until(lambda _, tab=tab: charts_drawn(tab))
        self.assertEqual(self.js(requests), loaded, "switching tabs must not hit the network")
        self.assert_same_document()

    def test_catalog_tabs_switch_and_show_highlighted_python_and_wire_json(self) -> None:
        self.open("/elements/charts/")
        panels = ("live", "python", "wire", "owns")

        def shown() -> list[str]:
            return [name for name in panels if self.find(f"#panel-{name}").is_displayed()]

        self.assertEqual(shown(), ["live"])

        self.find("#tab-python").click()
        self.assertEqual(shown(), ["python"])
        self.assertEqual(self.find("#tab-python").get_attribute("aria-selected"), "true")
        self.assertEqual(self.find("#tab-live").get_attribute("aria-selected"), "false")
        source = self.find("#element-python")
        self.assertRegex(source.text, r"^def build_charts\(")
        self.assertIn("GridViewChart(", source.text)
        self.assertTrue(source.find_elements(By.CSS_SELECTOR, ".py-keyword"))

        self.find("#tab-python").send_keys(Keys.ARROW_RIGHT)
        self.assertEqual(shown(), ["wire"])
        document = json.loads(self.find("#element-wire").text)
        self.assertEqual(
            document["id"], self.find("#panel-live [data-cm-grid-view-spec]").get_attribute("data-spec-id")
        )
        self.assertTrue(self.find("#element-wire").find_elements(By.CSS_SELECTOR, ".json-key"))

        self.find("#tab-owns").click()
        self.assertEqual(shown(), ["owns"])
        self.find("#tab-live").click()
        self.assertEqual(shown(), ["live"])
        self.assertEqual(len(self.browser.find_elements(By.CSS_SELECTOR, "#panel-live [data-cm-chart-root] canvas")), 4)

    # KNOWN DEFECT (application): demo/static/demo/demo.css:262 `.boundary { display: grid }` beats the
    # `hidden` attribute, so on every showcase page the "Who owns what" panel (info.html:78) stays
    # visible above "Spec as wire JSON" and "View code". Remove the decorator once the stylesheet
    # hides `.boundary[hidden]`.

    def test_showcase_tabs_show_one_panel_at_a_time(self) -> None:
        self.open("/simple/")
        panels = ("boundary", "wire", "contract")
        self.find("#tab-contract").click()
        self.assertIn("def build_simple_table_spec(", self.find("#panel-contract").text)
        self.assertEqual([name for name in panels if self.find(f"#panel-{name}").is_displayed()], ["contract"])

    def test_showcase_tabs_reveal_the_wire_json_and_builder_source(self) -> None:
        self.open("/simple/")
        self.assertFalse(self.find("#panel-contract").is_displayed())
        self.find("#tab-contract").click()
        self.assertIn("def build_simple_table_spec(", self.find("#panel-contract").text)
        self.assertFalse(self.find("#panel-wire").is_displayed())
        self.find("#tab-wire").click()
        self.assertEqual(json.loads(self.find("#panel-wire pre").text)["id"], "products")
        self.assertFalse(self.find("#panel-contract").is_displayed())

    def test_wire_playground_validates_and_renders_what_is_submitted(self) -> None:
        status = "#wire-result .wire-status strong"
        self.open("/schema/")
        self.mark_document()
        self.assertEqual(self.texts(status), ["Valid"])
        self.assertTrue(self.find("#wire-result [data-cm-grid-view-spec]").is_displayed())

        self.find('[data-wire-sample="broken"]').click()
        self.until_texts(status, ["Validation failed"])
        self.until_text_in("#wire-result .wire-diagnostics", "missing_block")
        self.assertFalse(self.browser.find_elements(By.CSS_SELECTOR, "#wire-result [data-cm-grid-view-spec]"))

        self.find('[data-wire-sample="malformed"]').click()
        self.until_texts(status, ["Not valid JSON"])
        self.until_text_in("#wire-result .wire-diagnostics code", "INVALID_JSON")
        self.assertFalse(self.browser.find_elements(By.CSS_SELECTOR, "#wire-result [data-cm-grid-view-spec]"))

        self.find('[data-wire-sample="valid"]').click()
        self.until_texts(status, ["Valid"])
        document = json.loads(self.find("#wire-input").get_attribute("value"))
        table = next(block for block in document["blocks"] if block["type"] == "table")
        table["columns"][0]["label"] = "Reference no."
        table["rows"] = table["rows"][:3]
        self.js(
            "const input = document.getElementById('wire-input'); input.value = arguments[0];"
            "input.dispatchEvent(new Event('input', { bubbles: true }));",
            json.dumps(document),
        )
        self.find('.wire-editor button[type="submit"]').click()
        numbers = '#wire-result tbody tr[data-cm-row-id] td[data-cm-col-key="number"], #wire-result tbody tr.cm-row td[data-cm-col-key="number"]'
        self.wait.until(lambda _: len(set(self.texts(numbers))) == 3)
        self.assertEqual(self.texts("#wire-result th .cm-th-label")[0], "Reference no.")
        self.assertEqual(self.texts(status), ["Valid"])
        self.wait.until(lambda _: self.find("#wire-result [data-cm-chart-root] canvas").is_displayed())
        self.assert_same_document()

    def test_lazy_chart_swapped_into_a_plain_page_loads_its_library(self) -> None:
        self.open("/schema/")
        document = json.loads(self.find("#wire-input").get_attribute("value"))
        document["config"] = {**document.get("config", {}), "lazy": {"enabled": True}}
        charts = next(block for block in document["blocks"] if block["type"] == "charts")
        charts["lazy"] = {"endpoint": "/grid/lazy/?page=demo-composition&block_id=composition_revenue_chart"}
        self.open("/mcp/")
        self.assertEqual(self.js("return typeof window.echarts"), "undefined")
        self.js(
            "htmx.ajax('POST', '/schema/render/', { target: '#main-content', values: { wire: arguments[0],"
            " csrfmiddlewaretoken: document.querySelector('[name=csrfmiddlewaretoken]').value } });",
            json.dumps(document),
        )
        # The placeholder loads its block once it is scrolled into view.
        self.wait.until(lambda _: self.texts("#main-content [data-cm-grid-view-spec]"))
        self.js("document.querySelector('#main-content .cm-lazy-placeholder')?.scrollIntoView();")
        chart = "#block-composition_revenue_chart [data-cm-chart-root] canvas"
        self.wait.until(lambda browser: browser.find_elements(By.CSS_SELECTOR, chart))

    def test_grid_inserted_into_a_plain_page_loads_its_library_and_shows_picture_fallbacks(self) -> None:
        self.open("/mcp/")
        self.assertEqual(self.js("return typeof window.agGrid"), "undefined")
        self.browser.execute_async_script(
            """
            const [done] = arguments;
            fetch("/data-grid/").then((response) => response.text()).then((html) => {
              const grid = new DOMParser().parseFromString(html, "text/html").querySelector("[data-cm-grid-view-spec]");
              const config = grid.querySelector("script.cm-ag-grid-spec-config");
              const spec = JSON.parse(config.textContent);
              spec.columns.find((column) => column.id === "number").renderer = "image";
              config.textContent = JSON.stringify(spec);
              const main = document.getElementById("main-content");
              main.replaceChildren(document.importNode(grid, true));
              GridView.bootScope(main);
              done();
            });
            """
        )
        # No order number is the URL of a picture.
        picture = '#main-content .ag-row[row-index="0"] .cm-grid-img-cell'
        self.wait.until(
            lambda _: self.js(f"return document.querySelector('{picture} span')?.style.display") == "inline"
        )
        self.assertFalse(self.find(f"{picture} img").is_displayed())
