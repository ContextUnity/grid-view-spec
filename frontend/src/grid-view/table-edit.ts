import { postJson } from "../page-state/page-state";
import { isRecord } from "./dom-guards";
import { t } from "./i18n";
import { getGlobal } from "./dom-utils";
import { invokeCommitOutcome } from "./registry-api";
import type { GridCommitOutcome, GridEditChange, GridEditValue } from "./registry-api";
import { notify } from "../runtime/notifications";

export type EditColumnConfig = {
  id: string;
  field: string;
  editor?: string;
  displayField?: string;
  emptyLabel?: string;
  options?: Array<{ value: string | number; label: string }>;
  attrs?: Record<string, string>;
};

export type TableEditConfig = {
  mode?: string;
  confirm?: boolean;
  commitEndpoint?: string;
  commitCallback?: string;
  columns?: EditColumnConfig[];
};

export type CommitResult = {
  ok: boolean;
  row?: Record<string, unknown>;
};

type EditInput = HTMLSelectElement | HTMLInputElement;

const CELL = "[data-cm-cell-edit]";
const INPUT = "[data-cm-inline-edit]";
const VIEW = ".cm-cell-edit-view";
const WRAP = ".cm-cell-edit-input-wrap";

function outcomeToResult(outcome: GridCommitOutcome | unknown): CommitResult & { message?: string } {
  if (outcome === false) return { ok: false };
  if (!isRecord(outcome)) return { ok: true };
  const text = typeof outcome.message === "string" ? outcome.message : undefined;
  if (outcome.ok === false || outcome.status === "error") return { ok: false, message: text };
  return { ok: true, row: isRecord(outcome.row) ? outcome.row : undefined };
}

async function postCommitEndpoint(
  endpoint: string,
  rowId: string,
  changes: GridEditChange[]
): Promise<CommitResult & { message?: string }> {
  // Without a row id `{id}` names no row, and `/{id}//host` would even leave the site.
  if (!rowId && endpoint.includes("{id}")) return { ok: false };
  const values: Record<string, GridEditValue> = {};
  const oldValues: Record<string, GridEditValue> = {};
  changes.forEach((change) => {
    values[change.field] = change.newValue;
    oldValues[change.field] = change.oldValue;
  });
  // Changed fields are also sent at the top level for hosts that read `{field: value}`.
  const res = await postJson(endpoint.replace(/\{id\}/g, encodeURIComponent(rowId)), {
    ...values,
    row_id: rowId,
    values,
    old_values: oldValues,
  });
  // Only the endpoint's own answer stores the row: a followed redirect (an expired session
  // sent to the login page) or a body that is not JSON is a failed commit.
  let accepted = res.ok && !res.redirected;
  const body = await res.text();
  let data: unknown = null;
  if (body) {
    try {
      data = JSON.parse(body);
    } catch (error) { // allow-discard: the commit is reported as failed
      console.warn("commit response is not JSON:", res.status, error);
      accepted = false;
    }
  }
  if (!accepted) {
    const text = isRecord(data) ? data.message ?? data.detail : undefined;
    return { ok: false, message: typeof text === "string" ? text : undefined };
  }
  return outcomeToResult(data);
}

/**
 * Persist the edited columns of one row through the table's commit endpoint or
 * registered callback. Shared by the simple table and the AG Grid backend; a
 * rejected commit is reported here, the caller only restores its own cells.
 */
export async function commitRowChanges(
  config: TableEditConfig,
  gridId: string | undefined,
  rowId: string,
  changes: GridEditChange[]
): Promise<CommitResult> {
  if (!changes.length) return { ok: true };
  try {
    let result: CommitResult & { message?: string } = { ok: false };
    if (config.commitCallback) {
      result = outcomeToResult(
        await invokeCommitOutcome(config.commitCallback, { rowId, gridId, ...changes[0], changes })
      );
    } else if (config.commitEndpoint) {
      result = await postCommitEndpoint(config.commitEndpoint, rowId, changes);
    }
    if (!result.ok) {
      notify({ message: result.message || t("table.save_error", "Failed to save changes"), tone: "error" });
    }
    return { ok: result.ok, row: result.row };
  } catch (error) { // allow-discard: the user is notified; reported
    console.error("cell commit failed:", rowId, error);
    notify({ message: t("table.network_error", "Network error"), tone: "error" });
    return { ok: false };
  }
}

const DECIMAL = /^[+-]?(\d+(\.\d*)?|\.\d+)(e[+-]?\d+)?$/i;
const ISO_DATE = /^\d{4}-\d{2}-\d{2}$/;

