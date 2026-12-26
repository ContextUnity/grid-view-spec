import { cssEscape, getGlobal, inputsUnder, replaceUrlPreservingState } from "./dom-utils";
import { invokeGridAction } from "./registry";
import { invokeAction } from "./registry-api";
import { asHtmlInput, asHTMLElement, eventTargetElement } from "./dom-guards";
import {
  cancelPendingFilterTimers,
  navigateFilterState,
  ToolbarSearch,
  syncToolbarSearchChrome,
} from "./filter-bar";
import {
  selectedFilterValues,
} from "./filter-url";
import { clearSimpleTableFiltersForGrid } from "./simple-table";
import { confirmAndInvokeFromElement, isDisabledElement } from "./action-confirmation";
import { continueConfirmedLink, installConfirmationInterceptors } from "./confirmation-interceptor";

function hasActiveToolbarSearch(toolbar: Element | null): boolean {
  if (!toolbar) return false;
  return Array.from(
    toolbar.querySelectorAll<HTMLInputElement>("[data-cm-toolbar-search], [data-cm-search]"),
  ).some(
    (input) =>
      input.value.trim().length > 0 ||
      (input.dataset.cmSearchCommitted || "").trim().length > 0,
  );
}

function hasActiveUrlFilterState(): boolean {
  const params = new URLSearchParams(window.location.search);
  return ["q", "filters", "col_q"].some(
    (key) => (params.get(key) || "").trim().length > 0,
  );
}

function clearUrlFilterState(): void {
  const url = new URL(window.location.href);
  let changed = false;
  ["q", "filters", "col_q"].forEach((key) => {
    if (!url.searchParams.has(key)) return;
    url.searchParams.delete(key);
    changed = true;
  });
  if (changed) replaceUrlPreservingState(url);
}

function clearToolbarSearchState(
  scope: Element | null,
  gridId: string,
  filterBar: Element | null,
  replaceUrl = true,
): void {
  const escaped = gridId ? cssEscape(gridId) : "";
  const inputs = inputsUnder("[data-cm-toolbar-search], [data-cm-search]", [
    scope?.closest(".cm-toolbar-unified, [data-cm-toolbar]"),
    filterBar,
    ...(escaped
      ? [
          document.querySelector(
            '[data-cm-toolbar-search-root][data-cm-table-grid-id="' + escaped + '"]',
          ),
          document.querySelector('[data-grid-id="' + escaped + '"]'),
        ]
      : []),
  ]);
  inputs.forEach((input) => {
    input.value = "";
    delete input.dataset.cmSearchCommitted;
    syncToolbarSearchChrome(input);
  });
  if (replaceUrl) clearUrlFilterState();
}

function syncClearAllButtons(): void {
  document.querySelectorAll<HTMLElement>('[data-cm-grid-action="clearAllFilters"]').forEach((btn) => {
    if (btn.dataset.cmServerFilterState === "1") {
      btn.classList.remove("is-hidden");
      return;
    }
    const gridId = btn.getAttribute("data-cm-grid-id") || "";
    const handle = window.GridView?.byId?.get(gridId);
    const toolbar = btn.closest(".cm-toolbar-unified");
    const toolbarFilterActive = !!toolbar?.querySelector(
      '[data-cm-multiselect] input[type="checkbox"]:checked'
    );
    const table = gridId ? document.querySelector<HTMLElement>('[data-grid-id="' + cssEscape(gridId) + '"]') : null;
    const simpleActive = !!table?.querySelector(".cm-col-filter-btn.is-active");
    const model = handle?.gridApi?.getFilterModel?.() ?? {};
    const agActive = Object.keys(model).length > 0;
    const handleActive =
      handle && typeof handle.hasActiveFilters === "function" ? handle.hasActiveFilters() : false;
    const toolbarSearchActive = hasActiveToolbarSearch(toolbar);
    btn.classList.toggle(
      "is-hidden",
      !(handleActive || toolbarFilterActive || simpleActive || agActive || toolbarSearchActive || hasActiveUrlFilterState())
    );
  });
}

