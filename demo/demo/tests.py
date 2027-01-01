"""Route, host-endpoint, and rendered-contract tests for the Django demo (no browser)."""

from __future__ import annotations

import io
import json
import re
import zipfile
from collections import Counter
from datetime import datetime
from html.parser import HTMLParser
from importlib.metadata import version
from urllib.parse import parse_qs, urlsplit
from zoneinfo import ZoneInfo

from django.test import Client, SimpleTestCase
from grid_view_spec import GridViewSpec, validate_spec

from demo.data import (
    CATEGORIES,
    CHANNELS,
    ORDER_STATUSES,
    REGIONS,
    get_customers,
    get_orders,
    get_products,
    get_recent_orders,
    revenue_by_month,
    sum_by,
)
from demo.showcases.element_specs import ELEMENT_ALIASES, ELEMENTS

# Every page linked from the sidebar, in sidebar order.
NAV_PATHS = (
    "/",
    "/install/",
    "/example/",
    "/data-grid/",
    "/simple/",
    "/filters/",
    "/workflows/",
    "/editing/",
    "/products/",
    "/product-tree/",
    "/collections/",
    "/composition/",
    "/formatters/",
    "/elements/tables/",
    "/schema/",
    "/mcp/",
)
PROSE_PATHS = frozenset({"/install/", "/mcp/"})  # documentation pages without a rendered spec
ELEMENT_PATHS = tuple(f"/elements/{element.slug}/" for element in ELEMENTS)
ALL_PATHS = tuple(dict.fromkeys(NAV_PATHS + ELEMENT_PATHS))
EXPORT_BUILDERS = ("example_dashboard", "products_simple", "sales_grid", "catalog_orders")
EXPORT_FORMATS = {
    "pdf": ("application/pdf", b"%PDF"),
    "xlsx": ("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", b"PK"),
}
STATUS_NAMES = {status: status.capitalize() for status in ORDER_STATUSES}

_VOID_TAGS = frozenset(
    {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}
)
_EMOJI = re.compile("[\U0001f000-\U0001faff\u2600-\u27bf\u2b00-\u2bff\ufe0f]")


class Node:
    """One parsed HTML element; just enough tree to query rendered pages."""

    def __init__(self, tag: str, attrs: dict[str, str | None], parent: Node | None) -> None:
        self.tag = tag
        self.attrs = attrs
        self.parent = parent
        self.children: list[Node | str] = []

    def __iter__(self):
        yield self
        for child in self.children:
            if isinstance(child, Node):
                yield from child

    @property
    def text(self) -> str:
        parts = [child if isinstance(child, str) else child.text for child in self.children]
        return " ".join("".join(parts).split())

    def has_class(self, name: str) -> bool:
        return name in (self.attrs.get("class") or "").split()

    def select(self, tag: str = "", cls: str = "", **attrs: object) -> list[Node]:
        """Descendants matching a tag, a class, and attributes (``True`` = present)."""
        wanted = {key.replace("_", "-"): value for key, value in attrs.items()}
        return [
            node
            for node in self
            if (not tag or node.tag == tag)
            and (not cls or node.has_class(cls))
            and all(key in node.attrs and (value is True or node.attrs[key] == value) for key, value in wanted.items())
        ]

    def one(self, tag: str = "", cls: str = "", **attrs: object) -> Node:
        found = self.select(tag, cls, **attrs)
        assert len(found) == 1, f"expected one {tag or '*'}.{cls} {attrs}, found {len(found)}"
        return found[0]


