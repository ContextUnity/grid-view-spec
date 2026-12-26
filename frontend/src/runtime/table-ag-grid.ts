/** AG-Grid boot from JSON config nodes in the page. */
import type { ColumnState, GridApi } from "ag-grid-community";
import { escapeHtml } from "../grid-view/escape-html";
import { getGlobal, updateRecordCounters } from "../grid-view/dom-utils";
import { isRecord } from "../grid-view/dom-guards";
import { t } from "../grid-view/i18n";
import { getRegisteredRenderer } from "../grid-view/registry-api";
import type { GridEditChange, GridEditValue } from "../grid-view/registry-api";
import { commitRowChanges, editNumber, editValueIsValid, isTicked } from "../grid-view/table-edit";
import type { EditColumnConfig, TableEditConfig } from "../grid-view/table-edit";
import { notify } from "./notifications";
import { ensureAgGridAssetsLoaded } from "./asset-loader";
import type { ColumnStateItem, StoredColumnPreset } from "../column-settings/types";

type DynamicColumnGridApi = Partial<Pick<GridApi, "destroy" | "getColumnState" | "applyColumnState">> & { setGridOption?: (key: string, value: unknown) => void };

interface AgGridHostHandle {
  gridApi?: DynamicColumnGridApi | null;
  gridOptions?: Record<string, unknown>;
  savedColPresets?: Record<string, StoredColumnPreset>;
  savedQuickSearches?: unknown[];
  initGrid?: () => void;
  reloadData?: () => void;
}

interface SpecGridState {
  generation: number;
  filterGeneration: number;
  config: AgGridSpecConfig;
  pollTimer?: number;
  pollTimeout?: number;
}

/** One document listener per grid; state is replaced before async work starts. */
const specGridStates = new Map<string, SpecGridState>();
const specFilterListeners = new Set<string>();

function collectColumnIds(columns: Record<string, unknown>[], ids = new Set<string>()): Set<string> {
  for (const column of columns) {
    const id = column.colId || column.field;
    if (Array.isArray(column.children)) collectColumnIds(column.children.filter(isRecord), ids);
    else if (typeof id === "string" && id) ids.add(id);
  }
  return ids;
}

function setColumnDefsPreservingState(
  gridApi: NonNullable<AgGridHostHandle["gridApi"]>,
  columnDefs: Record<string, unknown>[],
): void {
  if (!gridApi.setGridOption) return;
  let columnState: ColumnState[] = [];
  try {
    columnState = gridApi.getColumnState?.() ?? [];
  } catch (error) { // allow-discard: definitions are refreshed even without prior column state; logged
    console.warn("[GridView.AgGrid] Column state unavailable; refreshing definitions anyway:", error);
  }
  gridApi.setGridOption("columnDefs", columnDefs);
  if (!gridApi.applyColumnState) return;
  const columnIds = [...collectColumnIds(columnDefs)];
  const retainedState = columnState.filter(({ colId }) => columnIds.includes(colId));
  const retainedIds = new Set(retainedState.map(({ colId }) => colId));
  const newColumnIds = columnIds.filter((colId) => !retainedIds.has(colId));
  for (const colId of newColumnIds) {
    const nextId = columnIds.slice(columnIds.indexOf(colId) + 1).find((id) => retainedIds.has(id));
    const index = nextId ? retainedState.findIndex(({ colId }) => colId === nextId) : -1;
    retainedState.splice(index < 0 ? retainedState.length : index, 0, { colId });
  }
  if (retainedState.length) gridApi.applyColumnState({ state: retainedState, applyOrder: true });
}

function isColumnStateItem(value: unknown): value is ColumnStateItem {
  if (!isRecord(value) || typeof value.colId !== "string" || typeof value.hide !== "boolean") {
    return false;
  }
  if (value.pinned !== null && typeof value.pinned !== "string") return false;
  return (
    value.width === undefined ||
    value.width === null ||
    typeof value.width === "string" ||
    typeof value.width === "number"
  );
}

function isColumnState(value: unknown): value is ColumnStateItem[] {
  return Array.isArray(value) && value.every(isColumnStateItem);
}

function isStoredColumnPreset(value: unknown): value is StoredColumnPreset {
  if (isColumnState(value)) return true;
  return (
    isRecord(value) &&
    isColumnState(value.columns) &&
    (value.pageState === undefined || isRecord(value.pageState))
  );
}

function resolvePresets(
  fromConfig: Record<string, unknown> | undefined,
): Record<string, StoredColumnPreset> {
  if (!fromConfig) return {};
  const presets: Record<string, StoredColumnPreset> = {};
  Object.entries(fromConfig).forEach(([name, preset]) => {
    if (isStoredColumnPreset(preset)) presets[name] = preset;
  });
  return presets;
}

function resolveSearches(fromConfig: string[] | undefined): string[] {
  if (fromConfig) return fromConfig;
  return [];
}