export function handleToolbarSavedSearchClick(e: Event): void {
  const target = eventTargetElement(e.target);
  if (!target) return;
  const gridBtn = target.closest(
    '[data-cm-grid-action="saveSearch"], [data-cm-grid-action="toggleSavedSearches"], [data-cm-grid-action="clearSearch"], [data-cm-grid-action="clearAllFilters"], [data-cm-grid-action="reloadData"], [data-cm-toolbar-search-clear][data-cm-grid-action="clearSearch"]'
  );
  if (!gridBtn) return;
  e.preventDefault();
  e.stopPropagation();
  const scopeId =
    gridBtn.getAttribute("data-cm-grid-id") ||
    gridBtn.getAttribute("data-cm-search-scope-id") ||
    asHTMLElement(gridBtn.closest("[data-cm-toolbar-search-root]"))?.dataset.cmSearchScopeId ||
    "";
  if (!scopeId) return;
  const action = gridBtn.getAttribute("data-cm-grid-action");
  if (action === "saveSearch") ToolbarSearch.save(scopeId);
  else if (action === "toggleSavedSearches") ToolbarSearch.toggle(scopeId);
  else if (action === "clearAllFilters") {
    const clearGridId = gridBtn.getAttribute("data-cm-grid-id") || scopeId;
    const toolbar = gridBtn.closest(".cm-toolbar-unified");
    const matchingBars = new Set<HTMLElement>();
    toolbar?.querySelectorAll<HTMLElement>("[data-cm-filter-bar]").forEach((bar) => matchingBars.add(bar));
    document.querySelectorAll<HTMLElement>("[data-cm-filter-bar]").forEach((bar) => {
      if (asHTMLElement(bar.closest(".cm-filters, .cm-toolbar-unified"))?.dataset.target === clearGridId) {
        matchingBars.add(bar);
      }
    });
    const filterBars = Array.from(matchingBars);
    const primaryBar =
      filterBars.find((bar) => bar.dataset.cmFilterWorkspacePanel !== "settings") || filterBars[0] || null;
    const willNavigate = !!filterBars.length && primaryBar?.dataset.navigateOnChange !== "0";
    clearToolbarSearchState(toolbar, clearGridId, primaryBar, !willNavigate);
    if (filterBars.length) {
      const isDisplayControl = (el: Element): boolean =>
        el.closest("[data-cm-filter-display-setting='1']") !== null;
      filterBars.forEach((bar) => {
        cancelPendingFilterTimers(bar);
        bar.querySelectorAll<HTMLInputElement>('input[type="checkbox"]').forEach((input) => {
          if (!isDisplayControl(input)) input.checked = false;
        });
        bar
          .querySelectorAll<HTMLElement & { _cmUpdateLabel?: () => void }>("[data-cm-multiselect]")
          .forEach((root) => root._cmUpdateLabel?.());
        bar.querySelectorAll<HTMLInputElement>("[data-cm-search]").forEach((input) => {
          input.value = "";
        });
        bar.querySelectorAll<HTMLInputElement>("[data-cm-filter-input]").forEach((input) => {
          if (isDisplayControl(input)) return;
          if (input.type === "checkbox" || input.type === "radio") input.checked = false;
          else input.value = "";
        });
        bar.querySelectorAll<HTMLSelectElement>("select[data-cm-grouped-select]").forEach((select) => {
          if (isDisplayControl(select)) return;
          const defaultOption = Array.from(select.options).find((option) => !option.disabled);
          select.value = defaultOption?.value || "";
        });
        bar.querySelectorAll<HTMLSelectElement>("select:not([data-cm-grouped-select])").forEach((select) => {
          if (isDisplayControl(select)) return;
          select.value = "";
        });
      });
      invokeGridAction(clearGridId, "clearAllFilters", {
        purgeInfiniteCache: false,
        replaceUrl: !willNavigate,
      });
      const activeBar = primaryBar || filterBars[0];
      if (!willNavigate) {
        activeBar.dispatchEvent(new CustomEvent("cm-filter-change", { bubbles: true }));
      } else {
        const mergedState: Record<string, string | string[]> = {};
        filterBars.forEach((bar) => Object.assign(mergedState, selectedFilterValues(bar)));
        mergedState.q = "";
        mergedState.filters = "";
        mergedState.col_q = "";
        navigateFilterState(mergedState, gridBtn, activeBar);
      }
      filterBars.forEach((bar) => {
        bar.dispatchEvent(new Event("change", { bubbles: true }));
      });
      window.setTimeout(syncClearAllButtons, 0);
      return;
    }
    // AG-Grid host (registered in byId) handles its own clear; simple tables are
    // not in byId (the column-settings host shadows them) so clear via the DOM.
    invokeGridAction(clearGridId, "clearAllFilters");
    clearSimpleTableFiltersForGrid(clearGridId);
    window.setTimeout(syncClearAllButtons, 0);
  }
  else if (action === "reloadData") {
    invokeGridAction(gridBtn.getAttribute("data-cm-grid-id") || scopeId, "reloadData");
  }
  else if (action === "clearSearch") {
    const clearInput = asHtmlInput(
      gridBtn.closest("[data-cm-toolbar-search-root]")?.querySelector("[data-cm-toolbar-search]")
    );
    if (clearInput) {
      clearInput.value = "";
      clearInput.dispatchEvent(new Event("input", { bubbles: true }));
      syncToolbarSearchChrome(clearInput);
    }
    // The grid host is registered under the bound table id, not the toolbar scope id.
    const root = asHTMLElement(gridBtn.closest("[data-cm-toolbar-search-root]"));
    const tableId = root?.dataset.cmTableGridId || root?.dataset.cmPrefGridId || scopeId;
    invokeGridAction(tableId, "clearSearch");
    window.setTimeout(syncClearAllButtons, 0);
  }
}