class _TreeBuilder(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = Node("#document", {}, None)
        self._open = self.root

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        node = Node(tag, dict(attrs), self._open)
        self._open.children.append(node)
        if tag not in _VOID_TAGS:
            self._open = node

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self._open.children.append(Node(tag, dict(attrs), self._open))

    def handle_endtag(self, tag: str) -> None:
        node: Node | None = self._open
        while node is not None and node.tag != tag:
            node = node.parent
        if node is not None and node.parent is not None:
            self._open = node.parent

    def handle_data(self, data: str) -> None:
        self._open.children.append(data)


def parse(html: str | bytes) -> Node:
    builder = _TreeBuilder()
    builder.feed(html.decode() if isinstance(html, bytes) else html)
    return builder.root


def table_rows(dom: Node, block_id: str = "") -> list[dict[str, str]]:
    """Body rows of a rendered simple table as ``{column key: cell text}``."""
    scope = dom.one(id=f"block-{block_id}") if block_id else dom
    return [
        {
            # An editable cell also holds its hidden editor; the visible part is the view span.
            cell.attrs["data-cm-col-key"]: (cell.select(cls="cm-cell-edit-view") or [cell])[0].text
            for cell in row.select("td", data_cm_col_key=True)
        }
        for row in scope.select("tr", data_cm_row_id=True)
    ]


def export_links(dom: Node) -> dict[str, set[str]]:
    """Export format -> distinct hrefs (the toolbar repeats its actions for narrow screens)."""
    links: dict[str, set[str]] = {}
    for link in dom.select("a"):
        match = re.match(r"/grid/export/(\w+)/", str(link.attrs.get("href") or ""))
        if match:
            links.setdefault(match.group(1), set()).add(str(link.attrs["href"]))
    return links


def facet_counts(dom: Node, param: str) -> dict[str, int]:
    """Option value -> count shown in one multiselect filter."""
    control = dom.one(data_filter_param=param)
    return {
        str(option.attrs["value"]): int(str(option.attrs["data-cm-facet-count"]))
        for option in control.select("input", data_cm_facet_count=True)
    }


def kpi_values(dom: Node) -> dict[str, str]:
    """Label -> value of every KPI card or summary card on the page."""
    values = {}
    for card in dom.select(cls="cm-kpi-body"):
        values[card.select(cls="cm-kpi-label")[0].text] = card.select(cls="cm-kpi-value")[0].text
    return values


def usd(amount: float, digits: int = 0) -> str:
    return f"${amount:,.{digits}f}"


def specs_rendered_by(response) -> list[GridViewSpec]:
    """Every GridViewSpec a view handed to its templates."""
    found: dict[int, GridViewSpec] = {}
    for context in response.context or ():
        for layer in context.dicts:
            for value in layer.values():
                candidates = (value, getattr(value, "spec", None))
                for item in candidates:
                    if isinstance(item, GridViewSpec):
                        found[id(item)] = item
    return list(found.values())


class SitePagesTests(SimpleTestCase):
    """Read-only matrix over every page: fetched once, asserted per concern."""

    @classmethod
    def setUpClass(cls) -> None:
        super().setUpClass()
        client = Client()
        cls.responses = {path: client.get(path) for path in ALL_PATHS}
        cls.pages = {
            path: parse(response.content) for path, response in cls.responses.items() if response.status_code == 200
        }

    def test_every_page_renders_inside_the_shell_with_its_nav_entry_current(self) -> None:
        for path in ALL_PATHS:
            with self.subTest(path=path):
                self.assertEqual(self.responses[path].status_code, 200)
                dom = self.pages[path]
                self.assertEqual(dom.one("html").attrs["lang"], "en")
                self.assertTrue(dom.one("h1").text)
                current = dom.one("nav", id="site-nav").select("a", aria_current="page")
                expected = "/elements/tables/" if path.startswith("/elements/") else path
                self.assertEqual([link.attrs["href"] for link in current], [expected])

    def test_sidebar_links_to_every_page_exactly_once(self) -> None:
        nav = self.pages["/"].one("nav", id="site-nav")
        internal = [link.attrs["href"] for link in nav.select("a") if str(link.attrs["href"]).startswith("/")]
        self.assertEqual(tuple(internal), NAV_PATHS)

    def test_showcase_pages_render_a_spec_root_and_prose_pages_do_not(self) -> None:
        for path in ALL_PATHS:
            with self.subTest(path=path):
                roots = self.pages[path].one("main").select(data_cm_grid_view_spec=True)
                if path in PROSE_PATHS:
                    self.assertEqual(roots, [])
                else:
                    self.assertTrue(roots)
                    self.assertTrue(all(root.attrs.get("data-spec-id") for root in roots))

    def test_every_spec_a_page_renders_passes_validation(self) -> None:
        for path in ALL_PATHS:
            if path in PROSE_PATHS:
                continue
            with self.subTest(path=path):
                specs = specs_rendered_by(self.responses[path])
                self.assertTrue(specs)
                for spec in specs:
                    result = validate_spec(spec)
                    self.assertTrue(result.ok, [(item.code, item.message) for item in result.diagnostics])
                rendered_ids = {
                    root.attrs["data-spec-id"] for root in self.pages[path].select(data_cm_grid_view_spec=True)
                }
                self.assertLessEqual(rendered_ids, {spec.id for spec in specs})

    def test_every_chart_follows_the_page_theme(self) -> None:
        charts_seen = 0
        for path in ALL_PATHS:
            for chart in self.pages[path].select(data_cm_chart_config=True):
                with self.subTest(path=path, chart=chart.attrs.get("data-cm-chart-id")):
                    config = json.loads(str(chart.attrs["data-cm-chart-config"]))
                    self.assertEqual(config.get("echartsTheme"), "auto")
                    charts_seen += 1
        # Home, dashboard (4), composition (3), playground, catalog charts (4) and layout.
        self.assertGreaterEqual(charts_seen, 14)

    def test_no_page_contains_inline_scripts(self) -> None:
        """What a strict Content-Security-Policy would block, on every page and fragment markup."""
        for path in ALL_PATHS:
            with self.subTest(path=path):
                dom = self.pages[path]
                code = [
                    node.text
                    for node in dom.select("script")
                    if not node.attrs.get("src") and node.attrs.get("type") != "application/json"
                ]
                handlers = [
                    (node.tag, name)
                    for node in dom
                    for name, value in node.attrs.items()
                    # HTMX evaluates `hx-on` and `js:` values.
                    if re.match(r"on|hx-on", name) or re.match(r"\s*(javascript|js):", value or "", re.I)
                ]
                self.assertEqual((code, handlers), ([], []))

    def test_no_page_loads_media_from_another_host(self) -> None:
        for path in ALL_PATHS:
            with self.subTest(path=path):
                dom = self.pages[path]
                media = [
                    str(node.attrs.get(attr) or "")
                    for node in dom
                    if node.tag in ("img", "source", "video", "picture", "image", "object", "embed")
                    for attr in ("src", "srcset", "poster", "href", "data", "data-src")
                ]
                media += [str(node.attrs["href"]) for node in dom.select("link", rel="icon")]
                self.assertEqual([url for url in media if re.match(r"(https?:)?//", url)], [])
                inline_css = " ".join(str(node.attrs.get("style") or "") for node in dom)
                inline_css += " ".join(node.text for node in dom.select("style"))
                self.assertNotRegex(inline_css, r"url\(\s*['\"]?(https?:)?//")
        gallery = self.pages["/elements/gallery/"].one("main").select("img")
        self.assertTrue(gallery)
        self.assertTrue(all(str(image.attrs["src"]).startswith("/static/") for image in gallery))

    def test_navigation_and_headings_contain_no_emoji(self) -> None:
        for path in ALL_PATHS:
            with self.subTest(path=path):
                dom = self.pages[path]
                texts = [dom.one("nav", id="site-nav").text, dom.one("header", cls="app-bar").text]
                texts += [node.text for node in dom if node.tag in ("h1", "h2", "h3", "h4", "h5", "h6", "title")]
                self.assertEqual([text for text in texts if _EMOJI.search(text)], [])

    def test_money_columns_of_server_rendered_tables_show_dollars(self) -> None:
        tables = {
            "/simple/": ("products_table", "price", 10),
            "/products/": ("catalog_table", "price", 36),
            "/example/": ("example_worklist", "amount", 10),
            "/filters/": ("filter_lab_orders", "amount", 12),
            "/workflows/": ("workflow_orders", "amount", 15),
            "/elements/tables/": ("", "price", 1),
        }
        for path, (block_id, column, minimum) in tables.items():
            with self.subTest(path=path):
                cells = [row[column] for row in table_rows(self.pages[path], block_id)]
                self.assertGreaterEqual(len(cells), minimum)
                for cell in cells:
                    self.assertRegex(cell, r"^\$\d{1,3}(,\d{3})*\.\d{2}$")

    def test_catalog_pages_show_live_preview_python_and_wire_json(self) -> None:
        for element in ELEMENTS:
            with self.subTest(slug=element.slug):
                dom = self.pages[f"/elements/{element.slug}/"]
                self.assertEqual(dom.one("h1").text, str(element.label))
                live, python, wire = (dom.one(id=f"panel-{name}") for name in ("live", "python", "wire"))
                for name in ("live", "python", "wire", "owns"):
                    self.assertEqual(dom.one(role="tab", aria_controls=f"panel-{name}").tag, "button")
                self.assertNotIn("hidden", live.attrs)
                preview = live.one(data_cm_grid_view_spec=True)
                self.assertIn("hidden", python.attrs)
                self.assertRegex(python.one("code").text, r"^def build_\w+\(")
                document = json.loads(wire.one("pre").text)
                self.assertEqual(document["id"], preview.attrs["data-spec-id"])
                self.assertTrue(document["blocks"])

    def test_export_links_cover_exactly_the_builders_under_test(self) -> None:
        linked = {
            parse_qs(urlsplit(href).query)["builder"][0]
            for dom in self.pages.values()
            for hrefs in export_links(dom).values()
            for href in hrefs
        }
        self.assertEqual(linked, set(EXPORT_BUILDERS))

    def test_formatter_page_converts_one_instant_into_each_declared_timezone(self) -> None:
        rows = table_rows(self.pages["/formatters/"], "formatter_dates")
        self.assertGreaterEqual(len(rows), 4)
        for row in rows:
            with self.subTest(order=row["number"]):
                instant = datetime.fromisoformat(row["iso"])
                self.assertEqual(
                    row["new_york"], instant.astimezone(ZoneInfo("America/New_York")).strftime("%m/%d/%Y %H:%M:%S")
                )
                self.assertEqual(row["kyiv"], instant.astimezone(ZoneInfo("Europe/Kyiv")).strftime("%d.%m.%Y %H:%M:%S"))
                self.assertEqual(row["tokyo_time"], instant.astimezone(ZoneInfo("Asia/Tokyo")).strftime("%H:%M:%S"))

    def test_mcp_page_shows_a_real_validation_envelope_and_install_page_the_django_path(self) -> None:
        mcp = self.pages["/mcp/"].one("main").text
        for expected in ("gridview_validate", "gridview_apply_patch", "missing_block"):
            self.assertIn(expected, mcp)
        install = self.pages["/install/"].one("main").text
        for expected in ("grid-view-spec[django]", "grid_view_spec.backends.django", "render_grid_view_spec"):
            self.assertIn(expected, install)


class HeaderVersionTests(SimpleTestCase):
    def test_header_shows_the_running_package_version(self) -> None:
        self.assertContains(self.client.get("/install/"), f"v{version('grid-view-spec')}</span>")


class RoutingAndLanguageTests(SimpleTestCase):
    def test_unknown_routes_and_legacy_redirects(self) -> None:
        self.assertEqual(self.client.get("/elements/no-such-component/").status_code, 404)
        self.assertEqual(self.client.get("/all-in/").status_code, 404)
        self.assertRedirects(self.client.get("/integration/"), "/install/", fetch_redirect_response=False)
        for slug, target in ELEMENT_ALIASES.items():
            with self.subTest(slug=slug):
                self.assertRedirects(
                    self.client.get(f"/elements/{slug}/"), f"/elements/{target}/", fetch_redirect_response=False
                )

    def test_language_switch_changes_the_document_language_and_back(self) -> None:
        for language in ("uk", "en"):
            with self.subTest(language=language):
                switched = self.client.post("/i18n/setlang/", {"language": language, "next": "/simple/"})
                self.assertRedirects(switched, "/simple/", fetch_redirect_response=False)
                for path in ("/simple/", "/example/", "/elements/charts/"):
                    response = self.client.get(path)
                    self.assertEqual(response.status_code, 200)
                    dom = parse(response.content)
                    self.assertEqual(dom.one("html").attrs["lang"], language)
                    self.assertTrue(dom.one("main").select(data_cm_grid_view_spec=True))

    def test_reset_links_clear_per_visitor_state(self) -> None:
        for path, cookie in (
            ("/workflows/", "demo_workflow"),
            ("/editing/", "demo_editing"),
            ("/product-tree/", "demo_product_tree"),
            ("/collections/", "demo_collections"),
        ):
            with self.subTest(path=path):
                response = self.client.get(f"{path}?reset=1")
                self.assertRedirects(response, path, fetch_redirect_response=False)
                self.assertEqual(response.cookies[cookie].value, "")


class DatasetTests(SimpleTestCase):
    def test_orders_are_deterministic_and_internally_consistent(self) -> None:
        orders = get_orders()
        self.assertEqual(len(orders), 2400)
        self.assertEqual(get_orders.__wrapped__(), orders)
        products = {product["sku"]: product for product in get_products()}
        customers = {customer["name"]: customer for customer in get_customers()}
        self.assertEqual((len(products), len(customers)), (36, 22))
        self.assertEqual([order["id"] for order in orders], list(range(1, 2401)))
        self.assertEqual([order["date"] for order in orders], sorted(order["date"] for order in orders))
        for order in orders:
            product, customer = products[order["sku"]], customers[order["customer"]]
            self.assertEqual(order["amount"], round(order["qty"] * order["unit_price"], 2))
            self.assertGreater(order["qty"], 0)
            self.assertEqual(
                (order["product"], order["category"], order["unit_price"]),
                (product["name"], product["category"], product["price"]),
            )
            self.assertEqual(
                (order["region"], order["country"], order["channel"]),
                (customer["region"], customer["country"], customer["channel"]),
            )
        self.assertEqual({order["status"] for order in orders}, set(ORDER_STATUSES))
        self.assertEqual({order["region"] for order in orders}, set(REGIONS))
        self.assertEqual({order["channel"] for order in orders}, set(CHANNELS))
        self.assertEqual({product["category"] for product in products.values()}, set(CATEGORIES))

    def test_aggregates_add_up_to_the_order_book(self) -> None:
        orders = get_orders()
        total = sum(order["amount"] for order in orders)
        months = revenue_by_month(orders)
        self.assertEqual(len(months), 12)
        self.assertAlmostEqual(sum(month["revenue"] for month in months), total, places=2)
        self.assertEqual(sum(month["orders"] for month in months), len(orders))
        self.assertEqual(sum(month["units"] for month in months), sum(order["qty"] for order in orders))
        for key, values in (("region", REGIONS), ("category", CATEGORIES), ("channel", CHANNELS)):
            with self.subTest(key=key):
                groups = sum_by(orders, key)
                self.assertEqual({group[key] for group in groups}, set(values))
                self.assertAlmostEqual(sum(group["revenue"] for group in groups), total, places=2)
                self.assertEqual(sum(group["orders"] for group in groups), len(orders))
                self.assertEqual(groups, sorted(groups, key=lambda group: -group["revenue"]))
        self.assertEqual([order["id"] for order in get_recent_orders(3)], [2400, 2399, 2398])


class OrdersGridEndpointTests(SimpleTestCase):
    """``/data-grid/rows/``: the host side of the AG Grid infinite row model."""

    def rows(self, **params: object) -> dict:
        query = {key: value if isinstance(value, str) else json.dumps(value) for key, value in params.items()}
        response = self.client.get("/data-grid/rows/", query)
        self.assertEqual(response.status_code, 200)
        return response.json()

    def test_blocks_are_sliced_by_start_and_end_row(self) -> None:
        orders = get_orders()
        cases = {(0, 100): 100, (100, 150): 50, (2350, 2450): 50, (2400, 2500): 0}
        for (start, end), size in cases.items():
            with self.subTest(start=start, end=end):
                payload = self.rows(startRow=str(start), endRow=str(end))
                self.assertEqual(payload["lastRow"], 2400)
                self.assertEqual([row["id"] for row in payload["data"]], [o["id"] for o in orders[start:end]])
                self.assertEqual(len(payload["data"]), size)
        first = self.rows(startRow="0", endRow="1")["data"][0]
        self.assertEqual(first["status"], STATUS_NAMES[orders[0]["status"]])
        self.assertEqual(first["amount"], orders[0]["amount"])

    def test_sort_model_orders_the_whole_result_before_slicing(self) -> None:
        orders = get_orders()
        for column, direction in (("amount", "desc"), ("amount", "asc"), ("customer", "asc"), ("date", "desc")):
            with self.subTest(column=column, direction=direction):
                payload = self.rows(startRow="0", endRow="40", sort=[{"colId": column, "sort": direction}])
                values = [row[column] for row in payload["data"]]
                expected = sorted((order[column] for order in orders), reverse=direction == "desc")[:40]
                self.assertEqual(values, expected)
                self.assertEqual(payload["lastRow"], 2400)

    def test_filters_and_search_narrow_rows_and_the_reported_total(self) -> None:
        orders = get_orders()
        europe = [o for o in orders if o["region"] == "Europe"]
        europe_shipped = [o for o in europe if o["status"] == "shipped"]
        tents = [o for o in orders if o["category"] == "Tents"]
        big = [o for o in orders if o["amount"] > 2000]
        cases = {
            "set filter": ({"filters": {"region": {"values": ["Europe"]}}}, europe),
            "two set filters": (
                {"filters": {"region": {"values": ["Europe"]}, "status": {"values": ["Shipped"]}}},
                europe_shipped,
            ),
            "toolbar category": ({"category": "Tents"}, tents),
            "numeric expression": ({"filters": {"amount": {"filterType": "cm-expr", "expr": ">2000"}}}, big),
            "scoped search": ({"q": "region:Europe"}, europe),
            "unknown column filter is ignored": ({"filters": {"nope": {"values": ["x"]}}}, list(orders)),
        }
        for name, (params, expected) in cases.items():
            with self.subTest(case=name):
                self.assertTrue(0 < len(expected))
                payload = self.rows(startRow="0", endRow="3000", **params)
                self.assertEqual(payload["lastRow"], len(expected))
                self.assertEqual([row["id"] for row in payload["data"]], [order["id"] for order in expected])
        for filters in ("{not json", '{"region": 5}'):
            self.assertEqual(self.client.get("/data-grid/rows/", {"filters": filters}).status_code, 400)

    def test_free_text_search_matches_any_searchable_column(self) -> None:
        payload = self.rows(startRow="0", endRow="3000", q="ridgeline")
        expected = [order["id"] for order in get_orders() if "ridgeline" in order["product"].lower()]
        self.assertEqual([row["id"] for row in payload["data"]], expected)
        self.assertEqual(payload["lastRow"], len(expected))
        self.assertEqual(self.rows(q="no-such-term-anywhere"), {"data": [], "lastRow": 0})

    def test_set_filter_dictionary_counts_follow_the_other_filters_but_not_its_own(self) -> None:
        orders = get_orders()
        everything = self.rows(action="dictionary", field="region")["values"]
        self.assertEqual([item["value"] for item in everything], list(REGIONS))
        self.assertEqual({i["value"]: i["count"] for i in everything}, Counter(o["region"] for o in orders))
        narrowed = self.rows(
            action="dictionary",
            field="region",
            filters={"region": {"values": ["Europe"]}, "channel": {"values": ["Online"]}},
        )["values"]
        self.assertEqual(
            {item["value"]: item["count"] for item in narrowed},
            Counter(o["region"] for o in orders if o["channel"] == "Online"),
        )
        statuses = self.rows(action="dictionary", field="status")["values"]
        self.assertEqual([item["value"] for item in statuses], [STATUS_NAMES[s] for s in ORDER_STATUSES])
        rejected = self.client.get("/data-grid/rows/", {"action": "dictionary", "field": "customer"})
        self.assertEqual(rejected.status_code, 400)

    def test_page_declares_the_datasource_and_exports_for_the_selected_category(self) -> None:
        dom = parse(self.client.get("/data-grid/?category=Tents,Packs").content)
        checked = [
            option.attrs["value"] for option in dom.one(data_filter_param="category").select("input", checked=True)
        ]
        self.assertEqual(checked, ["Tents", "Packs"])
        exports = export_links(dom)
        self.assertEqual(set(exports), {"pdf", "xlsx"})
        for hrefs in exports.values():
            self.assertTrue(all("builder=sales_grid" in href for href in hrefs))


class ProductTableTests(SimpleTestCase):
    """``/simple/``: search, filters, and paging are query parameters handled by the host."""

    def test_query_parameters_select_the_rendered_rows(self) -> None:
        products = get_products()
        skus = [product["sku"] for product in products]
        climbing = [p["sku"] for p in products if p["category"] == "Climbing"]
        out_of_stock = [p["sku"] for p in products if p["stock"] == 0]
        cases = {
            "default page": ("", skus[:10], 36),
            "second page": ("?page=2", skus[10:20], 36),
            "page size": ("?page_size=20&page=2", skus[20:36], 36),
            "page past the end clamps": ("?page=99", skus[30:36], 36),
            "unsupported page size falls back": ("?page_size=7", skus[:10], 36),
            "non-numeric page falls back": ("?page=abc", skus[:10], 36),
            "category filter": ("?category=Climbing", climbing, len(climbing)),
            "availability filter": ("?availability=Out+of+stock&page_size=50", out_of_stock, len(out_of_stock)),
            "scoped search": ("?q=category:Climbing", climbing, len(climbing)),
            "numeric search": (
                "?q=price:>500",
                [p["sku"] for p in products if p["price"] > 500],
                sum(p["price"] > 500 for p in products),
            ),
            "search and filter combine": (
                "?q=harness&category=Climbing",
                [p["sku"] for p in products if "Harness" in p["name"]],
                2,
            ),
            "no match": ("?q=zzzz", [], 0),
        }
        for name, (query, expected, total) in cases.items():
            for endpoint in ("/simple/", "/simple/fragment/"):
                with self.subTest(case=name, endpoint=endpoint):
                    response = self.client.get(endpoint + query)
                    self.assertEqual(response.status_code, 200)
                    dom = parse(response.content)
                    self.assertEqual([row["sku"] for row in table_rows(dom, "products_table")], expected)
                    self.assertEqual(
                        int(dom.one(data_cm_pagination_total=True).attrs["data-cm-pagination-total"]), total
                    )
                    self.assertEqual(bool(dom.select("nav", id="site-nav")), endpoint == "/simple/")

    def test_filter_state_is_echoed_in_controls_and_export_links(self) -> None:
        dom = parse(self.client.get("/simple/?q=tent&category=Tents").content)
        search = dom.one(id="block-products_toolbar").select("input", type="search")
        self.assertEqual([box.attrs["value"] for box in search], ["tent"])
        selected = dom.one(data_filter_param="category").select("input", checked=True)
        self.assertEqual([option.attrs["value"] for option in selected], ["Tents"])
        exports = export_links(dom)
        self.assertEqual(set(exports), {"pdf", "xlsx"})
        for hrefs in exports.values():
            for href in hrefs:
                for state in ("builder=products_simple", "q=tent", "category=Tents"):
                    self.assertIn(state, href)


class DashboardAndFacetTests(SimpleTestCase):
    """``/example/`` and ``/filters/``: every number comes from one filtered slice."""

    def test_dashboard_kpis_and_order_list_follow_the_filters(self) -> None:
        orders = tuple(reversed(get_orders()))
        cases = {
            "": orders,
            "?region=Europe": [o for o in orders if o["region"] == "Europe"],
            "?region=Europe&region=Asia-Pacific&status=returned": [
                o for o in orders if o["region"] in ("Europe", "Asia-Pacific") and o["status"] == "returned"
            ],
            "?category=Tents,Packs&channel=Online": [
                o for o in orders if o["category"] in ("Tents", "Packs") and o["channel"] == "Online"
            ],
            "?q=tent%2Beurope": [o for o in orders if "tent" in o["product"].lower() and o["region"] == "Europe"],
            "?region=Europe&page=2&page_size=25": [o for o in orders if o["region"] == "Europe"],
        }
        for query, expected in cases.items():
            with self.subTest(query=query):
                dom = parse(self.client.get("/example/" + query).content)
                revenue = sum(order["amount"] for order in expected)
                kpis = kpi_values(dom.one(id="dashboard-summary"))
                self.assertEqual(kpis["Revenue"], usd(revenue))
                self.assertEqual(kpis["Orders"], f"{len(expected):,}")
                self.assertEqual(kpis["Average order value"], usd(revenue / len(expected), 2))
                page, size = (2, 25) if "page=2" in query else (1, 10)
                listed = [row["number"] for row in table_rows(dom.one(id="dashboard-orders"))]
                self.assertEqual(listed, [o["number"] for o in expected[(page - 1) * size : page * size]])
                total = dom.one(id="dashboard-orders").one(data_cm_pagination_total=True)
                self.assertEqual(int(total.attrs["data-cm-pagination-total"]), len(expected))

    def test_dashboard_with_no_matching_orders_renders_placeholders(self) -> None:
        response = self.client.get("/example/?q=zzzz")
        self.assertEqual(response.status_code, 200)
        dom = parse(response.content)
        kpis = kpi_values(dom.one(id="dashboard-summary"))
        self.assertEqual((kpis["Revenue"], kpis["Orders"], kpis["Average order value"]), ("$0", "0", "—"))
        self.assertEqual(table_rows(dom.one(id="dashboard-orders")), [])

    def test_dashboard_htmx_requests_return_only_the_parts_that_change(self) -> None:
        filtered = parse(self.client.get("/example/?region=Europe", headers={"HX-Request": "true"}).content)
        self.assertEqual(filtered.select("nav", id="site-nav"), [])
        self.assertEqual(
            {root.attrs["data-spec-id"] for root in filtered.select(data_cm_grid_view_spec=True)},
            {"example_dashboard", "example_orders"},
        )
        self.assertTrue(filtered.one(id="dashboard-orders").attrs.get("hx-swap-oob"))
        paged = parse(
            self.client.get(
                "/example/?region=Europe&page=2", headers={"HX-Request": "true", "HX-Target": "dashboard-orders"}
            ).content
        )
        self.assertEqual(
            [root.attrs["data-spec-id"] for root in paged.select(data_cm_grid_view_spec=True)], ["example_orders"]
        )
        europe = [o["number"] for o in reversed(get_orders()) if o["region"] == "Europe"]
        self.assertEqual([row["number"] for row in table_rows(paged)], europe[10:20])
        restored = parse(
            self.client.get("/example/", headers={"HX-Request": "true", "HX-History-Restore-Request": "true"}).content
        )
        self.assertTrue(restored.select("nav", id="site-nav"))

    def test_facet_counts_apply_every_other_filter_but_not_their_own(self) -> None:
        samples = {"/example/": tuple(get_orders()), "/filters/": get_recent_orders(400)}
        selections = (
            {},
            {"region": ["Europe"]},
            {"region": ["Europe", "Latin America"], "status": ["shipped"]},
            {"category": ["Lighting"], "channel": ["Retail"]},
        )
        for path, sample in samples.items():
            for selection in selections:
                with self.subTest(path=path, selection=selection):
                    dom = parse(self.client.get(path, selection).content)
                    for param in ("region", "status", "category", "channel"):
                        others = {key: values for key, values in selection.items() if key != param}
                        reachable = [o for o in sample if all(o[key] in values for key, values in others.items())]
                        expected = Counter(order[param] for order in reachable)
                        shown = facet_counts(dom, param)
                        self.assertEqual({value: count for value, count in shown.items() if count}, dict(expected))
                        checked = dom.one(data_filter_param=param).select("input", checked=True)
                        self.assertEqual([box.attrs["value"] for box in checked], selection.get(param, []))

    def test_selected_option_without_matches_stays_checked(self) -> None:
        dom = parse(self.client.get("/filters/?category=Lighting&channel=Retail&status=returned").content)
        self.assertEqual(facet_counts(dom, "status")["returned"], 0, "precondition: selected option has no matches")
        option = dom.one(data_filter_param="status").one("input", value="returned")
        self.assertIn("checked", option.attrs)

    def test_filter_lab_summary_and_rows_follow_the_selection(self) -> None:
        sample = get_recent_orders(400)
        cases = {
            "": sample,
            "?region=Europe": [o for o in sample if o["region"] == "Europe"],
            "?region=Europe&status=shipped&page=2": [
                o for o in sample if o["region"] == "Europe" and o["status"] == "shipped"
            ],
        }
        for query, expected in cases.items():
            for endpoint, headers in (
                ("/filters/", {}),
                ("/filters/", {"HX-Request": "true"}),
                ("/filters/fragment/", {}),
            ):
                with self.subTest(query=query, endpoint=endpoint, htmx=bool(headers)):
                    dom = parse(self.client.get(endpoint + query, headers=headers).content)
                    cards = kpi_values(dom)
                    self.assertEqual(cards["Matching orders"], f"{len(expected):,}")
                    self.assertEqual(cards["Matching revenue"], usd(sum(o["amount"] for o in expected)))
                    page = 2 if "page=2" in query else 1
                    self.assertEqual(
                        [row["number"] for row in table_rows(dom, "filter_lab_orders")],
                        [o["number"] for o in expected[(page - 1) * 12 : page * 12]],
                    )
                    self.assertEqual(bool(dom.select("nav", id="site-nav")), endpoint == "/filters/" and not headers)

    def test_filter_lab_selection_without_orders_disables_dead_options(self) -> None:
        sample = get_recent_orders(400)
        dom = parse(self.client.get("/filters/?status=returned").content)
        alive = {o["region"] for o in sample if o["status"] == "returned"}
        for option in dom.one(data_filter_param="region").select("input", data_cm_facet_count=True):
            with self.subTest(region=option.attrs["value"]):
                self.assertEqual("disabled" in option.attrs, option.attrs["value"] not in alive)


class WorkflowEditTests(SimpleTestCase):
    """``/workflows/edit/<id>/``: the host accepts or rejects each status change."""

    def page_rows(self) -> dict[int, dict]:
        return {row["id"]: row for row in self.client.get("/workflows/").context["rows"]}

    def post(self, order_id: int, body: object):
        data = body if isinstance(body, str) else json.dumps(body)
        return self.client.post(f"/workflows/edit/{order_id}/", data=data, content_type="application/json")

    def order_with(self, status: str) -> int:
        return next(order_id for order_id, row in self.page_rows().items() if row["status"] == status)

    def test_page_lists_orders_of_every_status(self) -> None:
        rows = self.page_rows()
        self.assertEqual(Counter(row["status"] for row in rows.values()), dict.fromkeys(ORDER_STATUSES, 3))
        dom = parse(self.client.get("/workflows/").content)
        shown = table_rows(dom, "workflow_orders")
        self.assertEqual([row["number"] for row in shown], [row["number"] for row in rows.values()])
        self.assertEqual([row["status"] for row in shown], [STATUS_NAMES[row["status"]] for row in rows.values()])

    def test_allowed_transitions_are_saved_for_this_visitor_only(self) -> None:
        order_id = self.order_with("pending")
        for status in ("processing", "shipped", "delivered", "returned"):
            with self.subTest(status=status):
                response = self.post(order_id, {"status": status})
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json(), {"status": "ok", "id": order_id, "status_value": status})
                self.assertEqual(self.page_rows()[order_id]["status"], status)
        self.assertEqual(
            {row["id"]: row for row in Client().get("/workflows/").context["rows"]}[order_id]["status"], "pending"
        )

    def test_rejected_changes_answer_400_and_leave_the_order_unchanged(self) -> None:
        pending, delivered, returned = (self.order_with(s) for s in ("pending", "delivered", "returned"))
        unknown = max(order["id"] for order in get_orders()) + 1
        before = self.page_rows()
        cases = {
            "skips a step": (pending, {"status": "delivered"}),
            "moves backwards": (delivered, {"status": "pending"}),
            "same status": (pending, {"status": "pending"}),
            "terminal status": (returned, {"status": "delivered"}),
            "unknown status": (pending, {"status": "lost"}),
            "missing status": (pending, {}),
            "non-string status": (pending, {"status": 3}),
            "array body": (pending, ["processing"]),
            "not json": (pending, "status=processing"),
            "order outside the sample": (unknown, {"status": "processing"}),
            "order not on this page": (1, {"status": "returned"}),
        }
        for name, (order_id, body) in cases.items():
            with self.subTest(case=name):
                response = self.post(order_id, body)
                self.assertEqual(response.status_code, 400)
                self.assertEqual(response.json()["status"], "error")
                self.assertTrue(response.json()["detail"])
                self.assertNotIn("demo_workflow", response.cookies)
        self.assertEqual(self.page_rows(), before)
        self.assertEqual(self.client.get(f"/workflows/edit/{pending}/").status_code, 405)