// ---- Spec-driven AG-Grid boot (new grid_view_spec scheme) ----

interface AgGridSpecColumn {
  editor?: EditColumnConfig;
  id: string;
  field?: string;
  label: string;
  hidden?: boolean;
  type?: string;
  renderer?: string;
  dateTimeFormatter?: unknown;
  currencyFormatter?: {
    currency: string;
    locale: string;
    precision: number;
    showSymbol: boolean;
    emptyValue?: string;
    strict?: boolean;
  } | null;
  editable?: boolean;
  width?: string;
  minWidth?: string;
  agFilter?: string;
  /** Set-filter option labels keyed by raw value. */
  filterLabels?: Record<string, string>;
  sortable?: boolean;
  pinned?: string;
  menuGroup?: string;
  checkboxSelection?: boolean;
  headerCheckboxSelection?: boolean;
  dndSource?: boolean;
  rowDrag?: boolean;
  extra?: Record<string, unknown>;
}

interface AgGridColumnSourceConfig {
  endpoint: string;
  method?: string;
  dependsOn?: string[];
  params?: Record<string, unknown>;
  anchor?: string;
}

interface AgGridSpecConfig {
  edit?: TableEditConfig;
  gridId?: string;
  containerId?: string;
  datasourceUrl?: string;
  /** Rows of the spec; absent with a datasource. */
  rows?: Record<string, unknown>[];
  dictionaryUrl?: string;
  groupsOrder?: string[];
  columns?: AgGridSpecColumn[];
  columnsVar?: string;
  columnSource?: AgGridColumnSourceConfig;
  presets?: Record<string, unknown>;
  searches?: string[];
  syncUrlState?: boolean;
  urlPageStateKeys?: string[];
  filtersSelector?: string;
  rowCountSelector?: string;
  xlsxExportSelector?: string;
  cacheBlockSize?: number;
  rowSelection?: string;
  rowClickSelection?: "toggle";
  rowDragEntireRow?: boolean;
  rowDragMultiRow?: boolean;
  fitColumns?: boolean;
  rowHeight?: number;
}

function resolveAgColumnFilter(col: AgGridSpecColumn): boolean | string {
  if (col.agFilter === "none") return false;
  if (col.agFilter === "smart") return "customSetFilter";
  // Default: the smart expression filter (parity with the server simple table).
  return "customExprFilter";
}

function exprColumnFilterKind(col: AgGridSpecColumn): "numeric" | "text" {
  return col.type === "number" || col.type === "currency" ? "numeric" : "text";
}

function resolveRendererId(col: AgGridSpecColumn): string {
  if (col.renderer) return col.renderer;
  if (
    col.dateTimeFormatter !== undefined &&
    col.dateTimeFormatter !== null &&
    (col.type === "date" || col.type === "datetime")
  ) return "dateTimeRenderer";
  if (col.type === "currency") return "money";
  return "";
}

function wrapRegisteredRenderer(rendererId: string): (params: unknown) => string | HTMLElement {
  return (params: unknown) => {
    const regFn = getRegisteredRenderer(rendererId);
    if (!regFn) {
      const value =
        typeof params === "object" && params !== null && "value" in params
          ? params.value
          : params;
      if (value === undefined || value === null || typeof value === "object") return "";
      return escapeHtml(value); // AG Grid inserts a renderer's string as HTML
    }
    return regFn(params as Record<string, unknown>);
  };
}

const AG_CELL_EDITORS: Record<string, string> = {
  text: "agTextCellEditor",
  number: "agTextCellEditor", // AG's number editor turns refused input into an empty value
  select: "agSelectCellEditor",
  checkbox: "agCheckboxCellEditor",
};

/** Value of a date the browser cannot read, so the save is refused instead of clearing the cell. */
const UNREADABLE_DATE = "invalid date";

/** AG Grid's cell editor contract; the grid calls these methods. */
interface AgCellEditor {
  init(params: { value?: unknown; cellStartedEdit?: boolean; min?: string; max?: string }): void;
  getGui(): HTMLElement;
  afterGuiAttached(): void;
  focusIn(): void;
  getValue(): unknown;
}

/** A native date input that reports half-typed input; AG's date editor reports it as empty. */
class DateCellEditor implements AgCellEditor {
  private readonly input = document.createElement("input");
  private original: unknown;
  private shown = "";
  private focus = false;

  init(params: { value?: unknown; cellStartedEdit?: boolean; min?: string; max?: string }): void {
    this.original = params.value;
    this.focus = params.cellStartedEdit === true;
    this.input.type = "date";
    this.input.className = "ag-input-field-input ag-text-field-input";
    if (params.min !== undefined) this.input.min = params.min;
    if (params.max !== undefined) this.input.max = params.max;
    this.input.value = String(params.value ?? "").slice(0, 10);
    this.shown = this.input.value;
  }

