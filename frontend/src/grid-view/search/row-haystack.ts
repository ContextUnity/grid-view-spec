/** Build row haystack for toolbar ``q`` — mirrors ``row_haystack_for_search`` (Python). */

import { NumberCell } from "../format";
import type { CellValue, ColumnSearchMeta } from "./column-scope";

/** ``text`` of ``td`` with the number that Python wrote for it: its point is no separator of a locale. */
export function cellValue(td: HTMLElement | null, text: string): CellValue {
  const number = td?.dataset.cmSortNum === "1" && td.dataset.cmSortVal ? Number(td.dataset.cmSortVal) : NaN;
  return Number.isFinite(number) ? new NumberCell(number, text) : text;
}

function cellValueFromTd(td: HTMLElement): CellValue {
  const raw = td.dataset.cmExportRaw ?? td.dataset.cmSortVal ?? td.textContent ?? "";
  return cellValue(td, raw.trim());
}

export function collectRowCellsByKeyFromDom(row: Element): Record<string, CellValue> {
  const cells: Record<string, CellValue> = {};
  row.querySelectorAll<HTMLElement>("td[data-cm-col-key]").forEach((el) => {
    const key = el.dataset.cmColKey;
    if (!key || el.classList.contains("cm-col-hidden")) return;
    const value = cellValueFromTd(el);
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
    cols.push({ key, label });
  });
  return cols;
}