class ProductTreeTests(SimpleTestCase):
    """``/product-tree/move/`` and ``/product-tree/details/<id>/``."""

    def move(self, source: str, target: str, position: str):
        return self.client.post("/product-tree/move/", {"source_id": source, "target_id": target, "position": position})

    def detail(self, item_id: str) -> str:
        response = self.client.get(f"/product-tree/details/{item_id}/")
        self.assertEqual(response.status_code, 200)
        return parse(response.content).text

    def test_details_for_products_categories_and_unknown_items(self) -> None:
        product = next(p for p in get_products() if p["sku"] == "CLB-420")
        sold = [o for o in get_orders() if o["sku"] == "CLB-420"]
        text = self.detail("CLB-420")
        for expected in (
            product["name"],
            "CLB-420",
            "Climbing",
            usd(product["price"], 2),
            f"{len(sold):,}",
            usd(sum(o["amount"] for o in sold)),
        ):
            self.assertIn(expected, text)
        category = self.detail("category:Climbing")
        members = [p for p in get_products() if p["category"] == "Climbing"]
        self.assertIn("7 products", category)
        for member in members:
            self.assertIn(member["name"], category)
        self.assertIn(usd(sum(o["amount"] for o in get_orders() if o["category"] == "Climbing")), category)
        for missing in ("NOPE-1", "category:Nope"):
            with self.subTest(item=missing):
                self.assertEqual(self.client.get(f"/product-tree/details/{missing}/").status_code, 404)

    def test_accepted_moves_rearrange_the_tree_for_this_visitor(self) -> None:
        moved = self.move("TNT-140", "category:Climbing", "inside")
        self.assertEqual(moved.status_code, 200)
        self.assertEqual(moved.json()["products"]["Climbing"][-1], "TNT-140")
        self.assertNotIn("TNT-140", moved.json()["products"]["Tents"])
        self.assertIn("8 products", self.detail("category:Climbing"))
        self.assertIn("5 products", self.detail("category:Tents"))
        after = self.move("TNT-101", "TNT-121", "after")
        self.assertEqual(after.json()["products"]["Tents"][:3], ["TNT-102", "TNT-110", "TNT-121"])
        self.assertEqual(after.json()["products"]["Tents"][3], "TNT-101")
        reordered = self.move("category:Tents", "category:Camp kitchen", "after")
        self.assertEqual(reordered.json()["categories"][-1], "Tents")
        self.assertEqual(reordered.json()["categories"][0], "Sleep systems")
        tree = parse(self.client.get("/product-tree/").content).one(data_cm_nav_tree="product_tree")
        self.assertEqual(tree.one(data_node_id="TNT-140").attrs["data-parent-id"], "category:Climbing")
        untouched = parse(Client().get("/product-tree/").content).one(data_cm_nav_tree="product_tree")
        self.assertEqual(untouched.one(data_node_id="TNT-140").attrs["data-parent-id"], "category:Tents")

    def test_rejected_moves_answer_400_and_change_nothing(self) -> None:
        self.assertEqual(self.move("TNT-140", "category:Climbing", "inside").status_code, 200)  # Climbing is now full
        before = self.move("TNT-101", "TNT-102", "after").json()
        cases = {
            "category is full": ("PCK-301", "category:Climbing", "inside"),
            "full category via a sibling": ("PCK-301", "CLB-401", "after"),
            "onto itself": ("TNT-101", "TNT-101", "after"),
            "category into a product": ("category:Tents", "TNT-101", "after"),
            "category inside a category": ("category:Tents", "category:Packs", "inside"),
            "product before a category": ("TNT-101", "category:Packs", "after"),
            "product inside a product": ("TNT-101", "PCK-301", "inside"),
            "unknown product": ("NOPE-1", "category:Packs", "inside"),
            "unknown category": ("TNT-101", "category:Nope", "inside"),
            "unknown target product": ("TNT-101", "NOPE-1", "after"),
            "missing fields": ("", "", ""),
        }
        for name, (source, target, position) in cases.items():
            with self.subTest(case=name):
                response = self.move(source, target, position)
                self.assertEqual(response.status_code, 400)
                self.assertTrue(response.json()["error"])
                self.assertNotIn("demo_product_tree", response.cookies)
        self.assertEqual(self.move("TNT-102", "TNT-101", "after").json()["categories"], before["categories"])
        self.assertIn("6 products", self.detail("category:Packs"))
        self.assertEqual(self.client.get("/product-tree/move/").status_code, 405)

    def test_tampered_state_cookie_falls_back_to_the_default_tree(self) -> None:
        self.client.cookies["demo_product_tree"] = '{"categories":["Tents"],"products":{}}:forged'
        self.assertIn("6 products", self.detail("category:Tents"))
        self.assertEqual(self.client.get("/product-tree/").status_code, 200)


