/** Named registries for vNext GridViewSpec host extensions. */

export type GridActionContext = {
  rowId?: string;
  gridId?: string;
  params?: Record<string, unknown>;
  selectedValue?: string;
  event?: Event;
  source?: "row" | "cell" | "batch" | "keyboard";
};

export type GridEditValue = string | number | boolean | null;

export type GridEditChange = {
  columnId: string;
  field: string;
  oldValue: GridEditValue;
  newValue: GridEditValue;
};

/**
 * One commit covers one row. `changes` lists every edited column; the first
 * change is also spread on the context for single-column handlers.
 */
export type GridCommitContext = {
  rowId?: string;
  gridId?: string;
  columnId?: string;
  field?: string;
  oldValue?: GridEditValue;
  newValue?: GridEditValue;
  changes?: GridEditChange[];
};

/** A handler may return `false` to reject, or an object carrying the saved row. */
export type GridCommitOutcome =
  | void
  | boolean
  | { ok?: boolean; status?: string; message?: string; row?: Record<string, unknown> };

export type GridCommitHandler = (
  ctx: GridCommitContext
) => GridCommitOutcome | Promise<GridCommitOutcome>;

export type GridDropContext = {
  treeId: string;
  sourceId: string;
  targetId: string;
  sourceType: string;
  targetType: string;
  position: "inside" | "before" | "after";
};

export type GridDropHandler = (ctx: GridDropContext) => boolean | Promise<boolean>;

export type GridActionHandler = (ctx: GridActionContext) => void;

const _renderers = new Map<string, (ctx: Record<string, unknown>) => string | HTMLElement>();
const _commits = new Map<string, GridCommitHandler>();
const _actions = new Map<string, GridActionHandler>();
const _drops = new Map<string, GridDropHandler>();

export function registerRenderer(
  name: string,
  fn: (ctx: Record<string, unknown>) => string | HTMLElement
): void {
  if (!name || typeof fn !== "function") return;
  _renderers.set(name, fn);
}

export function registerCommit(name: string, fn: GridCommitHandler): void {
  if (!name || typeof fn !== "function") return;
  _commits.set(name, fn);
}

export function registerAction(name: string, fn: GridActionHandler): void {
  if (!name || typeof fn !== "function") return;
  _actions.set(name, fn);
}

export function registerDrop(name: string, fn: GridDropHandler): void {
  if (!name || typeof fn !== "function") return;
  _drops.set(name, fn);
}

export async function invokeDrop(name: string, ctx: GridDropContext): Promise<boolean> {
  const fn = _drops.get(name);
  if (typeof fn !== "function") return false;
  try {
    return (await fn(ctx)) === true;
  } catch (error) { // allow-discard: the drop is refused; reported
    console.error("drop handler failed:", name, error);
    return false;
  }
}

export function invokeAction(name: string, ctx: GridActionContext): void {
  const fn = _actions.get(name);
  if (typeof fn === "function") fn(ctx);
}

/** Run a registered commit handler and return what it answered (`false` when missing). */
export async function invokeCommitOutcome(
  name: string,
  ctx: GridCommitContext
): Promise<GridCommitOutcome> {
  const fn = _commits.get(name);
  if (typeof fn !== "function") return false;
  return fn(ctx);
}

export async function invokeCommit(
  name: string,
  ctx: GridCommitContext
): Promise<boolean> {
  const result = await invokeCommitOutcome(name, ctx);
  if (result && typeof result === "object") return result.ok !== false && result.status !== "error";
  return result !== false;
}

export function getRegisteredRenderer(
  name: string
): ((ctx: Record<string, unknown>) => string | HTMLElement) | undefined {
  return _renderers.get(name);
}
