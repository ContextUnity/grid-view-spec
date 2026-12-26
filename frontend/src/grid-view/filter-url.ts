/** Filter state read from the DOM and its URL form. */
import { cssEscape, getGlobal } from "./dom-utils";
import { asHTMLElement, asHtmlInput, isRecord } from "./dom-guards";
import { isStringRecord, serializeColumnFilters } from "./search/column-filter-state";
import { parseColumnFilterEntry, serializeColumnFilterEntry } from "./search/filter-engine";

export type FilterState = Record<string, string | string[]>;

/** Names of the search and the filters in a request; a server reads one table. */
export const SERVER_PARAMS = { q: "q", filters: "filters", col_q: "col_q" } as const;

type StateParam = keyof typeof SERVER_PARAMS;

const STATE_PARAMS: readonly StateParam[] = ["q", "filters", "col_q"];

/**
 * Name of a search or a filter in the page address. The server marks an AG Grid table that shares
 * its page with other tables; its names are `<table id>.q` and so on. All others are plain.
 */
export function stateParam(gridId: string | null | undefined, param: StateParam): string {
  const own = gridId && document.querySelector(`[data-cm-own-state][data-grid-id="${cssEscape(gridId)}"]`);
  return own ? `${gridId}.${param}` : param;
}

/** The search text of a table in the page address. */
export function searchInUrl(gridId: string | null | undefined): string {
  return (new URLSearchParams(window.location.search).get(stateParam(gridId, "q")) ?? "").trim();
}

export function hasFilterStateInUrl(gridId: string | null | undefined): boolean {
  const params = new URLSearchParams(window.location.search);
  return STATE_PARAMS.some((param) => (params.get(stateParam(gridId, param)) ?? "").trim() !== "");
}

/** Delete the search and the filters of one table; false when there were none. */
export function clearFilterState(params: URLSearchParams, gridId: string | null | undefined): boolean {
  const present = STATE_PARAMS.map((param) => stateParam(gridId, param)).filter((name) => params.has(name));
  present.forEach((name) => params.delete(name));
  return present.length > 0;
}

/** The query of a page address as a request for one table: its own state under the plain names. */
export function serverQuery(gridId: string | null | undefined, search: string): URLSearchParams {
  const params = new URLSearchParams(search);
  const own = STATE_PARAMS.map((param) => [param, params.get(stateParam(gridId, param))] as const);
  clearFilterState(params, null);
  document.querySelectorAll<HTMLElement>("[data-cm-own-state]").forEach((table) => {
    clearFilterState(params, table.dataset.gridId);
  });
  own.forEach(([param, value]) => {
    if (value !== null) params.set(param, value);
  });
  return params;
}

export function parseColumnFiltersFromUrl(gridId: string | null | undefined): Record<string, string> {
  const raw = new URLSearchParams(window.location.search).get(stateParam(gridId, "col_q"));
  if (!raw) return {};
  try {
    const parsed: unknown = JSON.parse(raw);
    if (!isStringRecord(parsed)) return {};
    const out: Record<string, string> = {};
    Object.entries(parsed).forEach(([key, val]) => {
      const entry = parseColumnFilterEntry(val);
      if (entry) out[key] = serializeColumnFilterEntry(entry);
    });
    return out;
  } catch (error) { // allow-discard: the table opens unfiltered; reported
    console.warn("col_q URL payload is not valid JSON:", raw, error);
    return {};
  }
}

export const MS_VALUE_CHECKBOX =
  'input[type="checkbox"]:checked:not([data-ui-only])';