class CollectionsTests(SimpleTestCase):
    """``/collections/products/rows/`` and ``/collections/products/assign/``."""

    def rows(self, **params: str) -> dict:
        response = self.client.get("/collections/products/rows/", params)
        self.assertEqual(response.status_code, 200)
        return response.json()

    def assign(self, body: object):
        data = body if isinstance(body, str) else json.dumps(body)
        return self.client.post("/collections/products/assign/", data=data, content_type="application/json")

    def assignment(self) -> dict[str, str]:
        return {row["id"]: row["collection_id"] for row in self.rows(endRow="100")["data"]}

    def test_rows_endpoint_pages_sorts_filters_and_searches(self) -> None:
        products = get_products()
        everything = self.rows(endRow="100")
        self.assertEqual(everything["lastRow"], 36)
        self.assertEqual([row["sku"] for row in everything["data"]], [p["sku"] for p in products])
        self.assertEqual({row["collection_id"] for row in everything["data"]}, {"spring", "summer", "alpine", "none"})
        block = self.rows(startRow="10", endRow="15")
        self.assertEqual([row["sku"] for row in block["data"]], [p["sku"] for p in products[10:15]])
        self.assertEqual(len(self.rows()["data"]), 36)
        by_price = self.rows(sort=json.dumps([{"colId": "price", "sort": "desc"}]), endRow="5")
        self.assertEqual(
            [row["price"] for row in by_price["data"]], sorted((p["price"] for p in products), reverse=True)[:5]
        )
        alpine = self.rows(collection="alpine")
        self.assertEqual(alpine["lastRow"], len(alpine["data"]))
        self.assertEqual({row["collection"] for row in alpine["data"]}, {"Alpine & climbing"})
        self.assertEqual(
            {row["sku"] for row in alpine["data"]},
            {p["sku"] for p in products if p["category"] == "Climbing"} | {"TNT-130", "PCK-320"},
        )
        found = self.rows(q="harness")
        self.assertEqual([row["sku"] for row in found["data"]], ["CLB-401", "CLB-402"])

    def test_page_shows_drop_targets_with_current_counts(self) -> None:
        counts = Counter(self.assignment().values())
        dom = parse(self.client.get("/collections/").content)
        targets = {t.attrs["data-collection-id"]: t for t in dom.select(data_collection_id=True)}
        self.assertEqual(set(targets), {"spring", "summer", "alpine", "none"})
        for key, target in targets.items():
            with self.subTest(collection=key):
                self.assertIn(str(counts[key]), target.text.split())

    def test_valid_assignment_updates_rows_and_counts_for_this_visitor(self) -> None:
        before = self.assignment()
        self.assertEqual((before["TNT-101"], before["SLP-201"]), ("none", "none"))
        response = self.assign({"product_ids": ["TNT-101", "SLP-201"], "collection_id": "summer"})
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual((payload["ok"], payload["updated"]), (True, 2))
        after = self.assignment()
        self.assertEqual({sku for sku in after if after[sku] != before[sku]}, {"TNT-101", "SLP-201"})
        self.assertEqual(payload["counts"], dict(Counter(after.values())))
        self.assertEqual(self.rows(collection="summer")["lastRow"], Counter(before.values())["summer"] + 2)
        back = self.assign({"product_ids": ["TNT-101"], "collection_id": "none"})
        self.assertEqual(back.status_code, 200)
        self.assertEqual(self.assignment()["TNT-101"], "none")
        fresh = Client().get("/collections/products/rows/", {"endRow": "100"}).json()["data"]
        self.assertEqual({row["id"]: row["collection_id"] for row in fresh}, before)

    def test_rejected_assignments_answer_400_and_change_nothing(self) -> None:
        before = self.assignment()
        cases = {
            "unknown collection": {"product_ids": ["TNT-101"], "collection_id": "winter"},
            "missing collection": {"product_ids": ["TNT-101"]},
            "empty selection": {"product_ids": [], "collection_id": "alpine"},
            "missing selection": {"collection_id": "alpine"},
            "selection is not a list": {"product_ids": "TNT-101", "collection_id": "alpine"},
            "unknown product": {"product_ids": ["TNT-101", "NOPE-1"], "collection_id": "alpine"},
            "non-string product": {"product_ids": [101], "collection_id": "alpine"},
            "array body": ["TNT-101"],
            "not json": "product_ids=TNT-101",
        }
        for name, body in cases.items():
            with self.subTest(case=name):
                response = self.assign(body)
                self.assertEqual(response.status_code, 400)
                self.assertFalse(response.json()["ok"])
                self.assertTrue(response.json()["error"])
                self.assertNotIn("demo_collections", response.cookies)
        self.assertEqual(self.assignment(), before)
        self.assertEqual(self.client.get("/collections/products/assign/").status_code, 405)


