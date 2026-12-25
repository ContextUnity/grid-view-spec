---
title: "Testing and Verification Strategy"
doc_type: guide
---

# Testing and Verification Strategy

This guide documents the verification gates, test suites, and browser testing setup for `grid-view-spec-demo`.

## Required verification gates

Every non-trivial modification to the host application or showcases must pass these gates in order:

```bash
# 1. Django system and configuration checks
make build

# 2. Fast route, endpoint, and rendered-contract suite (51 tests, about 5 s, no browser)
uv run python manage.py test demo.tests

# 3. Headless browser interaction suite (22 tests, about 30 s)
uv run python manage.py test demo.test_browser
```

`make test` runs both modules (`manage.py test demo`). When working against a local checkout of the package, add
`--with-editable ../grid-view-spec` after `uv run`.

Each suite carries one `expectedFailure` test that pins a known defect; its comment names the file and line to fix.
When the defect is fixed the test reports an unexpected success: remove the decorator.

## Test suite layout

### 1. Route, endpoint, and contract tests (`demo/tests.py`)

`SimpleTestCase` classes driven through the Django test client. Pages are parsed into a small element tree
(`parse`, `Node.select`) and assertions read what is rendered: rows, KPI values, facet counts, links. Expected numbers
are recomputed from `demo.data`, never copied from the page.

| Class | Covers |
|---|---|
| `SitePagesTests` | Every sidebar page and all 18 component-catalog pages, fetched once: status 200, shell with exactly one current nav link, a rendered spec root, every spec handed to a template passes `validate_spec`, every chart config uses the `auto` theme, no media from another host, no emoji in navigation or headings, dollar amounts in money columns, catalog tabs (preview, Python source, wire JSON), formatter time zones, export links. |
| `RoutingAndLanguageTests` | 404 for unknown routes, legacy redirects (`/integration/`, old toolbar slugs), language switch through `/i18n/setlang/`, reset links. |
| `DatasetTests` | The shared dataset: 2,400 deterministic orders, amount = quantity x unit price, values within the declared constants, aggregates that add up. |
| `OrdersGridEndpointTests` | `/data-grid/rows/`: block slicing, sort model, set filters, expression filters, toolbar filter, search, totals, set-filter dictionaries. |
| `ProductTableTests` | `/simple/` and its fragment: search, filters, paging, clamping of bad parameters, state echoed in controls and export links. |
| `DashboardAndFacetTests` | `/example/` and `/filters/`: KPIs, order list, and facet counts for a filtered slice (exclude-own rule), HTMX partial responses, empty slice. |
| `WorkflowEditTests` | `/workflows/edit/<id>/`: allowed transitions, every rejection answers 400 and changes nothing, state is per visitor. |
| `ProductTreeTests` | `/product-tree/move/` and `/product-tree/details/<id>/`: accepted moves, every rejected move, 404 and 405, forged state cookie. |
| `CollectionsTests` | `/collections/products/rows/` and `/collections/products/assign/`: paging, sort, filter, valid assignment, every rejection. |
| `WirePlaygroundTests` | `/schema/render/`: valid documents render, invalid input answers 200 with diagnostics, POST and CSRF are required. |
| `ExportTests` | PDF and XLSX for every export builder, and that an export holds the filtered slice rather than the visible page. |

### 2. Browser interaction tests (`demo/test_browser.py`)

`DemoBrowserTests` runs Selenium with headless Chromium against `StaticLiveServerTestCase`. The pages load HTMX and
ECharts from public CDNs, so the suite needs network access. Tests wait on page state (`PAGE_SETTLED`, `until_texts`,
`until_grid`), never on fixed delays.

- Every page: no `SEVERE` console entries on load, no horizontal overflow at 390 px.
- Shell: mobile navigation open and close paths, theme toggle (persists, charts are rebuilt in the new palette),
  language buttons.
- Orders grid: first block, header sort, column set filter, smart search, counter, export link state, later blocks on
  scroll, PageState inspector across reloads.
- Product table: hidden column persists across reload, search and paging swap only the table.
- Sales dashboard and faceted filters: a filter change recomputes KPIs, charts, rows, and counts without a reload.
- Inline editing: an allowed change is saved, a rejected one rolls back with an error toast.
- Master-detail, tree drag and drop (accepted and rejected), batch assignment with confirm and toast, action buttons.
- Composition tabs, catalog and showcase tabs with highlighted source, wire JSON playground for valid, broken, and
  malformed input.

## Running targeted tests

```bash
# One class or one test of the fast suite
uv run python manage.py test demo.tests.OrdersGridEndpointTests
uv run python manage.py test demo.tests.SitePagesTests.test_every_chart_follows_the_page_theme

# One browser test
uv run python manage.py test demo.test_browser.DemoBrowserTests.test_orders_grid_loads_sorts_filters_and_counts
```
