import {
  isEmptyCellValue,
  matchColumnFilterEntry,
  matchToolbarQuery,
  parseColumnFilterEntry,
  parseCellFilterTokens,
} from "./search/filter-engine";
import { singleNumber } from "./format";
import type { CellValue } from "./search/column-scope";
import { SearchProfile } from "./search/contract";
import { isSafeLinkUrl } from "./link-url";
import { isToolbarQueryCommitReady } from "./search/query-commit";
import { headerSearchProfile } from "./search/column-filter-state";
import {
  cellValue,
  collectRowCellValuesFromDom,
  collectRowCellsByKeyFromDom,
  collectSearchColumnsFromTable,
} from "./search/row-haystack";
import {
  collectColumnFiltersFromTable,
  syncColumnFilterChrome,
  headerFilterMatch,
} from "./search/column-filter-state";
import { ChartsBridge } from "./charts-bridge";
import { cssEscape, formatRecordCount, getGlobal, queryRecordCounters, replaceUrlPreservingState } from "./dom-utils";
import { syncClearAllButtons } from "./clear-buttons";
import { clearFilterState, searchInUrl } from "./filter-url";
import { invokeAction } from "./registry-api";
import { confirmAndInvokeFromElement } from "./action-confirmation";
import { asHTMLElement, eventTargetElement, isRecord } from "./dom-guards";
import type { ChartRuntimeDict, RowDict } from "../types/chart-bind";

type RowGroup = {
  section: HTMLTableRowElement | null;
  rows: HTMLTableRowElement[];
};

type ClientFilterState = Record<string, string | string[]>;

function isClientFilterState(value: unknown): value is ClientFilterState {
  return (
    isRecord(value) &&
    Object.values(value).every(
      (item) =>
        typeof item === "string" ||
        (Array.isArray(item) && item.every((entry) => typeof entry === "string")),
    )
  );
}

function isRowDict(value: unknown): value is RowDict {
  if (!isRecord(value)) return false;
  return Object.values(value).every(
    (v) =>
      v === null ||
      typeof v === "string" ||
      typeof v === "number" ||
      typeof v === "boolean",
  );
}

function isChartRuntimeDict(value: unknown): value is ChartRuntimeDict {
  return isRecord(value);
}

/** The number of ``cell``: one that Python wrote as a number, else the only one in a text. */
function cellNumber(cell: HTMLElement | null, text: string, locale?: string): number | null {
  return singleNumber(cellValue(cell, text, locale), locale);
}

/** Sum one column over ``rows``. */
function sumColumn(rows: ArrayLike<Element>, colKey: string): number {
  const selector = 'td[data-cm-col-key="' + cssEscape(colKey) + '"]';
  let sum = 0;
  Array.from(rows).forEach((row) => {
    const cell = asHTMLElement(row.querySelector(selector));
    const raw =
      cell?.dataset.cmExportRaw ??
      cell?.dataset.cmSortVal ??
      cell?.textContent ??
      "";
    sum += cellNumber(cell, raw) ?? 0;
  });
  return sum;
}

function asHtmlTable(el: Element | null | undefined): HTMLTableElement | null {
  return el instanceof HTMLTableElement ? el : null;
}

function simpleTableWrapper(table: HTMLTableElement): HTMLElement | null {
  const wrapper =
    table.closest(
      ".cm-simple-wrapper, .cm-table-shell, .cm-page-table-layout, .cm-dashboard-page",
    ) || table.parentElement;
  return asHTMLElement(wrapper);
}

export function ensureSimpleTableForTable(
  tableEl: Element | null | undefined,
): SimpleTable | null {
  if (!tableEl) return null;
  const table = tableEl.matches("[data-cm-table]")
    ? asHtmlTable(tableEl)
    : asHtmlTable(tableEl.querySelector("[data-cm-table]"));
  if (!table) return null;
  if (table._cmSimpleTable instanceof SimpleTable) return table._cmSimpleTable;
  const wrapper = simpleTableWrapper(table);
  if (!wrapper) return null;
  const instance = new SimpleTable(wrapper, table);
  table._cmSimpleTable = instance;
  return instance;
}

export function resolveDataTable(
  el: Element | null | undefined,
): HTMLTableElement | null {
  if (!el) return null;
  if (el.matches("[data-cm-table][data-cm-col-filters]"))
    return asHtmlTable(el);
  return asHtmlTable(el.querySelector("[data-cm-table][data-cm-col-filters]"));
}