  getGui(): HTMLElement {
    return this.input;
  }

  afterGuiAttached(): void {
    if (this.focus) this.input.focus();
  }

  focusIn(): void {
    this.input.focus();
  }

  getValue(): unknown {
    if (this.input.validity.badInput) return UNREADABLE_DATE;
    return this.input.value === this.shown ? this.original : this.input.value;
  }
}

/** Write where AG Grid reads: a dot in `field` leads into a nested object. */
function writeField(data: Record<string, unknown>, field: string, value: unknown): boolean {
  const keys = field.split(".");
  const last = keys.pop() ?? field;
  let target = data;
  for (const key of keys) {
    const next = target[key];
    if (!isRecord(next)) return false;
    target = next;
  }
  target[last] = value;
  return true;
}

/** Map a spec column editor onto AG Grid's built-in cell editors. */
function applyEditor(def: Record<string, unknown>, editor: EditColumnConfig): void {
  // A cell (in `row` mode the row) stays closed while its save is in flight.
  def.editable = (p: { node?: AgEditNode; column?: { getColId?: () => string } }) => {
    const save = p.node?.saving;
    return !save?.cells.size || (!save.wholeRow && !save.cells.has(p.column?.getColId?.() || ""));
  };
  def.cellEditor =
    editor.editor === "date" ? DateCellEditor : AG_CELL_EDITORS[editor.editor || "text"] || AG_CELL_EDITORS.text;
  const attrs = editor.attrs || {};
  if (editor.editor === "select") {
    const options = editor.options || [];
    const values: unknown[] = options.map((option) => option.value);
    // AG selects the first option when the value is not listed, and saves it: list the value.
    def.cellEditorParams = (p: { value?: unknown }) => ({
      values: values.includes(p.value) ? values : [p.value, ...values],
    });
    // Labels the cell and the editor list; a value that is not an option shows as it is.
    const labels = new Map(options.map((option) => [String(option.value), option.label]));
    def.cellDataType = false;
    def.valueFormatter = (p: { value?: unknown }) =>
      p.value == null ? "" : labels.get(String(p.value)) ?? String(p.value);
  }
  if (editor.editor === "checkbox") {
    def.cellDataType = false;
    // The editor knows only true and false: open it with the cell's reading of the stored
    // value, and write only when that reading changed, so 1, 0 or null stay as they are.
    def.cellEditorParams = (p: { value?: unknown }) => ({ value: isTicked(p.value) });
    def.valueSetter = (p: { data: Record<string, unknown>; oldValue?: unknown; newValue?: unknown }) => {
      if (isTicked(p.newValue) === isTicked(p.oldValue)) return false;
      return writeField(p.data, String(def.field), p.newValue);
    };
    // Same reading as the simple table: a tick, or the empty label.
    if (!def.cellRenderer) {
      def.valueFormatter = (p: { value?: unknown }) => (isTicked(p.value) ? "✓" : editor.emptyLabel || "—");
    }
  }
  // No min, max or maxlength on the editor: it would alter the input before it is checked.
  if (editor.editor === "number") {
    def.cellDataType = false;
    def.valueParser = (p: { newValue?: unknown; oldValue?: unknown }) => {
      const text = String(p.newValue ?? "");
      if (text === String(p.oldValue ?? "")) return p.oldValue;
      if (text === "") return null;
      const number = editNumber(text);
      if (number === null) return text;
      // "1,50" over 1.5 is the same number: keep the value, so nothing is saved.
      return number === editNumber(String(p.oldValue ?? "")) ? p.oldValue : number;
    };
  }
  if (editor.editor === "date") {
    def.cellDataType = false;
    def.cellEditorParams = { min: attrs.min, max: attrs.max };
  }
}

interface AgEditNode {
  id?: string;
  data?: Record<string, unknown>;
  setData?: (data: Record<string, unknown>) => void;
  setDataValue?: (colId: string, value: unknown, source?: string) => void;
  rowIndex?: number | null;
  /** Columns whose commit is in flight, with their row fields. */
  saving?: { wholeRow: boolean; cells: Map<string, string> };
}

interface AgEditApi {
  getValue: (colId: string, node: AgEditNode) => unknown;
  getEditingCells: () => {
    rowIndex: number;
    column: { getColId: () => string; getColDef: () => { field?: string } };
  }[];
}

interface AgCellValueChangedEvent {
  node?: AgEditNode;
  column?: { getColId?: () => string };
  colDef?: { field?: string };
  oldValue?: unknown;
  newValue?: unknown;
  source?: string;
  api: AgEditApi;
}

interface AgCellEditingEvent {
  api: {
    getCellEditorInstances: (params: { rowNodes: unknown[]; columns: unknown[] }) => { getGui?: () => HTMLElement }[];
  };
  node: unknown;
  column: { getColId: () => string };
}

