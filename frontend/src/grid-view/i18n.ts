import type { I18nApi } from "./types";


let catalog: Record<string, string> = {};
export function initI18n(next: Record<string, string> | null | undefined): void {
  catalog = next || {};
}
/** Translate ``key`` from the initialised catalog, else from the page catalog. */
export function t(key: string, fallback?: string): string {
  const value = catalog[key] || window.GridViewI18n?.[key];
  if (value && value !== key) return value;
  if (fallback !== void 0) return fallback;
  return key;
}
export const i18n: I18nApi = { initI18n, t };


