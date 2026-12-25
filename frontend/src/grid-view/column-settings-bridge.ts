/**
 * Core-bundle entry to the column-settings initializer, which ships separately
 * and installs itself on `window.GridView`.
 */
import { getGlobal } from "./dom-utils";

export function initInstalledColumnSettings(wrapper: Element): unknown {
  const fn = getGlobal().GridView?.initSimpleTableColumnSettings;
  if (typeof fn === "function" && fn !== initInstalledColumnSettings) {
    return fn(wrapper);
  }
  return null;
}
