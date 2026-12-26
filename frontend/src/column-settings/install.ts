import { createAgGridColumnAdapter } from "./ag-grid-adapter";
import { createDomTableColumnAdapter } from "./dom-table-adapter";
import { cssEscape } from "../grid-view/dom-utils";
import { storedPresets } from "./page-state";
import { getColSelectorPanel } from "./helpers";
import { ColumnSettingsHost } from "./host";
import type {
  ColumnAdapter,
  ColumnMetaInput,
  ColumnSettingsHandle,
  ColumnSettingsOptions,
  StoredColumnPreset,
} from "./types";

type ColumnSettingsWrapper = HTMLElement & { _colSettings?: ColumnSettingsHost };

function isColumnMetaInput(value: unknown): value is ColumnMetaInput {
  return (
    typeof value === "object" &&
    value !== null &&
    "colId" in value &&
    typeof (value as ColumnMetaInput).colId === "string"
  );
}

function parseColumnsMeta(raw: string): ColumnMetaInput[] {
  try {
    const parsed: unknown = JSON.parse(raw);
    if (!Array.isArray(parsed)) return [];
    return parsed.filter(isColumnMetaInput);
  } catch (error) { // allow-discard: settings open without it; reported
    console.error("column metadata is not valid JSON:", raw, error);
    return [];
  }
}

function parseStringArray(raw: string): string[] {
  try {
    const parsed: unknown = JSON.parse(raw);
    if (!Array.isArray(parsed)) return [];
    return parsed.filter((item): item is string => typeof item === "string");
  } catch (error) { // allow-discard: default order applies; reported
    console.error("column group order is not valid JSON:", raw, error);
    return [];
  }
}

function parsePresets(raw: string): Record<string, StoredColumnPreset> {
  try {
    return storedPresets(JSON.parse(raw));
  } catch (error) { // allow-discard: settings open without them; reported
    console.error("column presets are not valid JSON:", raw, error);
    return {};
  }
}

export { ColumnSettingsHost } from "./host";
export type {
  ColumnAdapter,
  ColumnSettingsHandle,
  ColumnSettingsOptions,
  ColumnStateItem,
} from "./types";
export { createAgGridColumnAdapter } from "./ag-grid-adapter";
export { createDomTableColumnAdapter } from "./dom-table-adapter";

export function createColumnSettings(
  gridId: string,
  adapter: ColumnAdapter,
  options?: ColumnSettingsOptions
): ColumnSettingsHandle {
  return new ColumnSettingsHost(gridId, adapter, options);
}

export function initSimpleTableColumnSettings(
  wrapper: Element
): ColumnSettingsHost | null {
  if (!(wrapper instanceof HTMLElement)) return null;
  const shell = wrapper as ColumnSettingsWrapper;
  if (shell.dataset.cmColSettingsBound) return shell._colSettings ?? null;
  if (shell.dataset.cmColumnSettings !== "1") return null;
  const table = shell.querySelector("[data-cm-table]");
  if (!(table instanceof HTMLTableElement)) return null;

  let columnsMeta: ColumnMetaInput[] = [];
  let groupsOrder: string[] = [];
  let presets: Record<string, StoredColumnPreset> = {};
  columnsMeta = parseColumnsMeta(shell.dataset.cmColumns || "[]");
  groupsOrder = parseStringArray(shell.dataset.cmGroupsOrder || "[]");
  presets = parsePresets(shell.dataset.cmPresets || "{}");

  const adapter = createDomTableColumnAdapter(table, columnsMeta);
  const host = new ColumnSettingsHost(shell.dataset.gridId || "table", adapter, {
    groupsOrder,
    initialPresets: presets,
    preferencesUrl: shell.dataset.cmPreferencesUrl || "",
    pageStateRoot: shell,
  });
  shell.dataset.cmColSettingsBound = "1";
  shell._colSettings = host;
  getColSelectorPanel(host.gridId);
  if (window.GridView?.byId) {
    window.GridView.byId.register(host.gridId, host);
  }
  if (typeof adapter.syncGroupHeaders === "function") adapter.syncGroupHeaders();
  document
    .querySelectorAll('[data-cm-export-sync][data-cm-grid-id="' + cssEscape(host.gridId) + '"]')
    .forEach((link) => {
      if (link instanceof HTMLElement && !link.dataset.cmExportClickBound) {
        link.dataset.cmExportClickBound = "1";
        link.addEventListener("click", () => {
          host.syncExportLinks();
        });
      }
    });
  return host;
}

export function installColumnSettings(gv: Window["GridView"]): void {
  gv.ColumnSettings = ColumnSettingsHost;
  gv.createColumnSettings = createColumnSettings;
  gv.createDomTableColumnAdapter = createDomTableColumnAdapter;
  gv.createAgGridColumnAdapter = createAgGridColumnAdapter;
  gv.initSimpleTableColumnSettings = initSimpleTableColumnSettings;
  document.querySelectorAll('[data-cm-column-settings="1"]').forEach((shell) => {
    if (shell instanceof HTMLElement && !shell.dataset.cmColSettingsBound) {
      initSimpleTableColumnSettings(shell);
    }
  });
}