/** AG names no editor after its column ("Input Editor", or nothing): point each at its header. */
function labelEditor(gridId: string, { api, node, column }: AgCellEditingEvent): void {
  const gui = api.getCellEditorInstances({ rowNodes: [node], columns: [column] })[0]?.getGui?.();
  if (!gui) return;
  const control = gui.matches("input") ? gui : gui.querySelector("input, [role=combobox]");
  const header = gui
    .closest(".ag-root-wrapper")
    ?.querySelector(`.ag-header-cell[col-id="${CSS.escape(column.getColId())}"] .ag-header-cell-text`);
  if (!control || !header) return;
  header.id ||= `cm-edit-label-${gridId}-${column.getColId()}`.replace(/\s+/g, "-");
  control.setAttribute("aria-labelledby", header.id);
}

/** A cell change and the values exactly as AG Grid holds them. */
interface AgPendingEdit {
  change: GridEditChange;
  previous: unknown;
  written: unknown;
}

/** Marks the grid's own rollback writes, so they are not committed as edits. */
const ROLLBACK_SOURCE = "gridViewRollback";

function toEditValue(value: unknown): GridEditValue {
  if (value === undefined || value === null) return null;
  if (typeof value === "string" || typeof value === "number" || typeof value === "boolean") return value;
  return String(value);
}

/**
 * Grid options that commit AG Grid cell edits through the table's commit
 * endpoint or callback: one commit per cell, or per row in `row` mode.
 */
function buildEditOptions(gridId: string, config: AgGridSpecConfig): Record<string, unknown> {
  const edit = config.edit;
  if (!edit?.columns?.length) return {};
  const rowMode = edit.mode === "row";
  const editors = new Map(edit.columns.map((column) => [column.id, column]));
  const pending = new Map<AgEditNode, AgPendingEdit[]>();

  const isValid = ({ columnId, newValue }: GridEditChange) => {
    const column = editors.get(columnId);
    return editValueIsValid(column?.attrs, newValue, column?.editor);
  };
  // A reloaded row already holds the server's values, so only the refused value is replaced.
  const restore = (api: AgEditApi, node: AgEditNode, edits: AgPendingEdit[]) => {
    edits.forEach(({ change, previous, written }) => {
      if (api.getValue(change.columnId, node) === written) {
        node.setDataValue?.(change.columnId, previous, ROLLBACK_SOURCE);
      }
    });
  };
  // The server's row, without the cells the user is editing or another commit is saving.
  const merge = (api: AgEditApi, node: AgEditNode, row: Record<string, unknown>) => {
    const fresh = { ...row };
    node.saving?.cells.forEach((field) => delete fresh[field]);
    api.getEditingCells()
      .filter((cell) => cell.rowIndex === node.rowIndex)
      .forEach((cell) => delete fresh[cell.column.getColDef().field || cell.column.getColId()]);
    node.setData?.({ ...node.data, ...fresh });
  };
  const commit = async (api: AgEditApi, node: AgEditNode, rowId: string) => {
    const edits = pending.get(node) ?? [];
    pending.delete(node);
    if (!edits.length) return;
    const changes = edits.map((edit) => edit.change);
    const invalid = changes.find((change) => !isValid(change));
    if (invalid) {
      restore(api, node, edits);
      notify({ message: t("table.invalid_value", "Invalid value"), tone: "error" });
      return;
    }
    const nodeId = node.id;
    const save = (node.saving ??= { wholeRow: rowMode, cells: new Map<string, string>() });
    changes.forEach((change) => save.cells.set(change.columnId, change.field));
    const result = await commitRowChanges(edit, gridId, rowId, changes);
    changes.forEach((change) => save.cells.delete(change.columnId));
    if (node.id !== nodeId) return; // the grid reused the node for another row
    if (!result.ok) restore(api, node, edits);
    else if (result.row && node.data) merge(api, node, result.row);
  };
  // "" for a row without an id: AG Grid's own node id does not identify the host's row.
  const rowIdOf = (node: AgEditNode) => String(node.data?.id ?? "");

  return {
    ...(rowMode ? { editType: "fullRow" } : {}),
    stopEditingWhenCellsLoseFocus: true,
    onCellEditingStarted: (event: AgCellEditingEvent) => labelEditor(gridId, event),
    onCellValueChanged: (event: AgCellValueChangedEvent) => {
      const node = event.node;
      const columnId = event.column?.getColId?.() || "";
      if (event.source === ROLLBACK_SOURCE || !node || !editors.has(columnId)) return;
      const change: GridEditChange = {
        columnId,
        field: event.colDef?.field || columnId,
        oldValue: toEditValue(event.oldValue),
        // Delete clears a closed cell to "" or null: for a checkbox that is an untick.
        newValue: editors.get(columnId)?.editor === "checkbox" ? isTicked(event.newValue) : toEditValue(event.newValue),
      };
      const entry = { change, previous: event.oldValue, written: event.newValue };
      pending.set(node, [...(pending.get(node) ?? []), entry]);
      if (!rowMode) void commit(event.api, node, rowIdOf(node));
    },
    ...(rowMode
      ? { onRowValueChanged: (event: { api: AgEditApi; node?: AgEditNode }) => {
          if (event.node) void commit(event.api, event.node, rowIdOf(event.node));
        } }
      : {}),
  };
}

