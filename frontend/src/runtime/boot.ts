/**
 * Unified GridViewSpec boot — sole public boot path (Phase 7).
 *
 * Replaces chart-static-boot, kpi-static-boot, and grid-artifact-boot entrypoints.
 */
import {
  initAllSimpleTables,
  initButtonEllipsisTips,
  initContentActions,
  initFilterBars,
  initNavTrees,
  initTabGroups,
  initTableEdit,
} from "./blocks";
import { initGalleryBlocks } from "./gallery";
import { initBuiltinRenderers } from "./renderers/builtins";
import { initImageRenderers } from "./renderers/image";
import { unloadAgGridStyles } from "./asset-loader";
import { bootAgGridSpecFromDocument } from "./table-ag-grid";
import { bindDelegatedGridActions } from "../grid-view/actions";
import { runIsolated } from "../grid-view/dom-utils";
import { installConfirmationInterceptors } from "../grid-view/confirmation-interceptor";
import { isOwnOriginUrl } from "../grid-view/link-url";
import type { GridViewPublic } from "../grid-view/types";

type BootScope = Document | Element | null | undefined;

const LAZY_SEL = ".cm-lazy-placeholder[data-endpoint]";

async function fetchAndReplace(placeholder: HTMLElement, gv: GridViewPublic): Promise<void> {
  if (placeholder.dataset.cmLazyLoading) return;
  placeholder.dataset.cmLazyLoading = "1";

  const endpoint = placeholder.dataset.endpoint!;
  const method = (placeholder.dataset.method ?? "get").toLowerCase();
  const timeoutMs = placeholder.dataset.timeout ? parseInt(placeholder.dataset.timeout, 10) : 30000;

  try {
    const ctrl = new AbortController();
    const timer = window.setTimeout(() => ctrl.abort(), timeoutMs);
    const url = new URL(endpoint, window.location.href);
    // The response becomes page HTML, so it may only come from this origin.
    if (!isOwnOriginUrl(url.href)) throw new Error("lazy endpoint requires the current page origin");
    const pageParams = new URLSearchParams(window.location.search);
    pageParams.forEach((value, key) => {
      if (!url.searchParams.has(key)) {
        url.searchParams.set(key, value);
      }
    });
    const resp = await fetch(url.toString(), {
      method,
      signal: ctrl.signal,
      credentials: "same-origin",
      mode: "same-origin", // a redirect to another origin is a network error
    });
    window.clearTimeout(timer);

    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    const html = await resp.text();

    const wrapper = document.createElement("div");
    wrapper.innerHTML = html;
    // The scope must stay in the page: a chart or grid boots only after its library has loaded.
    const scope = placeholder.parentElement;
    placeholder.replaceWith(...Array.from(wrapper.childNodes));
    bootScope(scope, gv);
  } catch (error) { // allow-discard: the block shows its error state; reported
    console.error("lazy block failed to load:", endpoint, error);
    placeholder.classList.add("cm-lazy-error");
    delete placeholder.dataset.cmLazyLoading;
    delete placeholder.dataset.cmLazyInit;
  }
}

export function initLazyBlocks(scope: Document | Element, gv: GridViewPublic): void {
  scope.querySelectorAll<HTMLElement>(LAZY_SEL).forEach((el) => {
    if (el.dataset.cmLazyInit) return;
    el.dataset.cmLazyInit = "1";

    const trigger = el.dataset.trigger ?? "visible";
    if (trigger === "load") {
      void fetchAndReplace(el, gv);
    } else if (trigger === "visible") {
      const obs = new IntersectionObserver((entries, o) => {
        if (entries[0]?.isIntersecting) {
          o.disconnect();
          void fetchAndReplace(el, gv);
        }
      });
      obs.observe(el);
    }
  });
}

const CHART_BOOT_INTERVAL_MS = 50;
const MAX_CHART_BOOT_ATTEMPTS = 200;

function scopeElement(scope: BootScope): Document | Element {
  if (scope && "querySelectorAll" in scope) return scope;
  return document;
}

function hasWidgetMarkers(root: Document | Element): boolean {
  const hasMarker = (selector: string): boolean =>
    (root instanceof Element && root.matches(selector)) || !!root.querySelector(selector);

  return !!(
    hasMarker("[data-cm-table]") ||
    hasMarker("[data-cm-filter-bar]") ||
    hasMarker("[data-cm-chart-config]") ||
    hasMarker("[data-cm-kpi-root]") ||
    hasMarker("[data-cm-tab-group]") ||
    hasMarker("[data-cm-nav-tree]") ||
    hasMarker('[data-cm-action="show_content"]') ||
    hasMarker("[data-cm-content-dismissible]") ||
    hasMarker("[data-cm-grid-view-spec]") ||
    hasMarker("script.cm-ag-grid-spec-config") ||
    hasMarker('[data-cm-column-settings="1"]') ||
    hasMarker(LAZY_SEL)
  );
}

function bootAgGridInScope(root: Document | Element, gridView: GridViewPublic): void {
  if (!root.querySelector("script.cm-ag-grid-spec-config")) return;
  const ensure = gridView.assets?.ensureAgGrid;
  if (ensure) {
    void ensure().then(() => bootAgGridSpecFromDocument(root));
    return;
  }
  bootAgGridSpecFromDocument(root);
}