/**
 * Clear a simple table's column filters + search by grid id. The byId registry
 * holds the column-settings host (not the SimpleTable) for simple grids, so the
 * toolbar clear-all action resolves the table from the DOM instead.
 */
export function clearSimpleTableFiltersForGrid(gridId: string): boolean {
  if (!gridId) return false;
  const esc =
    cssEscape(gridId);
  const shell = document.getElementById("cm-table-" + gridId);
  let table = resolveDataTable(shell);
  if (!table)
    table = resolveDataTable(
      document.querySelector('[data-grid-id="' + esc + '"]'),
    );
  if (!table) return false;
  const simple = ensureSimpleTableForTable(table);
  if (!simple) return false;
  simple.clearAllFilters();
  return true;
}

export function applyTableFilters(tableEl: Element | null | undefined): void {
  const table = resolveDataTable(tableEl);
  if (!table) return;
  const simple = ensureSimpleTableForTable(table);
  if (simple) {
    simple.applyAllFilters();
    return;
  }
  const wrapper = simpleTableWrapper(table);
  if (!wrapper) return;
  new SimpleTable(wrapper, table).applyAllFilters();
}

/** Apply values from a client-scoped filter bar to matching table column keys. */
export function applyClientFilterState(
  tableEl: Element | null | undefined,
  state: Record<string, string | string[]>,
): void {
  const table = resolveDataTable(tableEl);
  if (!table) return;
  table.dataset.cmClientFilters = JSON.stringify(state);
  ensureSimpleTableForTable(table)?.applyAllFilters();
}

export function applyFiltersInScope(
  scope: Document | Element | null | undefined,
): void {
  const root = scope && "querySelectorAll" in scope ? scope : document;
  root
    .querySelectorAll("[data-cm-table][data-cm-col-filters]")
    .forEach((tableEl) => {
      const table = asHtmlTable(tableEl);
      if (table) ensureSimpleTableForTable(table)?.applyAllFilters();
    });
}

export function ensureSimpleTableLayout(
  layout: Element | null | undefined,
): SimpleTable | null {
  if (!layout) return null;
  const table = layout.querySelector("[data-cm-table]");
  return ensureSimpleTableForTable(table);
}

export class SimpleTable {
  sortKey: string | null;
  sortDir: "asc" | "desc" | null;
  w: HTMLElement;
  table: HTMLTableElement;
  tbody: HTMLTableSectionElement;

