/** Toolbar search over the rows of a client-side AG Grid, by the matcher of the simple table. */

import { NumberCell, singleNumber } from "../grid-view/format";
import { matchToolbarQuery } from "../grid-view/search/filter-engine";
import type { CellValue, ColumnSearchMeta } from "../grid-view/search/column-scope";
import { isRecord } from "../grid-view/dom-guards";

interface SearchColDef {
  field?: string;
  headerName?: string;
  searchable?: boolean;
  searchLocale?: string;
  extra?: { display_key?: unknown; [key: string]: unknown };
}

export interface SearchGridApi {
  getColumns: () => {
    getColId: () => string;
    getColDef: () => SearchColDef;
    isVisible: () => boolean;
  }[] | null;
  getValue: (colKey: string, node: SearchRowNode) => unknown;
}

export interface SearchRowNode {
  data?: unknown;
}

function itemText(item: unknown, def: SearchColDef): string {
  const shown = isRecord(item) ? item[String(def.extra?.display_key ?? "name")] : item;
  return String(shown ?? "").trim();
}

/** The cell as the simple table reads it: the shown text, and its number when it has one. */
function cellOf(value: unknown, data: unknown, def: SearchColDef): CellValue {
  const items = Array.isArray(value) ? value : [value];
  const text = items.map((item) => itemText(item, def)).filter(Boolean).join(", ");
  const own = def.field && isRecord(data) ? data[`${def.field}__sort_val`] : undefined;
  const order = own === null || own === undefined || own === "" ? value : own;
  if (typeof order === "number") return new NumberCell(order, text);
  const read = def.searchLocale ? singleNumber(text, def.searchLocale) : null;
  return read === null ? text : new NumberCell(read, text);
}

/** Whether the visible, searchable columns of one row meet ``query``. */
export function rowMatchesSearch(api: SearchGridApi, node: SearchRowNode, query: string): boolean {
  const visible = (api.getColumns() ?? []).filter((column) => column.isVisible());
  const searchable = visible.filter((column) => column.getColDef().searchable !== false);
  const columns: ColumnSearchMeta[] = [];
  const cellsByKey: Record<string, CellValue> = {};
  (searchable.length ? searchable : visible).forEach((column) => {
    const key = column.getColId();
    const def = column.getColDef();
    columns.push({ key, label: def.headerName ?? "", locale: def.searchLocale });
    const cell = cellOf(api.getValue(key, node), node.data, def);
    if (cell !== "") cellsByKey[key] = cell;
  });
  const cells = Object.values(cellsByKey);
  return matchToolbarQuery(cells.join(" "), query, { cells, cellsByKey, columns });
}

export interface SearchGridOptions {
  rowModelType?: string;
  quickFilterMatcher?: unknown;
  isExternalFilterPresent?: (params: { api: SearchGridApi }) => boolean;
  doesExternalFilterPass?: (node: SearchRowNode) => boolean;
}

/**
 * Let ``rowMatchesSearch`` decide the quick filter of a client-side grid. The quick filter text
 * still starts each new filtering; a grid with a matcher or an external filter of its own keeps it.
 */
export function installToolbarSearch(options: SearchGridOptions, searchText: () => string): void {
  if (options.rowModelType === "infinite" || options.quickFilterMatcher || options.isExternalFilterPresent) return;
  let api: SearchGridApi | undefined;
  options.quickFilterMatcher = () => true;
  options.isExternalFilterPresent = (params) => {
    api = params.api;
    return searchText().trim() !== "";
  };
  options.doesExternalFilterPass = (node) => !api || rowMatchesSearch(api, node, searchText());
}