function bootChartsWhenReady(scope: Document | Element, gv: GridViewPublic): void {
  if (!scope.querySelector("[data-cm-chart-config]")) return;

  let attempts = 0;
  const tryInit = (): void => {
    const g = window as Window & { echarts?: unknown; GridView?: Record<string, unknown> };
    // Both echarts CDN and the real charts bundle must be loaded (_chartsApiReady sentinel).
    // ChartsBridge stub is always present but no-ops until installChartsApi() fires.
    const chartsReady =
      (typeof g.echarts !== "undefined" && !!g.GridView?._chartsApiReady) ||
      !scope.querySelector("[data-cm-chart-config]");
    if (gv && chartsReady) {
      gv.initAllCharts(scope);
      return;
    }
    if (attempts === 0 && gv.assets?.ensureCharts) {
      void gv.assets.ensureCharts().then(() => {
        attempts += 1;
        tryInit();
      });
      return;
    }
    attempts += 1;
    if (attempts >= MAX_CHART_BOOT_ATTEMPTS) return;
    window.setTimeout(tryInit, CHART_BOOT_INTERVAL_MS);
  };
  tryInit();
}

function syncAgGridStyles(): void {
  if (!document.querySelector("script.cm-ag-grid-spec-config")) {
    unloadAgGridStyles();
  }
}

/** Boot widgets inside a scope (tables, filters, charts, KPI, tabs). */
export function bootScope(scope: BootScope, gv?: GridViewPublic): void {
  installConfirmationInterceptors();
  syncAgGridStyles();
  const gridView = (gv ?? window.GridView) as GridViewPublic | undefined;
  if (!gridView) return;

  const root = scopeElement(scope);
  if (!("querySelector" in root)) return;
  if (!hasWidgetMarkers(root)) return;

  // Each initializer is isolated: a throw in one widget (e.g. a malformed column
  // meta payload) must not abort the rest of boot, or a single bad block would
  // silently kill search, column settings, charts, etc. for the whole scope.
  // Failures are logged so the offending step is visible in the console.
  const bootStep = (name: string, fn: () => void): void =>
    runIsolated("[GridView] boot step failed: " + name, fn);

  bootStep("initLazyBlocks", () => initLazyBlocks(root, gridView));
  bootStep("initAllSimpleTables", () => initAllSimpleTables(root));
  bootStep("initTableEdit", () => initTableEdit(root));
  bootStep("initFilterBars", () => initFilterBars(root));
  bootStep("initButtonEllipsisTips", () => initButtonEllipsisTips(root));
  bootStep("initTabGroups", () => initTabGroups(root));
  bootStep("initNavTrees", () => initNavTrees(root));
  bootStep("initContentActions", () => initContentActions(root));
  bootStep("bindDelegatedGridActions", () => bindDelegatedGridActions());
  bootStep("initGalleryBlocks", () => initGalleryBlocks(root));
  bootStep("initImageRenderers", () => initImageRenderers(root));
  bootStep("initAllKpi", () => gridView.initAllKpi(root));
  bootStep("bootChartsWhenReady", () => bootChartsWhenReady(root, gridView));
  bootStep("bootAgGridInScope", () => bootAgGridInScope(root, gridView));
}

/** Boot a single root element or re-scan a document fragment. */
export function boot(root: BootScope, gv?: GridViewPublic): void {
  const gridView = (gv ?? window.GridView) as GridViewPublic | undefined;
  if (!gridView || !root) {
    bootScope(document, gv);
    return;
  }

  if (root === document || root instanceof Document) {
    bootScope(root, gridView);
    return;
  }

  const el = root as Element;
  if (el.matches("[data-cm-grid-view-spec]")) {
    const host = el as HTMLElement;
    delete host.dataset.cmGridViewSpecBooted;
    bootScope(host, gridView);
    return;
  }

  bootScope(el, gridView);
}

let _htmxBound = false;

/** Boot the page once its scripts have run, and every scope that HTMX swaps in. */
export function installRuntimeBoot(gv: GridViewPublic): void {
  initBuiltinRenderers();
  installConfirmationInterceptors();

  if (_htmxBound || typeof document === "undefined") return;
  _htmxBound = true;

  // `interactive` does not tell whether DOMContentLoaded is still to come: take the first event.
  let booted = false;
  const bootPage = (): void => {
    if (booted) return;
    booted = true;
    bootScope(document, gv);
  };
  if (document.readyState === "complete") bootPage();
  else {
    document.addEventListener("DOMContentLoaded", bootPage);
    window.addEventListener("load", bootPage);
  }

  document.addEventListener("htmx:afterSwap", (event) => {
    const detail = (event as CustomEvent<{ target?: Element }>).detail;
    const target = detail?.target;
    const scope = target?.isConnected ? target : document;
    bootScope(scope, gv);
  });

  // Out-of-band swaps (e.g. a toolbar's faceted filter bar) fire their own event
  // and are NOT covered by htmx:afterSwap. Boot the swapped element's parent so a
  // re-rendered .cm-filter-bar (which is found via querySelectorAll on the scope)
  // gets rebound. Binding guards make a re-scan of already-bound siblings a no-op.
  document.addEventListener("htmx:oobAfterSwap", (event) => {
    const oobTarget = (event.target as Element | null) ?? null;
    const scope = oobTarget?.parentElement ?? oobTarget;
    if (scope) bootScope(scope, gv);
  });
}