function handleCellActionClick(e: Event, target: Element): boolean {
  const cellBtn = target.closest<HTMLElement>("[data-cm-cell-action]");
  if (!cellBtn) return false;
  e.preventDefault();
  e.stopPropagation();
  if (isDisabledElement(cellBtn)) return true;
  const cellAction = cellBtn.getAttribute("data-cm-cell-action");
  if (cellAction) {
    confirmAndInvokeFromElement(cellBtn, () => {
      invokeAction(cellAction, {
        rowId: cellBtn.getAttribute("data-cm-row-id") || undefined,
        gridId: cellBtn.closest("[data-grid-id]")?.getAttribute("data-grid-id") || undefined,
        event: e,
        source: "cell",
      });
    });
  }
  return true;
}

function handleConfirmedLinkClick(e: Event, target: Element): boolean {
  const confirmedLink = target.closest<HTMLAnchorElement>("a[data-cm-confirm]");
  if (!confirmedLink) return false;
  e.preventDefault();
  e.stopPropagation();
  if (isDisabledElement(confirmedLink)) return true;
  confirmAndInvokeFromElement(confirmedLink, () => {
    continueConfirmedLink(confirmedLink);
  });
  return true;
}

function batchTargetTableId(actBtn: HTMLElement): string | undefined {
  const toolbar = actBtn.closest(".cm-toolbar-unified, [data-cm-toolbar]");
  return (
    actBtn.getAttribute("data-cm-action-target") ||
    toolbar?.getAttribute("data-cm-toolbar-target") ||
    actBtn.closest("[data-grid-id]")?.getAttribute("data-grid-id") ||
    undefined
  );
}

function batchSelectedValue(actBtn: HTMLElement): string | undefined {
  const selectRef = actBtn.getAttribute("data-cm-action-select-ref");
  if (!selectRef) return undefined;
  return actBtn.parentElement?.querySelector<HTMLSelectElement>(
    `[data-cm-action-select="${cssEscape(selectRef)}"]`
  )?.value;
}

