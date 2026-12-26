export {
  matchColumnFilter,
  matchColumnFilterEntry,
  matchSetFilter,
  matchSmartHaystackClient as matchSmartHaystack,
  matchToolbarQuery,
  matchAgGridQuickFilter,
} from "../src/grid-view/search/filter-engine";
export { isToolbarQueryCommitReady } from "../src/grid-view/search/query-commit";
export { resolveKpis } from "../src/grid-view/kpi";
export { numbersInText, readNumber } from "../src/grid-view/format";
export { verifyPageStateContract } from "./page-state-conformance";

import { createAgGridColumnAdapter } from "../src/column-settings/ag-grid-adapter";
import { getRegisteredRenderer } from "../src/grid-view/registry-api";
import { initBuiltinRenderers } from "../src/runtime/renderers/builtins";
import { verifyDateTimeRendererContract } from "./ag-grid-date-time-conformance";
import { commitRowChanges } from "../src/grid-view/table-edit";
import { kpiCardHtml } from "../src/grid-view/kpi";
export { isOwnOriginUrl, isSafeLinkUrl } from "../src/grid-view/link-url";
import { postPreferences } from "../src/page-state/page-state";
import type { GridViewPublic } from "../src/grid-view/types";

export function verifyAgGridColumnStateFallback(): void {
  const adapter = createAgGridColumnAdapter({
    getColumns: () => [],
    getColumn: () => undefined,
    setColumnsVisible: () => {},
    applyColumnState: () => {},
    getColumnState: () => undefined,
    resetColumnState: () => {},
  }, null);
  if (adapter.getColumnState().length !== 0) {
    throw new Error("AG Grid column adapter did not normalize unavailable column state");
  }
}

function hasMessage(value: unknown): value is { message: unknown } {
  return typeof value === "object" && value !== null && "message" in value;
}

/** Run ``check`` with the minimal ``document`` the renderers use to escape text. */
function withFakeDocument(check: () => void): void {
  const priorDocument = globalThis.document;
  const fakeDocument = {
    addEventListener: () => {},
    createElement: () => {
      let text = "";
      return {
        set textContent(value: string) {
          text = value;
        },
        get innerHTML(): string {
          return text.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/\"/g, "&quot;");
        },
      };
    },
  };
  Object.defineProperty(globalThis, "document", {
    configurable: true,
    writable: true,
    value: fakeDocument,
  });
  try {
    check();
  } finally {
    Object.defineProperty(globalThis, "document", {
      configurable: true,
      writable: true,
      value: priorDocument,
    });
  }
}