/** Whether the page language writes "1,5"; "1,500" is ambiguous elsewhere. */
function usesDecimalComma(): boolean {
  try {
    const format = new Intl.NumberFormat(document.documentElement.lang || undefined);
    return format.formatToParts(1.5).some((part) => part.type === "decimal" && part.value === ",");
  } catch { // allow-discard: an invalid `lang` reads as a decimal point
    return false;
  }
}

/** The number with a decimal point, where the page language also writes it with a comma. */
function withPoint(text: string): string {
  return usesDecimalComma() ? text.replace(",", ".") : text;
}

/** What both table kinds show and edit as a ticked checkbox. */
export function isTicked(value: unknown): boolean {
  return Boolean(value) && !["0", "false"].includes(String(value).toLowerCase());
}

/** Below this a double keeps fewer digits, and then none. */
const SMALLEST_EXACT = 2.2250738585072014e-308;

/** The number the text stands for, or `null` when it is not one or a number cannot hold it. */
export function editNumber(text: string): number | null {
  const plain = withPoint(text);
  if (!DECIMAL.test(plain)) return null;
  const digits = plain.split(/e/i)[0].replace(/[+.-]/g, "").replace(/^0+|0+$/g, "");
  const value = Number(plain);
  // More than 15 significant digits would be rounded, and a tiny number zeroed, without a word.
  if (digits.length > 15 || !Number.isFinite(value)) return null;
  return digits && Math.abs(value) < SMALLEST_EXACT ? null : value;
}

function isWithin<T extends number | string>(value: T, min: T | undefined, max: T | undefined): boolean {
  return (min === undefined || !(value < min)) && (max === undefined || !(value > max));
}

/** A value the editor type can hold, inside its `min` and `max`. */
function fitsType(attrs: Record<string, string>, text: string, editor: string | undefined): boolean {
  if (editor === "date") return ISO_DATE.test(text) && isWithin(text, attrs.min, attrs.max); // ISO dates order as text
  if (editor !== "number") return true;
  const number = editNumber(text);
  const limit = (raw: string | undefined) => (raw === undefined ? undefined : Number(raw));
  return number !== null && isWithin(number, limit(attrs.min), limit(attrs.max));
}

/** Check an entered value against the editor type and its constraint attributes. */
export function editValueIsValid(
  attrs: Record<string, string> = {},
  value: GridEditValue,
  editor?: string
): boolean {
  const text = value == null ? "" : String(value);
  if (text === "") return !("required" in attrs);
  if (!fitsType(attrs, text, editor)) return false;
  if (attrs.minlength !== undefined && text.length < Number(attrs.minlength)) return false;
  if (attrs.maxlength !== undefined && text.length > Number(attrs.maxlength)) return false;
  if (attrs.pattern !== undefined && !new RegExp(`^(?:${attrs.pattern})$`).test(text)) return false;
  return true;
}

function asCheckbox(input: EditInput): HTMLInputElement | null {
  return input instanceof HTMLInputElement && input.type === "checkbox" ? input : null;
}

/** Comparable snapshot of an input, kept in `data-cm-edit-prev`. */
function inputKey(input: EditInput): string {
  const box = asCheckbox(input);
  return box ? (box.checked ? "1" : "") : input.value;
}

function setInputKey(input: EditInput, key: string): void {
  const box = asCheckbox(input);
  if (box) box.checked = key === "1";
  else {
    // A stored value outside the options is listed, so that it shows and any pick is a change.
    if (input instanceof HTMLSelectElement && !Array.from(input.options).some((o) => o.value === key)) {
      input.add(new Option(key, key));
    }
    input.value = key;
  }
  input.setCustomValidity("");
}

function keyToValue(input: EditInput, key: string): GridEditValue {
  if (asCheckbox(input)) return key === "1";
  if (isDecimal(input)) {
    return key === "" ? null : Number(key);
  }
  return key;
}

function isDecimal(input: EditInput): boolean {
  return input.getAttribute("inputmode") === "decimal";
}

function isChanged(input: EditInput): boolean {
  const key = inputKey(input);
  const prev = input.dataset.cmEditPrev ?? "";
  if (key === prev) return false;
  // "1,50" over 1.5 is the same number.
  return !isDecimal(input) || editNumber(key) === null || editNumber(key) !== editNumber(prev);
}

/** Changed, or holding typed text the browser cannot turn into a value (a half-typed date). */
function isEdited(input: EditInput): boolean {
  return isChanged(input) || input.validity.badInput;
}

