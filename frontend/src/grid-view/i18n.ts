import { pageConfig } from "./page-config";
import type { I18nApi } from "./types";

/** Translate ``key`` from the page catalog. */
export function t(key: string, fallback?: string): string {
  const value = pageConfig().i18n?.[key];
  if (value && value !== key) return value;
  if (fallback !== void 0) return fallback;
  return key;
}
export const i18n: I18nApi = { t };


