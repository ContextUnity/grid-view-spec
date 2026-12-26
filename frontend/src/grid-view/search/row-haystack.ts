/** Build row haystack for toolbar ``q`` — mirrors ``row_haystack_for_search`` (Python). */

import { NumberCell, singleNumber } from "../format";
import type { CellValue, ColumnSearchMeta } from "./column-scope";

/** ``text`` of ``td`` with the number that Python wrote for it, or that ``locale`` of its column reads in it. */
export function cellValue(td: HTMLElement | null, text: string, locale?: string): CellValue {
  const number = td?.dataset.cmSortNum === "1" && td.dataset.cmSortVal ? Number(td.dataset.cmSortVal) : NaN;
  if (Number.isFinite(number)) return new NumberCell(number, text);
  const own = locale ? singleNumber(text, locale) : null;
  return own === null ? text : new NumberCell(own, text);
}

function cellValueFromTd(td: HTMLElement, locale?: string): CellValue {
  const raw = td.dataset.cmExportRaw ?? td.dataset.cmSortVal ?? td.textContent ?? "";
  return cellValue(td, raw.trim(), locale);
}

export function collectRowCellsByKeyFromDom(
  row: Element,
  columns: readonly ColumnSearchMeta[] = []
): Record<string, CellValue> {
  const cells: Record<string, CellValue> = {};
  const locales = new Map(columns.map((column) => [column.key, column.locale]));
  row.querySelectorAll<HTMLElement>("td[data-cm-col-key]").forEach((el) => {
    const key = el.dataset.cmColKey;
    if (!key || el.classList.contains("cm-col-hidden")) return;
    const value = cellValueFromTd(el, locales.get(key));
    if (value !== "") cells[key] = value;
  });
  return cells;
}

export function collectRowCellValuesFromDom(row: Element): CellValue[] {
  const byKey = collectRowCellsByKeyFromDom(row);
  const parts = Object.values(byKey);
  if (!parts.length) {
    row.querySelectorAll("td").forEach((td) => {
      const text = (td.textContent ?? "").trim();
      if (text) parts.push(text);
    });
  }
  return parts;
}

export function collectSearchColumnsFromTable(table: Element): ColumnSearchMeta[] {
  const cols: ColumnSearchMeta[] = [];
  const seen = new Set<string>();
  table.querySelectorAll<HTMLElement>("thead th[data-cm-col-key]").forEach((el) => {
    const key = el.dataset.cmColKey;
    if (!key || el.classList.contains("cm-col-hidden") || seen.has(key)) return;
    seen.add(key);
    const labelEl = el.querySelector(".cm-th-label");
    const label = (labelEl?.textContent ?? el.textContent ?? "").trim();
    cols.push({ key, label, locale: el.dataset.cmLocale });
  });
  return cols;
}
