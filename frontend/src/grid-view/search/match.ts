/** Column filter + smart search matching (mirror of grid_view_spec.search). */

import { NumberCell, numbersInText } from "../format";
import type { CellValue, ColumnSearchMeta } from "./column-scope";
import { cellsForScope, parseScopedTerm } from "./column-scope";
import { SearchProfile, defaultSearchProfile, isCommitReadyForProfile, termForProfile } from "./contract";
import { tokenizeSmartQuery } from "./smart-query";
import {
  isNumericExpression,
  numericExprMatchesValue,
  matchColumnExpression,
  matchQueryTerm,
  termIsExpression,
} from "./term-match";

export {
  hasSmartSyntax,
  matchColumnExpression,
  matchQueryTerm,
  termIsExpression,
} from "./term-match";

function isNumber(cell: unknown): cell is number | NumberCell {
  return typeof cell === "number" || cell instanceof NumberCell;
}

type SmartAndTerm = ReturnType<typeof tokenizeSmartQuery>[number][number];

/** One number of the cell satisfies every expression. */
function cellMatchesNumericTerms(cell: CellValue, terms: string[]): boolean {
  return numbersInText(cell).some((value) =>
    terms.every((term) => numericExprMatchesValue(value, term))
  );
}

/** Inner term, the cells it searches, and whether a `label:` chose them. */
function scopedCellsForTerm(
  item: SmartAndTerm,
  cells: CellValue[],
  cellsByKey: Readonly<Record<string, CellValue>> | undefined,
  columns: readonly ColumnSearchMeta[] | undefined
): { inner: string; scopedCells: CellValue[]; hasScope: boolean } {
  const everyCell = { inner: item.term, scopedCells: cells, hasScope: false };
  if (item.quoted || !cellsByKey || !columns?.length) return everyCell;
  const { scope, inner } = parseScopedTerm(item.term, columns);
  if (!scope) return everyCell;
  return { inner, scopedCells: cellsForScope(scope, cellsByKey, columns, cells), hasScope: true };
}

/** An expression reads each cell on its own; plain text reads the joined cells. */
function matchTermInCells(cells: CellValue[], term: string, quoted: boolean): boolean {
  if (!quoted) {
    if (term.length > 1 && term.startsWith("!")) {
      return !matchTermInCells(cells, term.slice(1).trim(), false);
    }
    if (termIsExpression(term)) return cells.some((cell) => matchColumnExpression(cell, term));
  }
  return matchQueryTerm(cells.join(" "), term, { quoted });
}

/** AND one group; its unscoped comparisons must hold for one number of one cell. Null asks for nothing. */
function matchSmartGroup(
  andTerms: SmartAndTerm[],
  cells: CellValue[],
  cellsByKey?: Readonly<Record<string, CellValue>>,
  columns?: readonly ColumnSearchMeta[],
  profile: SearchProfile = defaultSearchProfile()
): boolean | null {
  const sameCell: string[] = [];
  let asks = false;
  for (const item of andTerms) {
    const { inner: typed, scopedCells, hasScope } = scopedCellsForTerm(item, cells, cellsByKey, columns);
    const inner = termForProfile(typed, item.quoted, profile);
    // An empty phrase or a pattern without text, such as `%%`, is no condition.
    if (!inner.trim() || (!item.quoted && /^!*%{1,2}$/.test(inner))) continue;
    asks = true;
    if (!hasScope && !item.quoted && !item.exclude && isNumericExpression(inner)) {
      sameCell.push(inner);
    } else if (matchTermInCells(scopedCells, inner, item.quoted) === item.exclude) {
      return false;
    }
  }
  if (!asks) return null;
  return !sameCell.length || cells.some((cell) => cellMatchesNumericTerms(cell, sameCell));
}

export interface SmartHaystackOptions {
  cells?: readonly CellValue[];
  cellsByKey?: Readonly<Record<string, CellValue>>;
  columns?: readonly ColumnSearchMeta[];
  profile?: SearchProfile;
}

export function matchSmartHaystackClient(
  haystack: unknown,
  query: unknown,
  options?: SmartHaystackOptions
): boolean {
  const raw = String(query ?? "").trim();
  if (!raw) return true;
  const hay = String(haystack ?? "");
  const cells = options?.cells ? [...options.cells] : [isNumber(haystack) ? haystack : hay];
  const groups = tokenizeSmartQuery(raw);
  if (!groups.length) return matchQueryTerm(hay, raw);

  const answers = groups
    .map((terms) => matchSmartGroup(terms, cells, options?.cellsByKey, options?.columns, options?.profile))
    .filter((answer) => answer !== null);
  return !answers.length || answers.includes(true);
}

export function matchColumnFilter(
  cellText: unknown,
  query: unknown,
  options?: SmartHaystackOptions
): boolean {
  const q = String(query ?? "").trim();
  if (!q) return true;
  const profile = options?.profile ?? defaultSearchProfile();
  // An unfinished query, or one that does not fit the column, hides no row.
  if (!isCommitReadyForProfile(q, profile, { columns: options?.columns })) return true;
  const cell = isNumber(cellText) ? cellText : String(cellText ?? "").trim();
  return matchSmartHaystackClient(cell, q, options);
}