function handleBatchActionClick(e: Event, target: Element): boolean {
  const actBtn = target.closest<HTMLElement>("[data-cm-action]");
  if (!actBtn) return false;
  if (isDisabledElement(actBtn)) {
    e.preventDefault();
    e.stopPropagation();
    return true;
  }
  const actionName = actBtn.getAttribute("data-cm-action");
  if (!actionName || actionName === "show_content") return false;
  e.preventDefault();
  e.stopPropagation();
  const gridId = batchTargetTableId(actBtn);
  const selectedValue = batchSelectedValue(actBtn);
  confirmAndInvokeFromElement(actBtn, () => {
    invokeAction(actionName, { gridId, selectedValue, event: e, source: "batch" });
  });
  return true;
}

const COLUMN_ACTIONS = new Map([
  ["toggle", "toggleColSelector"],
  ["toggle-modal", "openColSelectorModal"],
  ["close", "closeColSelectorModal"],
  ["reset", "resetColumnsToDefault"],
  ["savePreset", "saveCurrentPreset"],
]);

function handleColumnActionClick(target: Element): boolean {
  const colBtn = target.closest("[data-cm-col-action]");
  if (!colBtn) return false;
  const method = COLUMN_ACTIONS.get(colBtn.getAttribute("data-cm-col-action") || "");
  if (method) invokeGridAction(colBtn.getAttribute("data-cm-grid-id"), method);
  return true;
}

function closeMoreMenus(target: Element): void {
  document.querySelectorAll<HTMLDetailsElement>("details.cm-toolbar-more-menu[open]").forEach((menu) => {
    if (!menu.contains(target) || target.closest(".cm-toolbar-more-item")) {
      menu.removeAttribute("open");
    }
  });
}

function closeToolbarCenters(): void {
  document.querySelectorAll(".cm-toolbar-center.is-open").forEach((el) => el.classList.remove("is-open"));
  document.querySelectorAll("[data-cm-filters-toggle].is-active-open").forEach((el) => el.classList.remove("is-active-open"));
}

function toggleToolbarCenter(filtersToggle: HTMLElement): void {
  const targetId = filtersToggle.dataset.cmTarget;
  const center = targetId
    ? document.getElementById(targetId)
    : filtersToggle.closest(".cm-toolbar-unified")?.querySelector(".cm-toolbar-center");
  if (!center) return;
  const isOpen = center.classList.contains("is-open");
  closeToolbarCenters();
  if (!isOpen) {
    center.classList.add("is-open");
    filtersToggle.classList.add("is-active-open");
  }
}

function handleToolbarFiltersClick(target: Element): void {
  const filtersToggle = target.closest<HTMLElement>("[data-cm-filters-toggle]");
  if (filtersToggle) {
    toggleToolbarCenter(filtersToggle);
    return;
  }
  if (target.closest("[data-cm-filters-close]") || !target.closest(".cm-toolbar-center")) {
    closeToolbarCenters();
  }
}

function handleDocumentClick(e: Event): void {
  const target = eventTargetElement(e.target);
  if (!target) return;
  if (handleCellActionClick(e, target) || handleConfirmedLinkClick(e, target)) return;
  if (handleBatchActionClick(e, target) || handleColumnActionClick(target)) return;
  closeMoreMenus(target);
  handleToolbarFiltersClick(target);
}