function columnTooltip(col: AgGridSpecColumn): (params: unknown) => string | null {
  return (params) => {
    if (col.extra?.tooltips === false || col.extra?.suppressTooltips === true) return null;
    const value = isRecord(params) ? params.value : undefined;
    if (value === null || value === undefined || value === "" || typeof value === "object") return null;
    return String(value);
  };
}

/** Optional pinning, grouping, selection, drag and editing keys. */
function applyColumnBehaviour(def: Record<string, unknown>, col: AgGridSpecColumn): void {
  if (col.pinned === "left" || col.pinned === "right") def.pinned = col.pinned;
  if (col.menuGroup) def.menuGroup = col.menuGroup;
  if (col.filterLabels) def.filterLabels = col.filterLabels;
  if (col.checkboxSelection || col.extra?.checkbox_selection) {
    def.checkboxSelection = true;
    if (col.headerCheckboxSelection ?? col.extra?.header_checkbox_selection ?? true) {
      def.headerCheckboxSelection = true;
    }
  }
  if (col.dndSource || col.extra?.dnd_source) def.dndSource = true;
  if (col.rowDrag || col.extra?.row_drag) def.rowDrag = true;
  if (col.editable && col.editor) applyEditor(def, col.editor);
}

function applyColumnSizing(def: Record<string, unknown>, col: AgGridSpecColumn): void {
  const width = Number.parseInt(col.width || "", 10);
  if (!Number.isNaN(width)) def.width = width;
  const minWidth = Number.parseInt(col.minWidth || "", 10);
  if (!Number.isNaN(minWidth)) def.minWidth = minWidth;
  if (!col.minWidth && !col.width && ["name", "original_name", "title"].includes(col.id)) {
    def.flex = 1;
    def.minWidth = 200;
  }
}

function applyRendererParams(def: Record<string, unknown>, col: AgGridSpecColumn): void {
  const dateTime = col.type === "date" || col.type === "datetime" ? col.dateTimeFormatter : undefined;
  const hasExtra = col.extra && Object.keys(col.extra).length > 0;
  if (!hasExtra && !col.currencyFormatter && !dateTime) return;
  def.cellRendererParams = {
    ...col.extra,
    ...(col.currencyFormatter ? { currencyFormatter: col.currencyFormatter } : {}),
    ...(dateTime ? { dateTimeFormatter: dateTime } : {}),
  };
  if (col.extra?.flex != null) def.flex = Number(col.extra.flex);
  const cellClass = col.extra?.cell_class;
  if (typeof cellClass === "string" && cellClass) def.cellClass = cellClass;
}

function columnDefFromSpec(col: AgGridSpecColumn): Record<string, unknown> {
  const agFilter = resolveAgColumnFilter(col);
  const def: Record<string, unknown> = {
    field: col.field || col.id,
    colId: col.id,
    headerName: col.label,
    hide: col.hidden ?? false,
    filter: agFilter,
    suppressHeaderMenuButton: agFilter === false,
    suppressHeaderFilterButton: agFilter === false,
    sortable: col.sortable !== false,
    resizable: col.extra?.resizable !== false,
    suppressSizeToFit: col.extra?.suppress_size_to_fit === true,
    enableCellTextSelection: true,
    tooltipValueGetter: columnTooltip(col),
  };
  // flag numeric columns server-side (so empty = 0/null, not blank/dash).
  if (agFilter === "customExprFilter") def.columnFilter = exprColumnFilterKind(col);
  applyColumnBehaviour(def, col);
  applyColumnSizing(def, col);
  const rendererId = resolveRendererId(col);
  if (rendererId) def.cellRenderer = wrapRegisteredRenderer(rendererId);
  applyRendererParams(def, col);
  return def;
}

function buildColumnDefsFromSpec(columns: AgGridSpecColumn[]): Record<string, unknown>[] {
  return columns.map(columnDefFromSpec);
}

function columnSourceReady(
  source: AgGridColumnSourceConfig,
  pageState: Record<string, unknown>
): boolean {
  const deps = source.dependsOn || [];
  if (!deps.length) return true;
  return deps.every((dep) => {
    const val = pageState[dep];
    if (val == null || val === "") return false;
    if (Array.isArray(val)) return val.length > 0 && !(val.length === 1 && val[0] === "");
    return true;
  });
}

