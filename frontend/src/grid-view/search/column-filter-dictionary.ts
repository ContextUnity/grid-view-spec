import { cssEscape } from "../dom-utils";
import { isEmptyCellValue, readDatasetTokens } from "./filter-engine";

export type ColumnFilterDictionary = {
  values: string[];
  hasEmpty: boolean;
  emptyCount: number;
  /** Facet counts per value in the currently filtered table (server dictionary). */
  counts?: Record<string, number>;
};

/** Collect distinct filter values from rendered SimpleTable rows. */
export function scanTableColumnValues(
  table: Element,
  colKey: string,
  match: "exact" | "any_token"
): ColumnFilterDictionary {
  const esc =
    cssEscape(colKey);
  const values = new Set<string>();
  let hasEmpty = false;
  let emptyCount = 0;
  table.querySelectorAll<HTMLElement>('td[data-cm-col-key="' + esc + '"]').forEach((el) => {
    if (el.dataset.cmFilterEmpty === "1") {
      hasEmpty = true;
      emptyCount += 1;
      return;
    }
    const tokens = match === "any_token" ? readDatasetTokens(el) : null;
    if (tokens) {
      const filled = tokens.filter((t) => !isEmptyCellValue(t));
      if (!filled.length) {
        hasEmpty = true;
        emptyCount += 1;
      }
      filled.forEach((t) => values.add(t));
      return;
    }
    const sortVal = (el.dataset.cmSortVal || "").trim();
    const exportRaw = (el.dataset.cmExportRaw || "").trim();
    const text = (sortVal || exportRaw || el.textContent || "").trim();
    if (isEmptyCellValue(text)) {
      hasEmpty = true;
      emptyCount += 1;
    } else values.add(text);
  });
  return {
    values: Array.from(values)
      .filter((v) => !isEmptyCellValue(v))
      .sort((a, b) => a.localeCompare(b, undefined, { numeric: true })),
    hasEmpty,
    emptyCount,
  };
}