export function bindDelegatedGridActions(): void {
  installConfirmationInterceptors();
  if (getGlobal()._cmGridActionsBound) {
    window.setTimeout(syncClearAllButtons, 0);
    return;
  }
  getGlobal()._cmGridActionsBound = true;
  document.addEventListener("click", handleToolbarSavedSearchClick, true);
  document.addEventListener("input", () => window.setTimeout(syncClearAllButtons, 0), true);
  document.addEventListener("cm-filter-change", () => window.setTimeout(syncClearAllButtons, 0));
  document.addEventListener("cm-grid-state-change", () => window.setTimeout(syncClearAllButtons, 0));
  window.setTimeout(syncClearAllButtons, 0);
  document.addEventListener("click", handleDocumentClick);
  document.addEventListener("input", (e) => {
    const inp = asHtmlInput(eventTargetElement(e.target)?.closest("[data-cm-grid-search]") ?? null);
    if (!inp) return;
    if (inp.getAttribute("data-cm-grid-search-apply") === "enter") return;
    invokeGridAction(inp.getAttribute("data-cm-grid-id"), "onQuickFilterChanged");
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") closeToolbarCenters();
    if (e.key !== "Enter") return;
    const inp = asHtmlInput(
      eventTargetElement(e.target)?.closest(
        '[data-cm-grid-search][data-cm-grid-search-apply="enter"]'
      ) ?? null
    );
    if (!inp) return;
    e.preventDefault();
    invokeGridAction(inp.getAttribute("data-cm-grid-id"), "reloadData");
  });
  initResponsiveToolbars();
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initResponsiveToolbars);
  }
}

function setDisplay(el: HTMLElement | null, value: string): void {
  if (el) el.style.display = value;
}

/** Width the toolbar needs to show search, filters, counters and actions on one row. */
function requiredToolbarWidth(toolbar: HTMLElement, searchField: HTMLElement | null): number {
  const left = toolbar.querySelector<HTMLElement>(".cm-toolbar-left");
  const searchActions = left?.querySelector<HTMLElement>(".cm-toolbar-search-actions");
  const leftW = (searchField ? 220 : (left?.scrollWidth || 0)) + (searchActions?.scrollWidth || 0);
  const centerW = toolbar.querySelector<HTMLElement>(".cm-toolbar-center")?.scrollWidth || 0;
  const countersW = toolbar.querySelector<HTMLElement>(".cm-toolbar-counters")?.offsetWidth || 0;
  const actionsW = toolbar.querySelector<HTMLElement>(".cm-toolbar-desktop-actions")?.offsetWidth || 160;
  return leftW + centerW + countersW + actionsW + 40;
}

function layoutToolbar(toolbar: HTMLElement): void {
  const width = toolbar.clientWidth;
  if (width === 0) return;

  const searchField = toolbar.querySelector<HTMLElement>(".cm-toolbar-left .cm-toolbar-search-field");
  const hasSearch = !!searchField;
  const desktopActions = toolbar.querySelector<HTMLElement>(".cm-toolbar-desktop-actions");
  const moreMenu = toolbar.querySelector<HTMLElement>(".cm-toolbar-more-menu");
  const filtersToggle = toolbar.querySelector<HTMLElement>(".cm-toolbar-filters-toggle");

  toolbar.classList.toggle("cm-toolbar--no-search", !hasSearch);

  if (hasSearch && window.innerWidth <= 768) {
    toolbar.classList.add("cm-toolbar--mobile");
    toolbar.classList.remove("cm-toolbar--actions-collapsed");
    setDisplay(filtersToggle, "");
    setDisplay(desktopActions, "");
    setDisplay(moreMenu, "");
    return;
  }

  toolbar.classList.remove("cm-toolbar--mobile");
  setDisplay(filtersToggle, "none");
  const shouldCollapse = width < requiredToolbarWidth(toolbar, searchField);
  toolbar.classList.toggle("cm-toolbar--actions-collapsed", shouldCollapse);
  setDisplay(desktopActions, shouldCollapse ? "none" : "");
  setDisplay(moreMenu, shouldCollapse ? "block" : "");
}

export function initResponsiveToolbars(): void {
  const toolbars = document.querySelectorAll<HTMLElement>(".cm-toolbar-unified");
  toolbars.forEach((toolbar) => {
    if (toolbar.dataset.cmResponsiveInit) return;
    toolbar.dataset.cmResponsiveInit = "1";
    const update = () => layoutToolbar(toolbar);
    update();

    if (typeof ResizeObserver !== "undefined") {
      new ResizeObserver(update).observe(toolbar);
    } else {
      window.addEventListener("resize", update);
    }
  });
}