async function fetchColumnSourceColumns(
  source: AgGridColumnSourceConfig,
  pageState: Record<string, unknown>
): Promise<AgGridSpecColumn[]> {
  if (!columnSourceReady(source, pageState)) return [];
  const url = new URL(source.endpoint, window.location.origin);
  (source.dependsOn || []).forEach((dep) => {
    const val = pageState[dep];
    if (Array.isArray(val)) url.searchParams.set(dep, val.join(","));
    else if (val != null && val !== "") url.searchParams.set(dep, String(val));
  });
  if (source.params) {
    Object.entries(source.params).forEach(([key, val]) => {
      if (val != null && val !== "") url.searchParams.set(key, String(val));
    });
  }
  const response = await fetch(url.toString(), { method: source.method || "GET" });
  if (!response.ok) throw new Error(`[GridView.AgGrid] column_source HTTP ${response.status}`);
  const data = (await response.json()) as { columns?: AgGridSpecColumn[] };
  return data.columns || [];
}

function mergeColumnDefsAtAnchor(
  base: Record<string, unknown>[],
  dynamic: Record<string, unknown>[],
  anchor: string
): Record<string, unknown>[] {
  const dynamicIds = new Set(dynamic.map((col) => String(col.colId || col.field)));
  const result = base.filter((col) => !dynamicIds.has(String(col.colId || col.field)));
  if (!anchor) return [...result, ...dynamic];
  const idx = result.findIndex((col) => String(col.colId || col.field) === anchor);
  if (idx < 0) return [...result, ...dynamic];
  return [...result.slice(0, idx + 1), ...dynamic, ...result.slice(idx + 1)];
}

async function resolveColumnDefs(
  config: AgGridSpecConfig,
  getPageState: () => Record<string, unknown>
): Promise<Record<string, unknown>[]> {
  const g = getGlobal() as Window & Record<string, unknown>;
  let columnDefs: Record<string, unknown>[] = [];
  if (config.columnsVar) {
    const parts = config.columnsVar.split(".");
    let obj: unknown = g;
    for (const part of parts) {
      obj = (obj as Record<string, unknown> | undefined)?.[part];
    }
    if (Array.isArray(obj)) columnDefs = obj as Record<string, unknown>[];
  }
  if (!columnDefs.length && config.columns?.length) {
    columnDefs = buildColumnDefsFromSpec(config.columns);
  }
  const pageState = getPageState();
  const anchor = config.columnSource?.anchor || "";
  if (config.columnSource) {
    const dynamicCols = await fetchColumnSourceColumns(config.columnSource, pageState);
    columnDefs = mergeColumnDefsAtAnchor(columnDefs, buildColumnDefsFromSpec(dynamicCols), anchor);
  }
  return columnDefs;
}