/**
 * A date input reports a change after each typed part, so a typed date is saved on focus
 * loss. A picked one is saved at once. (`activeElement` cannot tell the two apart.)
 */
function isTypedDate(input: EditInput): boolean {
  return input.type === "date" && input.dataset.cmTyped === "1";
}

/** Client-side sort and export read the cell's raw value from the `<td>`. */
function syncCellData(cell: Element, input: EditInput): void {
  const td = cell.closest<HTMLElement>("td");
  if (!td) return;
  const raw = asCheckbox(input) ? (inputKey(input) ? "True" : "False") : input.value;
  if (td.dataset.cmSortVal !== undefined) td.dataset.cmSortVal = raw;
  if (td.dataset.cmExportRaw !== undefined) td.dataset.cmExportRaw = raw;
  if (isDecimal(input) && raw && Number.isFinite(Number(raw))) td.dataset.cmSortNum = "1";
  else delete td.dataset.cmSortNum;
}

/** Badge columns: the view carries the tone class of the selected option. */
function syncBadgeClass(view: HTMLElement, option: HTMLOptionElement | undefined): void {
  const badgeClass = option?.dataset.cmBadgeClass;
  if (!badgeClass || !view.dataset.cmBadgeClass) return;
  view.classList.remove(view.dataset.cmBadgeClass);
  view.classList.add(badgeClass);
  view.dataset.cmBadgeClass = badgeClass;
}

/** Display value the server returned for a column whose label lives in another field. */
function serverDisplayText(cell: Element, row: Record<string, unknown> | undefined): string {
  const field = cell.getAttribute("data-cm-field") || "";
  const displayField = cell.getAttribute("data-cm-display-field") || field;
  if (displayField === field || !row || row[displayField] == null) return "";
  return String(row[displayField]);
}

function updateCellView(cell: Element, input: EditInput, row?: Record<string, unknown>): void {
  const view = cell.querySelector<HTMLElement>(VIEW);
  syncCellData(cell, input);
  if (!view) return;
  const emptyLabel = cell.getAttribute("data-cm-empty-label") || "—";
  if (input instanceof HTMLSelectElement) {
    const option = input.options[input.selectedIndex];
    syncBadgeClass(view, option);
    const chosen = serverDisplayText(cell, row) || option?.textContent?.trim() || "";
    view.textContent = input.value ? chosen : emptyLabel;
    return;
  }
  const box = asCheckbox(input);
  if (box) {
    view.textContent = box.checked ? "✓" : emptyLabel;
    return;
  }
  view.textContent = serverDisplayText(cell, row) || input.value || emptyLabel;
}

function flashCell(cell: Element): void {
  cell.classList.add("cm-cell-edit--saved");
  setTimeout(() => cell.classList.remove("cm-cell-edit--saved"), 1500);
}

/** Apply a server-returned row to the editable cells of its table row. */
function applySavedRow(rowEl: Element | null, row: Record<string, unknown>, skip: Set<EditInput>): void {
  rowEl?.querySelectorAll(CELL).forEach((cell) => {
    const input = cell.querySelector<EditInput>(INPUT);
    const field = cell.getAttribute("data-cm-field") || "";
    // Keep what the user typed and has not saved yet, and what another commit is saving.
    if (!input || skip.has(input) || input.disabled || isChanged(input) || !(field in row)) return;
    const value = row[field];
    setInputKey(input, asCheckbox(input) ? (isTicked(value) ? "1" : "") : value == null ? "" : String(value));
    input.dataset.cmEditPrev = inputKey(input);
    updateCellView(cell, input, row);
  });
}