class WirePlaygroundTests(SimpleTestCase):
    """``/schema/render/``: visitor-supplied wire JSON never produces an error page."""

    def render(self, wire: str, client: Client | None = None):
        return (client or self.client).post("/schema/render/", {"wire": wire})

    def samples(self) -> dict[str, str]:
        return self.client.get("/schema/").context["samples"]

    def test_valid_document_renders_its_blocks(self) -> None:
        response = self.render(self.samples()["valid"])
        self.assertEqual(response.status_code, 200)
        dom = parse(response.content)
        self.assertEqual(dom.one(data_cm_grid_view_spec=True).attrs["data-spec-id"], "wire_sample")
        self.assertEqual(len(table_rows(dom)), 10)
        self.assertEqual(len(dom.select(data_cm_chart_config=True)), 1)
        self.assertEqual(kpi_values(dom)["Orders"], "2,400")

    def test_a_small_handwritten_document_renders(self) -> None:
        document = {
            "id": "tiny",
            "blocks": [
                {
                    "id": "t",
                    "type": "table",
                    "backend": "simple",
                    "columns": [{"id": "name", "label": "Name", "field": "name"}],
                    "rows": [{"name": "Ada"}, {"name": "Grace"}],
                }
            ],
            "layout": {"root": {"id": "root", "blocks": ["t"]}},
        }
        dom = parse(self.render(json.dumps(document)).content)
        self.assertEqual(dom.one(data_cm_grid_view_spec=True).attrs["data-spec-id"], "tiny")
        self.assertEqual([row["name"] for row in table_rows(dom)], ["Ada", "Grace"])

    def test_bad_documents_answer_200_with_diagnostics_and_no_render(self) -> None:
        samples = self.samples()
        valid = json.loads(samples["valid"])
        template = {**valid, "blocks": [*valid["blocks"], {"id": "tpl", "type": "template", "template": "x.html"}]}
        ag_grid = json.loads(samples["valid"])
        next(block for block in ag_grid["blocks"] if block["type"] == "table")["backend"] = "ag_grid"
        cases = {
            "malformed sample": (samples["malformed"], "INVALID_JSON"),
            "empty body": ("", "INVALID_JSON"),
            "json array": ("[1, 2]", "INVALID_JSON"),
            "json scalar": ("42", "INVALID_JSON"),
            "broken reference sample": (samples["broken"], "missing_block"),
            "blocks of the wrong type": ('{"id": "x", "blocks": 5, "layout": {}}', ""),
            "unknown block type": (
                '{"id": "x", "blocks": [{"id": "b", "type": "nope"}], "layout": {"root": {"id": "r", "blocks": ["b"]}}}',
                "",
            ),
            "template block": (json.dumps(template), ""),
            "ag grid backend": (json.dumps(ag_grid), "PLAYGROUND_BACKEND"),
            "oversized": (" " * 200_001 + "{}", "DOCUMENT_TOO_LARGE"),
        }
        for name, (wire, expected) in cases.items():
            with self.subTest(case=name):
                response = self.render(wire)
                self.assertEqual(response.status_code, 200)
                dom = parse(response.content)
                self.assertEqual(dom.select(data_cm_grid_view_spec=True), [])
                self.assertTrue(dom.text)
                self.assertIn(expected, dom.text)

    def test_endpoint_requires_post_and_a_csrf_token(self) -> None:
        self.assertEqual(self.client.get("/schema/render/").status_code, 405)
        strict = Client(enforce_csrf_checks=True)
        self.assertEqual(self.render("{}", strict).status_code, 403)
        page = strict.get("/schema/")
        token = parse(page.content).one("main").select("input", name="csrfmiddlewaretoken")
        self.assertTrue(token)
        accepted = strict.post("/schema/render/", {"wire": "{}", "csrfmiddlewaretoken": token[0].attrs["value"]})
        self.assertEqual(accepted.status_code, 200)

    def test_page_starts_with_the_rendered_sample_and_offers_three_samples(self) -> None:
        response = self.client.get("/schema/")
        samples = response.context["samples"]
        self.assertEqual(set(samples), {"valid", "broken", "malformed"})
        self.assertEqual(json.loads(samples["valid"])["id"], "wire_sample")
        with self.assertRaises(json.JSONDecodeError):
            json.loads(samples["malformed"])
        dom = parse(response.content)
        self.assertEqual(dom.one("main").one(data_cm_grid_view_spec=True).attrs["data-spec-id"], "wire_sample")
        self.assertEqual(json.loads(dom.one("textarea").text)["id"], "wire_sample")