  constructor(wrapper: HTMLElement, tableEl?: HTMLTableElement | null) {
    this.sortKey = null;
    this.sortDir = null;
    this.w = wrapper;
    const table =
      tableEl || asHtmlTable(wrapper.querySelector("[data-cm-table]"));
    if (!table) throw new Error("SimpleTable: missing [data-cm-table]");
    this.table = table;
    const tbody = table.querySelector("tbody");
    if (!(tbody instanceof HTMLTableSectionElement))
      throw new Error("SimpleTable: missing tbody");
    this.tbody = tbody;
    Array.from(this.tbody.querySelectorAll("tr")).forEach((row, index) => {
      row.dataset.cmIdx = String(index);
    });
    this.bind();
  }
  _hasSectionGroups(): boolean {
    return this.tbody.querySelector(".cm-row-section") !== null;
  }
  _rowGroups(): RowGroup[] {
    const groups: RowGroup[] = [];
    let current: RowGroup | null = null;
    Array.from(this.tbody.children).forEach((child) => {
      if (!(child instanceof HTMLTableRowElement)) return;
      const tr = child;
      if (tr.classList.contains("cm-row-section")) {
        current = { section: tr, rows: [] };
        groups.push(current);
        return;
      }
      if (tr.classList.contains("cm-row")) {
        if (!current) {
          current = { section: null, rows: [] };
          groups.push(current);
        }
        current.rows.push(tr);
      }
    });
    return groups;
  }
  _compareRows(
    a: HTMLTableRowElement,
    b: HTMLTableRowElement,
    idx: number,
    dir: "asc" | "desc",
    numeric: boolean,
    locale: string | undefined,
  ): number {
    const cellA = asHTMLElement(
      a.querySelector('td[data-cm-col="' + idx + '"]') || a.children[idx],
    );
    const cellB = asHTMLElement(
      b.querySelector('td[data-cm-col="' + idx + '"]') || b.children[idx],
    );
    const va = cellA?.dataset.cmSortVal ?? cellA?.textContent?.trim() ?? "";
    const vb = cellB?.dataset.cmSortVal ?? cellB?.textContent?.trim() ?? "";
    const emptyA = isEmptyCellValue(va);
    const emptyB = isEmptyCellValue(vb);
    if (emptyA && emptyB) return 0;
    if (emptyA) return 1;
    if (emptyB) return -1;
    // Numbers stand before texts; a text counts as a number only in a numeric column.
    const order = (cell: HTMLElement | null, text: string) =>
      numeric || cell?.dataset.cmSortNum === "1" ? cellNumber(cell, text, locale) : null;
    const na = order(cellA, va);
    const nb = order(cellB, vb);
    let cmp: number;
    if (na !== null && nb !== null) cmp = na - nb;
    else if (na !== null) cmp = -1;
    else if (nb !== null) cmp = 1;
    else cmp = va.localeCompare(vb, undefined, { numeric: true, sensitivity: "accent" });
    return dir === "asc" ? cmp : -cmp;
  }
  _appendRowGroups(groups: RowGroup[]): void {
    groups.forEach((group) => {
      if (group.section) this.tbody.appendChild(group.section);
      group.rows.forEach((row) => {
        this.tbody.appendChild(row);
      });
    });
  }
  bind(): void {
    this.w.querySelectorAll("[data-cm-sort]").forEach((thEl) => {
      const th = asHTMLElement(thEl);
      if (!th) return;
      if (th.dataset.cmBound) return;
      th.dataset.cmBound = "1";
      th.addEventListener("click", (e) => {
        const target = eventTargetElement(e.target);
        if (
          target?.closest(
            "[data-cm-col-filter-trigger], [data-cm-col-filter-clear], [data-cm-col-resize], .cm-th-header-tools, [data-cm-th-tools]",
          )
        ) {
          return;
        }
        if (!th.dataset.cmSort) return;
        this._sort(th);
      });
    });
    const inp = asHTMLElement(
      this.w.querySelector("[data-cm-search]") ||
        this.w
          .closest(".cm-page-table-layout, .cm-dashboard-page, .cm-grid-view-spec")
          ?.querySelector("[data-cm-toolbar-search]"),
    );
    if (inp && !inp.dataset.cmBound) {
      inp.dataset.cmBound = "1";
      inp.addEventListener("input", () => {
        this.applyAllFilters();
      });
    }
    this.tbody.querySelectorAll("[data-cm-row-url]").forEach((rowEl) => {
      const row = asHTMLElement(rowEl);
      if (!row) return;
      if (row.dataset.cmRowUrlBound) return;
      row.dataset.cmRowUrlBound = "1";
      row.style.cursor = "pointer";
      row.addEventListener("click", (event) => {
        const target = eventTargetElement(event.target);
        if (
          target?.closest("a,button,[data-cm-cell-action],[data-cm-cell-edit]")
        )
          return;
        const url = row.dataset.cmRowUrl;
        if (url && isSafeLinkUrl(url)) {
          const linkTarget = row.dataset.cmRowTarget;
          confirmAndInvokeFromElement(row, () => {
            if (linkTarget) window.open(url, linkTarget, linkTarget === "_blank" ? "noopener,noreferrer" : "");
            else window.location.href = url;
          });
        }
      });
    });
    this.tbody.querySelectorAll("[data-cm-row-action]").forEach((rowEl) => {
      const row = asHTMLElement(rowEl);
      if (!row) return;
      if (row.dataset.cmRowActionBound) return;
      row.dataset.cmRowActionBound = "1";
      row.style.cursor = "pointer";
      row.addEventListener("click", (event) => {
        const target = eventTargetElement(event.target);
        if (
          target?.closest("a,button,[data-cm-cell-action],[data-cm-cell-edit]")
        )
          return;
        const action = row.dataset.cmRowAction;
        if (!action) return;
        confirmAndInvokeFromElement(row, () => {
          invokeAction(action, {
            rowId: row.dataset.cmRowId,
            gridId: this.w.getAttribute("data-grid-id") || undefined,
            params: rowActionParams(row),
            event,
            source: "row",
          });
        });
      });
    });
    if (!this.tbody.dataset.cmCopyBound) {
      this.tbody.dataset.cmCopyBound = "1";
      this.tbody.addEventListener("click", (event) => {
        const target = eventTargetElement(event.target);
        if (target?.closest("a,button,input,select,[data-cm-cell-edit]")) return;
        const cell = target?.closest("td[data-cm-copyable]");
        if (!(cell instanceof HTMLElement)) return;
        const text = (cell.dataset.cmExportRaw || cell.textContent || "").trim();
        if (!text || !navigator.clipboard?.writeText) return;
        navigator.clipboard
          .writeText(text)
          .then(() => {
            window.dispatchEvent(
              new CustomEvent("cm:notify", {
                detail: { message: "Copied: " + text, tone: "info", duration: 1800 },
              }),
            );
          })
          .catch(() => {});
      });
    }
  }
  _colIndex(th: HTMLElement): number {
    const idx = th.dataset.cmCol;
    if (idx !== void 0 && idx !== "") {
      return parseInt(idx, 10);
    }
    return th.parentElement
      ? Array.from(th.parentElement.children).indexOf(th)
      : 0;
  }
  _sort(th: HTMLElement): void {
    const key = th.dataset.cmSort || "";
    this.sortDir =
      this.sortKey === key
        ? this.sortDir === "asc"
          ? "desc"
          : this.sortDir === "desc"
            ? null
            : "asc"
        : "asc";
    this.sortKey = this.sortDir ? key : null;
    const idx = this._colIndex(th);
    const numeric =
      headerSearchProfile(th) === SearchProfile.Numeric ||
      th.dataset.cmSortType === "numeric";
    const locale = th.dataset.cmLocale;
    if (this._hasSectionGroups()) {
      if (!this.sortDir) {
        Array.from(this.tbody.querySelectorAll("tr"))
          .sort((a, b) => Number(a.dataset.cmIdx) - Number(b.dataset.cmIdx))
          .forEach((row) => this.tbody.appendChild(row));
      } else {
        const groups = this._rowGroups();
        const dir = this.sortDir;
        groups.forEach((group) => {
          group.rows.sort((a, b) => this._compareRows(a, b, idx, dir, numeric, locale));
        });
        this._appendRowGroups(groups);
      }
    } else {
      const rows = Array.from(
        this.tbody.querySelectorAll<HTMLTableRowElement>(".cm-row"),
      );
      if (!this.sortDir) {
        rows.sort((a, b) => Number(a.dataset.cmIdx) - Number(b.dataset.cmIdx));
      } else {
        const dir = this.sortDir;
        rows.sort((a, b) => this._compareRows(a, b, idx, dir, numeric, locale));
      }
      rows.forEach((row) => this.tbody.appendChild(row));
    }
    this.w.querySelectorAll("[data-cm-sort]").forEach((headerEl) => {
      const headerTh = asHTMLElement(headerEl);
      if (!headerTh) return;
      const isSorted =
        this.sortDir !== null && headerTh.dataset.cmSort === this.sortKey;
      headerTh.classList.toggle("cm-th-sorted", isSorted);
      headerTh.classList.toggle(
        "cm-th-sort-asc",
        isSorted && this.sortDir === "asc",
      );
      headerTh.classList.toggle(
        "cm-th-sort-desc",
        isSorted && this.sortDir === "desc",
      );
    });
    // Sort glyphs are rendered from CSS tokens (table-header-chrome.css),
    // driven by the cm-th-sort-asc / cm-th-sort-desc state classes set above.
    // The .cm-sort-arrow span is a mask-only icon box; no textContent mutation.
  }
  clearAllFilters(): void {
    const toolbarSearch = this.w
      .closest(".cm-dashboard-page, .cm-grid-view-spec")
      ?.querySelector("[data-cm-toolbar-search]");
    if (toolbarSearch instanceof HTMLInputElement) {
      toolbarSearch.value = "";
      delete toolbarSearch.dataset.cmSearchCommitted;
      toolbarSearch.dispatchEvent(new Event("input", { bubbles: true }));
    }
    this.w
      .querySelectorAll<HTMLElement>("th[data-cm-col-key]")
      .forEach((th) => {
        delete th.dataset.cmColFilterValue;
      });
    this.w
      .querySelectorAll<HTMLElement>(".cm-col-filter-btn")
      .forEach((btn) => {
        btn.classList.remove("is-active", "is-open");
      });
    this.w
      .querySelectorAll<HTMLElement>(".cm-col-filter-clear")
      .forEach((btn) => {
        btn.classList.remove("is-visible");
      });
    const url = new URL(window.location.href);
    const gridId = this._gridId();
    clearFilterState(url.searchParams, gridId);
    replaceUrlPreservingState(url);
    this.applyAllFilters();
    document.dispatchEvent(
      new CustomEvent("cm-grid-state-change", { detail: { gridId } }),
    );
  }
  _gridId(): string {
    return (
      this.w.dataset.gridId ||
      this.table.closest<HTMLElement>("[data-grid-id]")?.dataset.gridId ||
      ""
    );
  }
  _resolveToolbarQuery(
    toolbarSearch: Element | null,
    localSearch: Element | null,
  ): string {
    const toolbarInput =
      toolbarSearch instanceof HTMLInputElement ? toolbarSearch : null;
    const localInput =
      localSearch instanceof HTMLInputElement ? localSearch : null;
    const raw = (
      (toolbarInput && toolbarInput.value) ||
      (localInput && localInput.value) ||
      ""
    ).trim();
    const input = toolbarInput || localInput;
    const searchColumns = collectSearchColumnsFromTable(this.table);
    if (input) {
      if (isToolbarQueryCommitReady(raw, { columns: searchColumns })) {
        if (raw) input.dataset.cmSearchCommitted = raw;
        else delete input.dataset.cmSearchCommitted;
        return raw;
      }
      return (input.dataset.cmSearchCommitted || "").trim();
    }
    return raw || searchInUrl(this._gridId());
  }
  _cellTextForFilter(
    row: HTMLTableRowElement,
    colKey: string,
    locale: string | undefined,
  ): CellValue {
    var esc =
      cssEscape(colKey);
    var cell = row.querySelector('td[data-cm-col-key="' + esc + '"]');
    const cellEl = asHTMLElement(cell);
    if (!cellEl) return "";
    return cellValue(cellEl, (cellEl.dataset.cmExportRaw || cellEl.textContent || "").trim(), locale);
  }
  _syncTableEmptyState(shownRows: number, filtered: boolean): void {
    const emptyRow = asHTMLElement(
      this.tbody.querySelector("tr[data-cm-table-empty]"),
    );
    if (!emptyRow) return;
    const hasDataRows = this.tbody.querySelectorAll(".cm-row").length > 0;
    if (!hasDataRows) {
      emptyRow.hidden = true;
      return;
    }
    emptyRow.hidden = !(filtered && shownRows === 0);
  }
  _syncSectionVisibility(colKeys: string[], globalActive: boolean): void {
    const filtering = colKeys.length > 0 || globalActive;
    const hideSole = !!this.table.dataset.cmHideSoleSection;

    // Collect section rows and whether each has visible rows.
    type SectionEntry = { el: HTMLElement; hasVisible: boolean };
    const sections: SectionEntry[] = [];
    this.tbody.querySelectorAll(".cm-row-section").forEach((sectionEl) => {
      const sectionRow = asHTMLElement(sectionEl);
      if (!sectionRow) return;
      let next = sectionRow.nextElementSibling;
      let anyVisible = false;
      while (next && !next.classList.contains("cm-row-section")) {
        const rowEl = asHTMLElement(next);
        if (rowEl?.classList.contains("cm-row") && !rowEl.hidden)
          anyVisible = true;
        next = next.nextElementSibling;
      }
      sections.push({ el: sectionRow, hasVisible: anyVisible });
    });

    const visibleSectionCount = sections.filter((s) => s.hasVisible).length;
    for (const { el, hasVisible } of sections) {
      if (!filtering) {
        el.hidden = false;
      } else if (!hasVisible) {
        // Always hide empty sections during filtering.
        el.hidden = true;
      } else if (hideSole && visibleSectionCount === 1) {
        // Single remaining section: header is redundant, hide it.
        el.hidden = true;
      } else {
        el.hidden = false;
      }
    }
  }
  applyAllFilters(): void {
    const layout = this.w;
    const table = this.table;
    const tbody = table.querySelector("tbody");
    if (!tbody) return;
    this.tbody = tbody;
    const toolbarSearch =
      layout.querySelector("[data-cm-toolbar-search]") ||
      layout
        .closest(".cm-page-table-layout, .cm-dashboard-page, .cm-grid-view-spec")
        ?.querySelector("[data-cm-toolbar-search]") ||
      null;
    const localSearch = layout.querySelector("[data-cm-search]");
    const shell = this.table.closest(".cm-table-shell");
    const hasServerPagination = !!shell?.querySelector(
      "[data-cm-table-pagination]",
    );
    const toolbarSearchEl = asHTMLElement(toolbarSearch);
    const serverToolbarSearch =
      hasServerPagination &&
      toolbarSearchEl?.dataset?.cmSearchBackend === "server";
    const globalQ = serverToolbarSearch
      ? ""
      : this._resolveToolbarQuery(toolbarSearch, localSearch);
    const globalActive = !!globalQ;
    const colFilters = collectColumnFiltersFromTable(this.table);
    const colKeys = Object.keys(colFilters);
    const hasColFilters = colKeys.length > 0;
    let clientFilters: ClientFilterState = {};
    try {
      const parsed: unknown = JSON.parse(this.table.dataset.cmClientFilters || "{}");
      if (isClientFilterState(parsed)) clientFilters = parsed;
    } catch (error) { // allow-discard: other filters still apply; reported
      console.error("client filters are not valid JSON:", this.table.dataset.cmClientFilters, error);
      clientFilters = {};
    }
    const clientFilterKeys = Object.keys(clientFilters).filter((key) => {
      const value = clientFilters[key];
      return Array.isArray(value) ? value.length > 0 : value !== "";
    });
    const searchColumns = collectSearchColumnsFromTable(this.table);
    let shown = 0;
    this.tbody.querySelectorAll(".cm-row").forEach((rowEl) => {
      if (!(rowEl instanceof HTMLTableRowElement)) return;
      const row = rowEl;
      let match = true;
      if (hasColFilters) {
        match = colKeys.every((key) => {
          const entry = parseColumnFilterEntry(colFilters[key]);
          if (!entry) return true;
          var esc =
            cssEscape(key);
          const th = table.querySelector('th[data-cm-col-key="' + esc + '"]');
          const td = row.querySelector<HTMLElement>(
            'td[data-cm-col-key="' + esc + '"]',
          );
          const colMatch = headerFilterMatch(th);
          const profile = headerSearchProfile(th);
          const tokens = parseCellFilterTokens(td, colMatch);
          const cellText = this._cellTextForFilter(
            row,
            key,
            asHTMLElement(th)?.dataset.cmLocale,
          );
          return matchColumnFilterEntry(cellText, entry, {
            tokens,
            match: colMatch,
            profile,
            numeric: profile === SearchProfile.Numeric || th?.getAttribute("data-cm-sort-type") === "numeric",
          });
        });
      }
      if (match && globalActive) {
        const cellsByKey = collectRowCellsByKeyFromDom(row, searchColumns);
        const rowCells = Object.values(cellsByKey);
        match = matchToolbarQuery(collectRowCellValuesFromDom(row).join(" "), globalQ, {
          cells: rowCells.length ? rowCells : collectRowCellValuesFromDom(row),
          cellsByKey,
          columns: searchColumns,
        });
      }
      if (match && clientFilterKeys.length) {
        match = clientFilterKeys.every((key) => {
          const esc =
            cssEscape(key);
          const cell = row.querySelector<HTMLElement>('td[data-cm-col-key="' + esc + '"]');
          const cellValue = cell?.dataset.cmExportRaw ?? cell?.textContent?.trim() ?? "";
          const selected = clientFilters[key];
          const values = Array.isArray(selected) ? selected : [selected];
          return values.includes(cellValue);
        });
      }
      if (match) {
        row.hidden = false;
        row.removeAttribute("hidden");
      } else {
        row.hidden = true;
      }
      if (match) shown++;
    });
    const filtered = globalActive || hasColFilters || clientFilterKeys.length > 0;
    this._syncSectionVisibility(colKeys, filtered);
    this._syncTableEmptyState(shown, filtered);
    this._syncRecordCounters(shown);
    this._syncTableFooter(filtered);
    syncColumnFilterChrome(this.table);
    syncClearAllButtons();
    this._syncGridViewCharts();
    const gridId = this._gridId();
    if (gridId && !serverToolbarSearch) {
      getGlobal().GridView?.AgGrid?.syncExportLinks?.(gridId);
    }
  }
  removeRows(predicateOrIds: ((row: HTMLElement) => boolean) | readonly string[]): number {
    const idSet = typeof predicateOrIds === "function" ? null : new Set(predicateOrIds.map(String));
    const matches = (row: HTMLElement): boolean => {
      if (typeof predicateOrIds === "function") return predicateOrIds(row);
      const id = row.dataset.cmRowId || row.dataset.rowId || "";
      return idSet !== null && id.length > 0 && idSet.has(id);
    };
    let removed = 0;
    this.tbody.querySelectorAll(".cm-row").forEach((node) => {
      const row = asHTMLElement(node);
      if (row && matches(row)) {
        row.remove();
        removed += 1;
      }
    });
    if (removed > 0) this.refreshRows();
    return removed;
  }
  refreshRows(): void {
    const visibleRows = this.tbody.querySelectorAll(".cm-row:not([hidden])").length;
    this._syncSectionVisibility([], false);
    this._syncTableEmptyState(visibleRows, false);
    this._syncRecordCounters(visibleRows);
    this._syncTableFooter(false);
    this._syncGridViewCharts();
  }
  _syncRecordCounters(shownRows: number): void {
    queryRecordCounters(this.table, this.w).forEach((counterEl) => {
      const counter = asHTMLElement(counterEl);
      if (!counter) return;
      const totalAttr = counter.dataset.cmCountTotal;
      if (totalAttr) {
        counter.textContent = formatRecordCount(shownRows, totalAttr);
        return;
      }
      const field = counter.dataset.cmCountField;
      if (field) {
        const sum = sumColumn(this.tbody.querySelectorAll(".cm-row:not([hidden])"), field);
        counter.textContent = formatRecordCount(sum);
        return;
      }
      counter.textContent = formatRecordCount(shownRows);
    });
  }
  _syncTableFooter(active: boolean): void {
    const tfoot = this.table.querySelector("tfoot");
    if (!(tfoot instanceof HTMLElement)) return;
    if (this._hasSectionGroups()) {
      const visibleSections = this.tbody.querySelectorAll(
        ".cm-row-section:not([hidden])",
      ).length;
      tfoot.hidden = active && visibleSections <= 1;
      if (tfoot.hidden) return;
    }
    tfoot.hidden = false;
  }
  _syncGridViewCharts(): void {
    if (!this.w.dataset.cmChartSource) return;
    if (!this.tbody.querySelector(".cm-row[data-cm-chart-row]")) return;
    const rows: RowDict[] = [];
    this.tbody.querySelectorAll(".cm-row:not([hidden])").forEach((trEl) => {
      const tr = asHTMLElement(trEl);
      if (!tr) return;
      const raw = tr.dataset.cmChartRow;
      if (!raw) return;
      try {
        const parsed: unknown = JSON.parse(raw);
        if (isRowDict(parsed)) rows.push(parsed);
      } catch (error) { // allow-discard: the other rows still chart; the failure is reported
        console.error("chart row payload is not valid JSON:", raw, error);
      }
    });
    // The renderer marks exactly one simple table as the spec's chart source.
    // Its visible rows refresh sibling static charts. A summary table elsewhere
    // in the same spec must never overwrite those chart values.
    const scope = this.w.closest("[data-cm-grid-view-spec]") ?? this.w;
    scope.querySelectorAll("[data-cm-chart-config]").forEach((node) => {
      const el = asHTMLElement(node);
      // A chart that declares its own `data` is not bound to table rows.
      if (!el || el.dataset.cmChartInteractive || el.dataset.cmChartOwnData) return;
      let config: ChartRuntimeDict;
      try {
        const parsed: unknown = JSON.parse(el.dataset.cmChartConfig || "{}");
        if (!isChartRuntimeDict(parsed)) return;
        config = parsed;
      } catch (error) {
        console.error("chart config is not valid JSON:", el.dataset.cmChartConfig, error);
        return;
      }
      if (config.dataSource === "grid_filtered") return;
      ChartsBridge.refreshChartWrap(node, config, rows);
    });
  }
}

/** Row action params rendered per row (`data-cm-row-params`), for the action handler. */
function rowActionParams(row: HTMLElement): Record<string, unknown> | undefined {
  const raw = row.dataset.cmRowParams;
  if (!raw) return undefined;
  try {
    const parsed: unknown = JSON.parse(raw);
    return parsed && typeof parsed === "object" && !Array.isArray(parsed)
      ? (parsed as Record<string, unknown>)
      : undefined;
  } catch (error) {
    console.error("row action params are not valid JSON:", raw, error);
    return undefined;
  }
}