/** Validate and commit the changed inputs of one table row as a single commit. */
async function saveRowInputs(shell: HTMLElement, config: TableEditConfig, inputs: EditInput[]): Promise<boolean> {
  // A disabled input is already part of a commit in flight.
  const changed = inputs.filter((input) => !input.disabled && isEdited(input));
  if (!changed.length) return true;
  changed.forEach((input) => {
    input.setCustomValidity("");
    // Saved and shown with a point; refused text stays as typed.
    if (isDecimal(input) && editNumber(input.value) !== null) input.value = withPoint(input.value);
    const column = config.columns?.find(
      (item) => item.id === input.closest<HTMLElement>("td")?.dataset.cmColKey
    );
    if (asCheckbox(input) || !input.validity.valid) return;
    if (!editValueIsValid(column?.attrs, inputKey(input), column?.editor)) {
      input.setCustomValidity(t("table.invalid_value", "Invalid value"));
    }
  });
  const invalid = changed.find((input) => !input.checkValidity());
  if (invalid) {
    invalid.reportValidity();
    return false;
  }
  const rowId = changed[0].getAttribute("data-cm-row-id") || "";
  const changes = changed.map((input) => {
    const field = input.closest(CELL)?.getAttribute("data-cm-field") || "";
    return {
      columnId: input.closest<HTMLElement>("td")?.dataset.cmColKey || field,
      field,
      oldValue: keyToValue(input, input.dataset.cmEditPrev ?? ""),
      newValue: keyToValue(input, inputKey(input)),
    };
  });
  changed.forEach((input) => (input.disabled = true));
  const result = await commitRowChanges(config, shell.getAttribute("data-grid-id") || undefined, rowId, changes);
  changed.forEach((input) => (input.disabled = false));
  if (!result.ok) {
    changed.forEach((input) => setInputKey(input, input.dataset.cmEditPrev ?? ""));
    return false;
  }
  changed.forEach((input) => {
    input.dataset.cmEditPrev = inputKey(input);
    const cell = input.closest(CELL);
    if (!cell) return;
    updateCellView(cell, input, result.row);
    flashCell(cell);
  });
  if (result.row) applySavedRow(changed[0].closest("tr"), result.row, new Set(changed));
  shell.dispatchEvent(
    new CustomEvent("cm:row-saved", { bubbles: true, detail: { rowId, changes, row: result.row } })
  );
  return true;
}

function editInputs(shell: HTMLElement): EditInput[] {
  return Array.from(shell.querySelectorAll<EditInput>(INPUT));
}

function rowInputs(input: EditInput): EditInput[] {
  const row = input.closest("tr");
  return row ? Array.from(row.querySelectorAll<EditInput>(INPUT)) : [input];
}

/**
 * Explicit Edit/Done lifecycle. A row is committed as one unit when focus
 * leaves it or on Done; a row with a single editor commits on change.
 */
function ensureHeaderControls(shell: HTMLElement, config: TableEditConfig): void {
  if (shell.querySelector(".cm-table-edit-tools")) return;
  const tools = document.createElement("div");
  tools.className = "cm-table-edit-tools cm-table-edit-toolbar";
  tools.innerHTML =
    '<button type="button" class="cm-table-edit-toggle" ' +
    'title="Edit" aria-label="Edit">Edit</button>' +
    '<button type="button" class="cm-table-edit-done" hidden ' +
    'title="Done" aria-label="Done">Done</button>';
  shell.prepend(tools);
  const gv = getGlobal().GridView;
  if (gv && typeof gv.initButtonEllipsisTips === "function") {
    gv.initButtonEllipsisTips(tools);
  }
  const toggle = tools.querySelector<HTMLButtonElement>(".cm-table-edit-toggle");
  const done = tools.querySelector<HTMLButtonElement>(".cm-table-edit-done");
  const layout = shell.closest(".cm-page-table-layout, .cm-dashboard-page") || shell;
  shell.addEventListener("change", (e) => {
    const input = e.target;
    if (!(input instanceof HTMLSelectElement || input instanceof HTMLInputElement)) return;
    if (isTypedDate(input)) return;
    if (input.matches(INPUT) && rowInputs(input).length === 1) void saveRowInputs(shell, config, [input]);
  });
  shell.addEventListener("focusout", (e) => {
    const input = e.target;
    if (!(input instanceof HTMLSelectElement || input instanceof HTMLInputElement)) return;
    if (!input.matches(INPUT)) return;
    const row = input.closest("tr");
    // Decide after focus has settled: `relatedTarget` is not reliable across browsers.
    setTimeout(() => {
      if (row && row.contains(document.activeElement)) return;
      void saveRowInputs(shell, config, rowInputs(input));
    }, 0);
  });
  toggle?.addEventListener("click", (e) => {
    e.stopPropagation();
    layout.classList.add("cm-table--row-edit");
    shell.setAttribute("data-cm-inline-edit-active", "");
    toggle.hidden = true;
    if (done) done.hidden = false;
  });
  done?.addEventListener("click", (e) => {
    e.stopPropagation();
    // Keyed by the row element: rows without an id stay separate commits.
    const byRow = new Map<Element | null, EditInput[]>();
    editInputs(shell).filter(isEdited).forEach((input) => {
      const row = input.closest("tr");
      byRow.set(row, [...(byRow.get(row) ?? []), input]);
    });
    done.disabled = true;
    void Promise.all(Array.from(byRow.values(), (inputs) => saveRowInputs(shell, config, inputs))).then(() => {
      done.disabled = false;
      // An invalid value keeps its row open so the user can correct it.
      if (editInputs(shell).some((input) => !input.checkValidity())) return;
      layout.classList.remove("cm-table--row-edit");
      shell.removeAttribute("data-cm-inline-edit-active");
      done.hidden = true;
      if (toggle) toggle.hidden = false;
    });
  });
}