function assertActionRendererContract(): void {
  withFakeDocument(() => {
    initBuiltinRenderers();
    const link = getRegisteredRenderer("link");
    const button = getRegisteredRenderer("button");
    if (!link || !button) throw new Error("Built-in action renderers were not registered");
    const confirm = { message: "Delete", tone: "danger" };
    const linkHtml = link({
      value: "Ada",
      data: { id: 7, name__url: "/records/7/" },
      colDef: { field: "name", cellRendererParams: { action: "open", confirm } },
    });
    const buttonHtml = button({
      value: "Delete",
      data: { id: 7 },
      colDef: { field: "name", cellRendererParams: { action: "delete", confirm } },
    });
    const refused = link({
      value: "Ada",
      data: { id: 7, name__url: " JavaScript:alert(1)" },
      colDef: { field: "name", cellRendererParams: {} },
    });
    if (typeof refused !== "string" || refused.includes("href") || !refused.includes("Ada")) {
      throw new Error("Link renderer linked a refused row URL");
    }
    for (const html of [linkHtml, buttonHtml]) {
      if (typeof html !== "string" || !html.includes("data-cm-confirm=\"")) {
        throw new Error("Action renderer omitted confirmation metadata");
      }
      const encoded = html.match(/data-cm-confirm=\"([^\"]+)\"/)?.[1] ?? "";
      const decoded = encoded.replace(/&quot;/g, "\"").replace(/&amp;/g, "&");
      const parsed: unknown = JSON.parse(decoded);
      if (
        !hasMessage(parsed) ||
        parsed.message !== "Delete"
      ) {
        throw new Error("Action renderer changed confirmation meaning");
      }
    }
  });
}

assertActionRendererContract();

/** Data is text in every position a renderer, KPI card or chart tooltip puts it. */
async function assertHtmlEscapingContract(): Promise<void> {
  const prior = { window: globalThis.window, document: globalThis.document };
  Object.defineProperty(globalThis, "window", { configurable: true, writable: true, value: {} });
  Object.defineProperty(globalThis, "document", {
    configurable: true,
    writable: true,
    value: { addEventListener: () => {}, getElementById: () => null },
  });
  // Imported here: the chart module binds to ``window`` as it loads.
  const { packagesTooltip } = await import("../src/grid-view/charts");
  initBuiltinRenderers();
  const hostile = `x" onerror='y'><img src=x>`;
  const escaped = "x&quot; onerror=&#039;y&#039;&gt;&lt;img src=x&gt;";
  const data = { id: hostile, c: hostile, c__url: `/u/${hostile}`, c_currency: hostile };
  const outputs: Array<[string, unknown]> = [
    "money", "link", "badge", "date", "button", "image", "thumbnail",
  ].map((name) => [
    name,
    getRegisteredRenderer(name)?.({
      value: hostile,
      data,
      colDef: {
        field: "c",
        cellRendererParams: { css_class: hostile, action: "open", button_class: hostile },
      },
    }),
  ]);
  outputs.push(
    ["kpi", kpiCardHtml({ label: hostile, valueFmt: hostile, icon: hostile })],
    ["chart tooltip", packagesTooltip([{ name: hostile, dataIndex: 0 }], [{ tariff_fmt: hostile }])],
  );
  for (const [name, html] of outputs) {
    if (typeof html !== "string" || html.includes("<img src=x>") || html.includes(hostile) || !html.includes(escaped)) {
      throw new Error(`HTML escaping, ${name}: ${String(html)}`);
    }
  }
  Object.defineProperty(globalThis, "window", { configurable: true, writable: true, value: prior.window });
  Object.defineProperty(globalThis, "document", { configurable: true, writable: true, value: prior.document });
}

await assertHtmlEscapingContract();

function assertCurrencyRendererContract(): void {
  withFakeDocument(() => {
    initBuiltinRenderers();
    const money = getRegisteredRenderer("money");
    if (!money) throw new Error("Built-in money renderer was not registered");
    const currencyFormatter = {
      currency: "USD",
      locale: "en-US",
      precision: 1,
      showSymbol: false,
    };
    const render = (value: unknown): string => {
      const rendered = money({
        value,
        colDef: { field: "price", cellRendererParams: { currencyFormatter } },
      });
      if (typeof rendered !== "string") {
        throw new Error("Currency renderer returned a DOM node");
      }
      return rendered;
    };
    if (!render(1234.5).includes("1,234.5")) {
      throw new Error("Currency renderer ignored locale or precision");
    }
    for (const value of [null, "", "   ", true, Number.NaN, Number.POSITIVE_INFINITY]) {
      if (render(value) !== "") throw new Error("Currency renderer did not reject an invalid value");
    }
    const withSymbol = money({
      value: 1234.5,
      colDef: {
        field: "price",
        cellRendererParams: {
          currencyFormatter: { ...currencyFormatter, showSymbol: true },
        },
      },
    });
    if (typeof withSymbol !== "string" || !withSymbol.includes("$")) {
      throw new Error("Currency renderer omitted the configured currency symbol");
    }
    const withEmpty = money({
      value: null,
      colDef: {
        field: "price",
        cellRendererParams: {
          currencyFormatter: { ...currencyFormatter, emptyValue: "N/A" },
        },
      },
    });
    if (withEmpty !== "N/A") {
      throw new Error("Currency renderer did not use custom emptyValue");
    }
    const withStrict = money({
      value: "1234.5",
      colDef: {
        field: "price",
        cellRendererParams: {
          currencyFormatter: { ...currencyFormatter, strict: true, emptyValue: "INVALID" },
        },
      },
    });
    if (withStrict !== "INVALID") {
      throw new Error("Currency renderer did not enforce strict mode on string value");
    }
    const mixed = money({
      value: 1234.5,
      data: { price_currency: "USD" },
      colDef: {
        field: "price",
        cellRendererParams: {
          currencyFormatter: {
            currency: "UAH", locale: "en-US", precision: 2, showSymbol: true,
            precisionByCurrency: { UAH: 0 }, symbolColors: { USD: "#22c55e" }, emptyValue: "INVALID",
          },
        },
      },
    });
    if (typeof mixed !== "string" || !mixed.includes('style="color:#22c55e">$</span>') ||
        !mixed.includes("1,234.50")) throw new Error("Mixed row currency or optional symbol color lost");
    const noColor = money({
      value: 1234.5,
      data: { price_currency: "USD" },
      colDef: { field: "price", cellRendererParams: {
        currencyFormatter: { currency: "UAH", locale: "en-US", precision: 2, showSymbol: true },
      } },
    });
    if (typeof noColor !== "string" || !noColor.includes("$1,234.50") || noColor.includes("color:")) {
      throw new Error("Currency without a configured palette gained a default color");
    }
    const malformedCurrency = money({
      value: 42, data: { price_currency: "<img>" },
      colDef: { field: "price", cellRendererParams: {
        currencyFormatter: { currency: "UAH", locale: "en-US", precision: 2, showSymbol: true, emptyValue: "INVALID" },
      } },
    });
    if (malformedCurrency !== "INVALID") throw new Error("Malformed row currency bypassed fallback");
    const legacy = money({ value: 12, data: { price_currency: "USD" }, colDef: { field: "price" } });
    if (typeof legacy !== "string" || legacy.includes("color:")) {
      throw new Error("Unconfigured money renderer retained default currency color");
    }
    const groupedUsd = money({
      value: "1,234",
      colDef: {
        field: "price",
        cellRendererParams: {
          currencyFormatter: { ...currencyFormatter, showSymbol: true, precision: 2 },
        },
      },
    });
    if (!groupedUsd.includes("$1,234.00")) {
      throw new Error("Currency renderer failed to parse en-US grouped string 1,234");
    }
    const groupedDe = money({
      value: "1.234",
      colDef: {
        field: "price",
        cellRendererParams: {
          currencyFormatter: {
            ...currencyFormatter,
            locale: "de-DE",
            currency: "EUR",
            showSymbol: true,
            precision: 2,
          },
        },
      },
    });
    if (!groupedDe.includes("1.234,00")) {
      throw new Error("Currency renderer failed to parse de-DE grouped string 1.234");
    }
    const largeNumber = money({
      value: "9007199254740993",
      colDef: {
        field: "price",
        cellRendererParams: {
          currencyFormatter: { ...currencyFormatter, showSymbol: true, precision: 2 },
        },
      },
    });
    if (!largeNumber.includes("9,007,199,254,740,993.00")) {
      throw new Error(`Large number lost precision: ${largeNumber}`);
    }
    for (const badStr of ["12,34,56", "1.2.3", "12 34 56", "1 2 3", "1 234, 50", "--12"]) {
      const res = money({
        value: badStr,
        colDef: {
          field: "price",
          cellRendererParams: {
            currencyFormatter: { ...currencyFormatter, emptyValue: "N/A" },
          },
        },
      });
      if (res !== "N/A") {
        throw new Error(`Currency renderer failed to reject malformed string '${badStr}'`);
      }
    }
    const throwingParams = money({
      value: 100,
      colDef: {
        get cellRendererParams(): Record<string, unknown> {
          throw new Error("getter failed");
        },
      },
    });
    if (throwingParams !== "") {
      throw new Error("Currency renderer failed zero-exception contract on throwing params getter");
    }
  });
}

assertCurrencyRendererContract();

await verifyDateTimeRendererContract();

/** A host answer as ``fetch`` reports it; ``redirected`` marks a followed redirect. */
function hostResponse(status: number, body: string | null, redirected = false): Response {
  const response = new Response(body, { status });
  Object.defineProperty(response, "redirected", { value: redirected });
  return response;
}

const LOGIN_PAGE = "<!doctype html><form>Sign in</form>";

/**
 * A commit or preferences POST is stored only when the host itself answered it: a
 * redirect (expired session sent to the login page) or a non-JSON body is a failure.
 */
async function verifyHostPostContract(): Promise<void> {
  const toasts: string[] = [];
  const element = (): Record<string, unknown> => ({
    className: "",
    dataset: {},
    setAttribute: () => {},
    addEventListener: () => {},
    querySelector: () => null,
    appendChild(child: { className: string }) {
      toasts.push(child.className);
    },
  });
  const prior = {
    document: globalThis.document,
    window: globalThis.window,
    fetch: globalThis.fetch,
    warn: console.warn,
    error: console.error,
  };
  const reported: unknown[] = [];
  const define = (name: string, value: unknown): void => {
    Object.defineProperty(globalThis, name, { configurable: true, writable: true, value });
  };
  define("document", {
    cookie: "",
    createElement: element,
    body: { appendChild: () => {}, contains: () => false },
    getElementById: () => null,
  });
  define("window", {
    setTimeout: () => 0,
    clearTimeout: () => {},
    location: { href: "https://page.test/list/" },
  });
  console.warn = () => {};
  console.error = (...args: unknown[]) => {
    reported.push(args[0]);
  };
  const failures: string[] = [];
  try {
    const commits: Array<[string, () => Response, boolean]> = [
      ["JSON answer", () => hostResponse(200, '{"status":"ok","row":{"stock":7}}'), true],
      ["204", () => hostResponse(204, null), true],
      ["empty 200", () => hostResponse(200, ""), true],
      ["redirect to the login page", () => hostResponse(200, LOGIN_PAGE, true), false],
      ["redirect to a JSON answer", () => hostResponse(200, '{"status":"ok"}', true), false],
      ["non-JSON 2xx", () => hostResponse(200, LOGIN_PAGE), false],
      ["error status", () => hostResponse(403, LOGIN_PAGE), false],
    ];
    for (const [name, response, stored] of commits) {
      toasts.length = 0;
      define("fetch", async () => response());
      const result = await commitRowChanges({ commitEndpoint: "/rows/{id}/" }, "grid", "1", [
        { columnId: "stock", field: "stock", oldValue: 3, newValue: 7 },
      ]);
      const notified = toasts.some((toast) => toast.includes("cm-toast-error"));
      if (result.ok !== stored || notified === stored) {
        failures.push(`commit, ${name}: ok=${result.ok} notified=${notified}`);
      }
    }
    const saves: Array<[string, () => Response, boolean]> = [
      ["JSON answer", () => hostResponse(200, '{"status":"ok"}'), true],
      ["redirect to the login page", () => hostResponse(200, LOGIN_PAGE, true), false],
      ["error status", () => hostResponse(403, ""), false],
    ];
    for (const [name, response, stored] of saves) {
      reported.length = 0;
      define("fetch", async () => response());
      postPreferences("/prefs/", { grid_id: "grid" });
      await new Promise((resolve) => setImmediate(resolve));
      if ((reported.length === 0) !== stored) failures.push(`preferences, ${name}`);
    }
    // Without a row id `{id}` names no row: nothing is posted and the save fails.
    for (const [url, rowId, posts] of [
      ["/{id}//other.test/", "", 0],
      ["{id}//other.test/", "", 0],
      ["/rows/{id}/", "", 0],
      ["/rows/{id}/", "0", 1],
      ["/rows/", "", 1],
    ] as const) {
      let sent = 0;
      define("fetch", async () => {
        sent += 1;
        return hostResponse(204, null);
      });
      const result = await commitRowChanges({ commitEndpoint: url }, "grid", rowId, [
        { columnId: "stock", field: "stock", oldValue: 3, newValue: 7 },
      ]);
      if (sent !== posts || result.ok !== (posts === 1)) failures.push(`row id "${rowId}" to ${url}: ${sent} posts`);
    }
    // The CSRF token stays on the page's own origin, on both POST paths.
    define("document", {
      cookie: "csrftoken=secret",
      createElement: element,
      body: { appendChild: () => {}, contains: () => false },
      getElementById: () => null,
    });
    const targets: Array<[string, string | null]> = [
      ["/rows/", "secret"],
      ["https://page.test/rows/", "secret"],
      ["https://other.test/rows/", null],
      ["//other.test/rows/", null],
      ["/\\other.test/rows/", null],
      ["data:application/json,{}", null],
    ];
    for (const [url, token] of targets) {
      const sent: Array<[string | null, string | undefined]> = [];
      define("fetch", async (_url: string, init: RequestInit) => {
        sent.push([new Headers(init.headers).get("X-CSRFToken"), init.mode]);
        return hostResponse(204, null);
      });
      await commitRowChanges({ commitEndpoint: url }, "grid", "1", [
        { columnId: "stock", field: "stock", oldValue: 3, newValue: 7 },
      ]);
      postPreferences(url, { grid_id: "grid" });
      await new Promise((resolve) => setImmediate(resolve));
      const expected = JSON.stringify([token, token === null ? undefined : "same-origin"]);
      const got = sent.map((call) => JSON.stringify(call));
      if (got.length !== 2 || got.some((call) => call !== expected)) {
        failures.push(`CSRF, ${url}: ${got.join(" ")} expected ${expected}`);
      }
    }
  } finally {
    define("document", prior.document);
    define("window", prior.window);
    define("fetch", prior.fetch);
    console.warn = prior.warn;
    console.error = prior.error;
  }
  if (failures.length) throw new Error(`Host POST contract: ${failures.join("; ")}`);
}

await verifyHostPostContract();

/** A lazy block inserts its response as HTML, so it requests the page's own origin only. */
async function verifyLazyEndpointContract(): Promise<void> {
  const prior = {
    document: globalThis.document,
    window: globalThis.window,
    fetch: globalThis.fetch,
    error: console.error,
  };
  const define = (name: string, value: unknown): void => {
    Object.defineProperty(globalThis, name, { configurable: true, writable: true, value });
  };
  define("window", {
    setTimeout: () => 0,
    clearTimeout: () => {},
    location: { href: "https://page.test/list/?q=1", search: "?q=1" },
  });
  define("document", { addEventListener: () => {}, getElementById: () => null });
  console.error = () => {};
  const failures: string[] = [];
  try {
    // Imported here: the boot graph binds to ``window`` as it loads.
    const { initLazyBlocks } = await import("../src/runtime/boot");
    const cases: Array<[string, boolean]> = [
      ["", true],
      ["part/", true],
      ["https://page.test/part/", true],
      ["https://other.test/part/", false],
      ["//other.test/part/", false],
      ["/\\other.test/part/", false],
      ["data:text/html,<img src=x>", false],
      ["javascript:alert(1)", false],
    ];
    for (const [endpoint, allowed] of cases) {
      const requests: Array<string | undefined> = [];
      const classes: string[] = [];
      define("fetch", async (_url: string, init: RequestInit) => {
        requests.push(init.mode);
        return new Response("", { status: 500 });
      });
      const placeholder = {
        dataset: { endpoint, trigger: "load" },
        classList: { add: (name: string) => classes.push(name) },
      };
      initLazyBlocks(
        { querySelectorAll: () => [placeholder] } as unknown as Element,
        {} as unknown as GridViewPublic,
      );
      await new Promise((resolve) => setImmediate(resolve));
      const expected = allowed ? "same-origin" : "";
      if (requests.join() !== expected || !classes.includes("cm-lazy-error")) {
        failures.push(`${JSON.stringify(endpoint)}: requests=${JSON.stringify(requests)} classes=${classes.join()}`);
      }
    }
  } finally {
    define("document", prior.document);
    define("window", prior.window);
    define("fetch", prior.fetch);
    console.error = prior.error;
  }
  if (failures.length) throw new Error(`Lazy endpoint contract: ${failures.join("; ")}`);
}

await verifyLazyEndpointContract();
