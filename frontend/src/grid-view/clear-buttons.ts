import { cssEscape } from "./dom-utils";
import { hasFilterStateInUrl } from "./filter-url";
import { resolveToolbarSearchInput } from "./toolbar-search-input";

function hasActiveSearch(toolbar: Element | null, gridId: string): boolean {
  const inputs = [
    ...Array.from(toolbar?.querySelectorAll<HTMLInputElement>("[data-cm-toolbar-search], [data-cm-search]") ?? []),
    resolveToolbarSearchInput(gridId),
  ];
  return inputs.some(
    (input) => !!input && !!(input.value.trim() || (input.dataset.cmSearchCommitted || "").trim()),
  );
}

/** Show each "clear all" button while its table has a search or a filter. */
export function syncClearAllButtons(): void {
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
    const toolbarSearchActive = hasActiveSearch(toolbar, gridId);
    btn.classList.toggle(
      "is-hidden",
      !(handleActive || toolbarFilterActive || simpleActive || agActive || toolbarSearchActive || hasFilterStateInUrl(gridId))
    );
  });
}