class ExportTests(SimpleTestCase):
    def test_every_registered_builder_exports_both_formats(self) -> None:
        # Narrow slices keep the PDFs small; the default slice is covered by products_simple.
        queries = {"example_dashboard": "&status=returned&region=Latin+America", "sales_grid": "&q=bivy"}
        for builder in EXPORT_BUILDERS:
            for fmt, (content_type, magic) in EXPORT_FORMATS.items():
                with self.subTest(builder=builder, format=fmt):
                    response = self.client.get(f"/grid/export/{fmt}/?builder={builder}{queries.get(builder, '')}")
                    self.assertEqual(response.status_code, 200)
                    self.assertEqual(response["Content-Type"].split(";")[0], content_type)
                    self.assertRegex(response["Content-Disposition"], rf'filename="{builder}\w*\.{fmt}"')
                    self.assertTrue(response.content.startswith(magic))

    def test_exports_contain_the_filtered_slice_not_the_visible_page(self) -> None:
        products = get_products()
        cases = {
            "products_simple": ([p["name"] for p in products], []),
            "products_simple&category=Climbing": (
                [p["name"] for p in products if p["category"] == "Climbing"],
                [p["name"] for p in products if p["category"] != "Climbing"],
            ),
            "sales_grid&q=bivy": (["Featherlite 1P Bivy"], ["Ridgeline 2P Tent", "Camp Lantern 600"]),
            "example_dashboard&status=returned&region=Latin+America": (
                sorted(
                    {o["number"] for o in get_orders() if o["status"] == "returned" and o["region"] == "Latin America"}
                ),
                [get_orders()[-1]["number"]],
            ),
        }
        for query, (present, absent) in cases.items():
            with self.subTest(query=query):
                response = self.client.get(f"/grid/export/xlsx/?builder={query}")
                self.assertEqual(response.status_code, 200)
                with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
                    text = " ".join(archive.read(name).decode() for name in archive.namelist() if name.endswith(".xml"))
                self.assertTrue(present)
                for value in present:
                    self.assertIn(value.replace("&", "&amp;"), text)
                for value in absent:
                    self.assertNotIn(value.replace("&", "&amp;"), text)

    def test_branded_exports_include_letterhead_and_summary_sheet(self) -> None:
        from django.test import RequestFactory
        from grid_view_spec.backends.django.export import DjangoExportContext
        from grid_view_spec.backends.django.host import DjangoGridViewHost
        from grid_view_spec.export.pipeline import render_pdf_html
        from grid_view_spec.export.registry import get_pdf_export

        factory = RequestFactory()
        for builder, expected_ref, expected_sheet in (
            ("products_simple", "RPT-INV-2026", "Products"),
            ("catalog_orders", "RPT-CAT-2026", "Sample Orders"),
            ("sales_grid", "RPT-ORD-2026", "Orders"),
            ("example_dashboard", "RPT-SALES-2026", "Sales Orders"),
        ):
            with self.subTest(builder=builder):
                req = factory.get(f"/grid/export/pdf/?builder={builder}&q=bivy")
                entry = get_pdf_export(builder)
                self.assertIsNotNone(entry)
                html, _ = render_pdf_html(DjangoGridViewHost(req), DjangoExportContext.from_request(req), entry)
                self.assertIn("Ridgeline Outdoor Supply", html)
                self.assertIn(expected_ref, html)
                self.assertIn("kpi-card", html)

                response = self.client.get(f"/grid/export/xlsx/?builder={builder}&q=bivy")
                self.assertEqual(response.status_code, 200)
                with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
                    workbook_xml = archive.read("xl/workbook.xml").decode()
                    all_xml = " ".join(
                        archive.read(name).decode() for name in archive.namelist() if name.endswith(".xml")
                    )
                self.assertIn(f'name="{expected_sheet}"', workbook_xml)
                self.assertIn('name="Summary"', workbook_xml)
                self.assertIn("Ridgeline Outdoor Supply", all_xml)
                self.assertIn(expected_ref, all_xml)

    def test_unknown_builder_is_not_found(self) -> None:
        for fmt in EXPORT_FORMATS:
            with self.subTest(format=fmt):
                self.assertEqual(self.client.get(f"/grid/export/{fmt}/?builder=nope").status_code, 404)