function setCellActive(cell: Element, active: boolean): void {
  cell.classList.toggle("cm-cell-edit--active", active);
  const wrap = cell.querySelector<HTMLElement>(WRAP);
  if (wrap) wrap.hidden = !active;
}

/** Click-to-edit: one cell opens at a time and commits when its value changes. */
function bindClickToEdit(shell: HTMLElement, config: TableEditConfig): void {
  shell.setAttribute("data-cm-edit-click", "");
  const save = (input: EditInput) => {
    void saveRowInputs(shell, config, [input]).then((saved) => {
      const cell = input.closest(CELL);
      if (cell && saved && input.checkValidity()) setCellActive(cell, false);
    });
  };
  // Capture phase: content of the cell may stop the click.
  shell.addEventListener(
    "click",
    (e) => {
      const target = e.target instanceof Element ? e.target : null;
      const cell = target?.closest(CELL);
      if (!cell || cell.classList.contains("cm-cell-edit--active")) return;
      setCellActive(cell, true);
      cell.querySelector<EditInput>(INPUT)?.focus();
    },
    true
  );
  shell.addEventListener("change", (e) => {
    const input = e.target;
    if (!(input instanceof HTMLSelectElement || input instanceof HTMLInputElement)) return;
    if (input.matches(INPUT) && !isTypedDate(input)) save(input);
  });
  shell.addEventListener("focusout", (e) => {
    const input = e.target;
    if (!(input instanceof HTMLSelectElement || input instanceof HTMLInputElement)) return;
    const cell = input.closest(CELL);
    if (!cell || !input.matches(INPUT)) return;
    if (!isEdited(input)) setCellActive(cell, false);
    else if (input.type === "date" && !input.disabled) save(input);
  });
  shell.addEventListener("keydown", (e) => {
    const input = e.target;
    if (e.key !== "Escape") return;
    if (!(input instanceof HTMLSelectElement || input instanceof HTMLInputElement)) return;
    const cell = input.closest(CELL);
    if (!cell || !input.matches(INPUT)) return;
    setInputKey(input, input.dataset.cmEditPrev ?? "");
    setCellActive(cell, false);
  });
}

export function initTableEdit(scope: Document | Element = document): void {
  scope.querySelectorAll<HTMLElement>("[data-cm-table-edit]").forEach((shell) => {
    let config: TableEditConfig;
    try {
      config = JSON.parse(shell.getAttribute("data-cm-table-edit") || "{}") as TableEditConfig;
    } catch (error) { // allow-discard: editing stays off for this table; reported
      console.error("table edit config is not valid JSON:", shell, error);
      return;
    }
    if (!config.columns?.length) return;
    // Rows can be re-rendered (HTMX swaps): snapshot every input that has none yet.
    editInputs(shell).forEach((input) => {
      // A number input drops characters it dislikes ("1,5" becomes 15), and `maxlength`
      // cuts pasted text: keep what was typed and refuse it on save instead.
      if (input.type === "number") {
        input.setAttribute("type", "text");
        input.setAttribute("inputmode", "decimal");
      }
      input.removeAttribute("maxlength");
      if (input.dataset.cmEditPrev === undefined) input.dataset.cmEditPrev = inputKey(input);
    });
    if (shell.dataset.cmTableEditBound) return;
    shell.dataset.cmTableEditBound = "1";
    shell.addEventListener("keydown", (e) => {
      const input = e.target;
      if (!(input instanceof HTMLInputElement) || input.type !== "date") return;
      if (e.key === "Enter") input.blur();
      else if (e.key !== "Tab" && e.key !== "Escape") input.dataset.cmTyped = "1";
    });
    shell.addEventListener("pointerdown", (e) => {
      if (e.target instanceof HTMLInputElement) delete e.target.dataset.cmTyped;
    });
    if (config.confirm && config.mode === "row") ensureHeaderControls(shell, config);
    else bindClickToEdit(shell, config);
  });
}
