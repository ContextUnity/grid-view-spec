/** Simple-table boot: wires filters, column settings and cell UI over a scope. */
import { initColumnFilters } from "./column-filters";
import { initInstalledColumnSettings } from "./column-settings-bridge";
import { runIsolated } from "./dom-utils";
import { applyFiltersInScope } from "./simple-table";
import { initSimpleTableColumnResize } from "./simple-table-column-resize";
import { initTableCellUi } from "./table-cell-ui";

export function initAllSimpleTables(
  root: Document | Element | null | undefined,
): void {
  const scope = root && "querySelectorAll" in root ? root : document;
  // Isolate each sub-step: a throw in one (e.g. column filters) must not prevent
  // column settings, cell UI, or initial filtering from initializing.
  const initStep = (name: string, fn: () => void): void =>
    runIsolated("[GridView] simple-table init failed: " + name, fn);
  initStep("initColumnFilters", () => initColumnFilters(scope));
  const settingsRoots =
    scope instanceof Element && scope.matches('[data-cm-column-settings="1"]')
      ? [scope, ...Array.from(scope.querySelectorAll('[data-cm-column-settings="1"]'))]
      : Array.from(scope.querySelectorAll('[data-cm-column-settings="1"]'));
  settingsRoots.forEach((shell) => {
    initStep("initSimpleTableColumnSettings", () => initInstalledColumnSettings(shell));
  });
  initStep("initSimpleTableColumnResize", () => initSimpleTableColumnResize(scope));
  initStep("initTableCellUi", () => initTableCellUi(scope));
  initStep("applyFiltersInScope", () => applyFiltersInScope(scope));
}

export function attachSimpleTableGlobals() {
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", () =>
      initAllSimpleTables(document),
      { once: true },
    );
  } else {
    initAllSimpleTables(document);
  }
  // htmx:afterSwap re-boot is owned solely by installRuntimeBoot() — binding it
  // here too caused redundant concurrent bootScope passes per swap.
}