function bootFromSpecConfig(config: AgGridSpecConfig): void {
  const gv = getGlobal().GridView;
  if (!gv || !config.gridId) return;

  const gridId = config.gridId;
  const previousState = specGridStates.get(gridId);
  if (previousState?.pollTimer !== undefined) window.clearInterval(previousState.pollTimer);
  if (previousState?.pollTimeout !== undefined) window.clearTimeout(previousState.pollTimeout);
  const generation = (previousState?.generation || 0) + 1;
  specGridStates.set(gridId, { generation, filterGeneration: 0, config });
  const isCurrent = (): boolean => specGridStates.get(gridId)?.generation === generation;
  const containerId = config.containerId || `cm-ag-grid-container-${gridId}`;
  const groupsOrder = config.groupsOrder || [];
  const presets = resolvePresets(config.presets);
  const searches = resolveSearches(config.searches);

  const startUp = async (): Promise<void> => {
    await ensureAgGridAssetsLoaded();
    if (!isCurrent()) return;

    const g = getGlobal() as Window & Record<string, unknown>;
    const agModule = gv.AgGrid as Record<string, unknown> | undefined;
    const HostCtor = agModule?.Host as
      | (new (
          gridId: string,
          containerId: string,
          options: Record<string, unknown>,
          presets: Record<string, StoredColumnPreset>,
          searches: unknown[],
          groupsOrder: string[]
        ) => AgGridHostHandle)
      | undefined;
    if (!HostCtor) {
      console.error("[GridView.AgGrid] Host plugin unavailable after asset load");
      return;
    }

    const registry = gv.byId;
    if (!registry) return;

    function getPageState(): Record<string, unknown> {
      const currentConfig = specGridStates.get(gridId)?.config || config;
      const url = new URL(window.location.href);
      const state: Record<string, unknown> = {};
      (currentConfig.urlPageStateKeys || []).forEach((key) => {
        const val = url.searchParams.get(key);
        if (val) state[key] = val;
      });
      // Dynamic column sources may depend on ordinary filter parameters outside
      // the page-state allowlist; their current URL values drive each refresh.
      (currentConfig.columnSource?.dependsOn || []).forEach((key) => {
        const val = url.searchParams.get(key);
        if (val) state[key] = val;
      });
      if (currentConfig.filtersSelector) {
        const root = document.querySelector(currentConfig.filtersSelector);
        const filterBar = gv.FilterBar;
        if (root && filterBar) {
          root.querySelectorAll("[data-cm-filter-bar]").forEach((bar) => {
            Object.assign(state, filterBar.selectedFilterValues(bar) as Record<string, unknown>);
          });
        }
      }
      return state;
    }

    const columnDefs = await resolveColumnDefs(config, getPageState);
    if (!isCurrent()) return;

    const onRowCount = (count: number): void => {
      if (config.rowCountSelector) {
        const el = document.querySelector(config.rowCountSelector);
        if (el) el.textContent = String(count);
      }
      if (config.xlsxExportSelector && typeof agModule?.syncExportHref === "function") {
        const exportEl = document.querySelector(config.xlsxExportSelector);
        if (exportEl) {
          (
            agModule.syncExportHref as (
              el: Element,
              id: string,
              opts: Record<string, unknown>
            ) => void
          )(exportEl, gridId, { getExtraParams: getPageState, exportColumns: true });
        }
      }
    };

    const optionsObj: Record<string, unknown> = {
      columnDefs,
      ...(config.rows
        ? {
            rowData: config.rows,
            onModelUpdated: ({ api }: { api: { getDisplayedRowCount: () => number } }) => {
              const count = api.getDisplayedRowCount();
              updateRecordCounters(gridId, count);
              onRowCount(count);
            },
          }
        : {}),
      rowModelType: config.datasourceUrl ? "infinite" : "clientSide",
      rowHeight: config.rowHeight || 60,
      getRowClass: (params: { data?: Record<string, unknown> }) =>
        params.data?.is_child ? "cm-child-variant-row" : "",
      ...(config.rowSelection ? { rowSelection: config.rowSelection } : {}),
      ...(config.rowClickSelection === "toggle"
        ? {
            rowMultiSelectWithClick: true,
            suppressCellFocus: true,
          }
        : {}),
      ...(config.rowDragEntireRow ? { rowDragEntireRow: true } : {}),
      ...(config.rowDragMultiRow ? { rowDragMultiRow: true } : {}),
      // fitColumns: fill the grid width and shrink columns to fit (no horizontal
      ...(config.fitColumns
        ? {
            autoSizeStrategy: {
              type: "fitGridWidth",
              defaultMinWidth: 40,
            },
            onGridSizeChanged: (p: { api?: { sizeColumnsToFit?: () => void } }) =>
              p.api?.sizeColumnsToFit?.(),
          }
        : {}),
      maxBlocksInCache: 10,
      rowBuffer: 20,
      suppressPropertyNamesCheck: true,
      enableCellTextSelection: true,
      tooltipShowDelay: 500,
      tooltipInteraction: true,
      animateRows: false,
      pagination: false,
      ...buildEditOptions(gridId, config),
      // Keep the column-menu (filter) button always visible, matching the
      // SimpleTable default where the filter control is not hover-only.
      suppressMenuHide: true,
      defaultColDef: {
        sortable: true,
        filter: true,
        resizable: true,
        floatingFilter: false,
        // Always render the unsorted (⇅) indicator, matching SimpleTable's
        // always-visible sort glyph next to the filter control.
        unSortIcon: true,
        tooltipValueGetter: (params: unknown) => {
          const value = isRecord(params) ? params.value : undefined;
          if (value === null || value === undefined || value === "" || typeof value === "object") return null;
          return String(value);
        },
      },
      localeText: (g as Record<string, unknown>).AG_GRID_LOCALE_UK || {},
      // Equal rows without an id would share one id, and AG Grid would drop all but one.
      ...(config.rows?.some((row) => row.id == null || row.id === "")
        ? {}
        : {
            getRowId: (params: { data?: Record<string, unknown> }) => {
              const data = params.data ?? {};
              const id = data.id;
              if (id != null && id !== "") return String(id);
              return `cm-row-${Object.values(data).map(String).join("|")}`;
            },
          }),
      components: {
        customTooltip: agModule?.Tooltip,
        customSetFilter: agModule?.SmartFilter,
        customExprFilter: agModule?.ExprFilter,
      },
      context: {
        gridId,
        syncUrlState: config.syncUrlState ?? true,
        urlPageStateKeys: config.urlPageStateKeys || [],
        getPageState,
        dictionaryUrl: config.dictionaryUrl || "",
      },
    };

    if (config.datasourceUrl && typeof agModule?.createInfiniteDatasource === "function") {
      const createDs = agModule.createInfiniteDatasource as (
        opts: Record<string, unknown>
      ) => unknown;
      optionsObj.datasource = createDs({
        url: config.datasourceUrl,
        gridId,
        getExtraParams: getPageState,
        onLastRow: onRowCount,
      });
    }

    let host = registry.get(gridId) as AgGridHostHandle | null;
    if (!host) {
      host = new HostCtor(gridId, containerId, optionsObj, presets, searches, groupsOrder);
    } else {
      host.gridOptions = optionsObj;
      host.savedColPresets = presets || {};
      host.savedQuickSearches = searches || [];
      if (host.gridApi) {
        try {
          host.gridApi.destroy?.();
        } catch (error) { // allow-discard: the DOM swap replaces the old grid anyway; logged
          console.warn(
            "[GridView.AgGrid] Clean destruction of old grid failed. Proceeding with DOM swap. Error:",
            error
          );
        }
        host.gridApi = null;
      }
    }

    if (!host.gridApi) {
      if (typeof getGlobal().agGrid !== "undefined") {
        host.initGrid?.();
      } else {
        const currentState = specGridStates.get(gridId);
        const poll = window.setInterval(() => {
          if (!isCurrent()) {
            window.clearInterval(poll);
            if (currentState?.pollTimeout !== undefined) window.clearTimeout(currentState.pollTimeout);
            return;
          }
          if (typeof getGlobal().agGrid !== "undefined") {
            window.clearInterval(poll);
            if (currentState?.pollTimeout !== undefined) window.clearTimeout(currentState.pollTimeout);
            if (document.getElementById(containerId)) host?.initGrid?.();
          }
        }, 50);
        const pollTimeout = window.setTimeout(() => window.clearInterval(poll), 15000);
        if (currentState) {
          currentState.pollTimer = poll;
          currentState.pollTimeout = pollTimeout;
        }
      }
    }

    if (!specFilterListeners.has(gridId)) {
      specFilterListeners.add(gridId);
      document.addEventListener("cm-filter-change", (e: Event) => {
        void (async () => {
          const state = specGridStates.get(gridId);
          if (!state) return;
          const currentConfig = state.config;
          const detail = (e as CustomEvent).detail as Record<string, unknown> | undefined;
          const bar = detail?.bar as Element | undefined;
          if (!bar) return;
          if (currentConfig.filtersSelector && !bar.closest(currentConfig.filtersSelector)) return;
          const filterBar = bar.closest("[data-cm-filter-bar]") as HTMLElement | null;
          const navigates = filterBar?.dataset?.navigateOnChange !== "0";
          const refreshesFacetsInPlace =
            filterBar?.dataset?.cmFacets === "1" &&
            filterBar.dataset.cmFacetsRefreshMode === "in_place";
          if (filterBar?.dataset?.autoApply === "1" && navigates && !refreshesFacetsInPlace) return;
          const current = registry.get(gridId) as AgGridHostHandle | null;
          if (!current) return;
          const filterGeneration = ++state.filterGeneration;
          if (currentConfig.columnSource && current.gridApi) {
            try {
              const nextDefs = await resolveColumnDefs(currentConfig, getPageState);
              if (specGridStates.get(gridId)?.generation !== state.generation || state.filterGeneration !== filterGeneration) return;
              setColumnDefsPreservingState(current.gridApi, nextDefs);
            } catch (error) { // allow-discard: the filter reload continues with the previous columns; logged
              console.error("[GridView.AgGrid] column_source refresh failed:", error);
            }
          }
          if (specGridStates.get(gridId)?.generation !== state.generation || state.filterGeneration !== filterGeneration) return;
          current.reloadData?.();
          const syncExportLinks = agModule?.syncExportLinks as
            | ((id: string, options: Record<string, unknown>) => void)
            | undefined;
          syncExportLinks?.(gridId, { getExtraParams: getPageState, exportColumns: true });
        })();
      });
    }
  };

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", startUp);
  } else {
    startUp();
  }
  gv.byId?.registerBoot(gridId, startUp);
}

function queryRoot(root: ParentNode | Event | unknown): ParentNode {
  if (root && typeof root === "object" && "querySelectorAll" in root) {
    return root as ParentNode;
  }
  return document;
}

export function bootAgGridSpecFromDocument(root: ParentNode = document): void {
  const scope = queryRoot(root);
  scope.querySelectorAll("script.cm-ag-grid-spec-config").forEach((node) => {
    // Idempotency guard: HTMX swaps trigger several afterSwap/afterSettle boot
    // passes for the same fragment. Without this, the same config node spawns
    // concurrent bootFromSpecConfig() runs that destroy each other's gridApi and
    // leave an empty table until a full reload. The node is recreated on each
    // swap, so the flag naturally resets per navigation.
    const el = node as HTMLElement;
    if (el.dataset.cmAgBooted) return;
    el.dataset.cmAgBooted = "1";
    try {
      const config = JSON.parse(node.textContent || "{}") as AgGridSpecConfig;
      if (config.gridId) bootFromSpecConfig(config);
    } catch (error) { // allow-discard: one broken config must not stop other grids booting; logged
      console.error("[GridView.AgGrid] Invalid spec config JSON:", error);
    }
  });
}