export function selectedFilterValues(root: Element): FilterState {
  const state: FilterState = {};
  root.querySelectorAll("[data-cm-multiselect]").forEach((msEl) => {
    const ms = asHTMLElement(msEl);
    if (!ms) return;
    const param = ms.dataset.filterParam || ms.dataset.filterId || "period";
    const vals = Array.from(ms.querySelectorAll<HTMLInputElement>(MS_VALUE_CHECKBOX)).map((cb) => cb.value);
    if (ms.dataset.cmSingleselect === "1") {
      state[param] = vals[0] || "";
    } else {
      state[param] = vals;
    }
  });
  root.querySelectorAll("[data-cm-period-multiselect]").forEach((msEl) => {
    const ms = asHTMLElement(msEl);
    if (!ms) return;
    const param = ms.dataset.filterParam || ms.dataset.filterId || "period";
    const periodFilter = getGlobal().CMPeriodFilter;
    const vals =
      periodFilter && typeof periodFilter.selectedValues === "function"
        ? periodFilter.selectedValues(ms)
        : [];
    if (ms.dataset.cmSingleselect === "1") {
      state[param] = vals[0] || "";
    } else {
      state[param] = vals;
    }
  });
  root.querySelectorAll("select[data-filter-id]").forEach((selEl) => {
    if (!(selEl instanceof HTMLSelectElement)) return;
    const param = selEl.name || selEl.dataset.filterId;
    if (param) state[param] = selEl.value;
  });
  const groupedValues = new Map<string, string[]>();
  root.querySelectorAll<HTMLSelectElement>("select[data-cm-grouped-select]").forEach((select) => {
    const param = select.name || select.closest<HTMLElement>("[data-filter-id]")?.dataset.filterParam;
    if (!param) return;
    const selected = groupedValues.get(param) || [];
    if (select.value) selected.push(select.value);
    groupedValues.set(param, selected);
  });
  groupedValues.forEach((values, param) => {
    // Preserve an explicit empty state so buildFilterUrl removes a prior CSV
    // value rather than leaving it in the browser URL.
    state[param] = values;
  });
  root.querySelectorAll<HTMLInputElement>("[data-cm-filter-input]").forEach((input) => {
    const field = asHTMLElement(input.closest("[data-filter-id]"));
    const param = field?.dataset.filterParam || field?.dataset.filterId || input.name;
    if (!param) return;
    state[param] = input.type === "checkbox" ? (input.checked ? input.value || "1" : "") : input.value;
  });
  const search = asHtmlInput(root.querySelector("[data-cm-search]"));
  if (search && search.name) state[search.name] = search.value;
  return state;
}

export function filterNavigateHref() {
  const url = new URL(window.location.href);
  url.pathname = url.pathname.replace(/\/fragment\/?$/, "/");
  return url.href;
}

export function buildFilterUrl(baseUrl: string, state: FilterState): string {
  const url = new URL(baseUrl, window.location.origin);
  Object.entries(state).forEach(([key, val]) => {
    if (val === "" || val == null || (Array.isArray(val) && val.length === 0)) {
      url.searchParams.delete(key);
      return;
    }
    if (Array.isArray(val)) url.searchParams.set(key, val.join(","));
    else url.searchParams.set(key, String(val));
  });
  return url.pathname + url.search;
}

export function activeExportColIds(gridId: string): string {
  if (!gridId) return "";
  const gridView = getGlobal().GridView;
  const handle =
    gridView?.byId && typeof gridView.byId.get === "function" ? gridView.byId.get(gridId) : null;
  if (handle && isRecord(handle) && isRecord(handle.adapter)) {
    const getDisplayed = handle.adapter.getDisplayedColumnIds;
    if (typeof getDisplayed === "function") {
      const ids = getDisplayed.call(handle.adapter);
      if (Array.isArray(ids)) return ids.map(String).join(",");
    }
  }
  return "";
}

export function withActiveTableColumns(urlString: string, scopeEl: Element | null | undefined): string {
  const url = new URL(urlString, window.location.origin);
  const anchor =
    scopeEl && scopeEl.closest
      ? scopeEl.closest("[data-cm-toolbar-search-root], .cm-dashboard-page, .cm-page-table-layout")
      : null;
  const toolbarRoot = asHTMLElement(
    anchor?.querySelector("[data-cm-toolbar-search-root][data-cm-table-grid-id]")
  );
  const tableShell = asHTMLElement(anchor?.querySelector("[data-cm-table-shell][data-grid-id]"));
  const gridId = toolbarRoot?.dataset.cmTableGridId || tableShell?.dataset.gridId || "";
  const cols = activeExportColIds(gridId);
  if (cols) url.searchParams.set("export_cols", cols);
  else url.searchParams.delete("export_cols");
  const colQ = serializeColumnFilters(anchor || document);
  if (colQ) url.searchParams.set(SERVER_PARAMS.col_q, colQ);
  else url.searchParams.delete(SERVER_PARAMS.col_q);
  return url.pathname + url.search;
}
