/** What the host tells the runtime, as JSON data: a page needs no inline script. */
export interface PageConfig {
  preferencesUrl?: string;
  /** How numbers in stored texts are written; not the language of the visitor. */
  locale?: string;
  /** Translations by dotted key. */
  i18n?: Record<string, string>;
  agGridCdn?: string;
  agGridPlugin?: string;
  agGridCss?: string[];
  chartsCdn?: string;
  chartsPlugin?: string;
  filterWorkspacePlugin?: string;
  filterWorkspaceCss?: string;
}

let source: Element | null = null;
let config: PageConfig = {};

/**
 * The content of `<script type="application/json" id="grid-view-config">`. Every bundle reads
 * it on demand, so neither the load order nor a swapped page body matters.
 */
export function pageConfig(): PageConfig {
  const element = document.getElementById("grid-view-config");
  if (!element || element === source) return config;
  source = element;
  try {
    config = JSON.parse(element.textContent || "{}") as PageConfig;
  } catch (error) { // allow-discard: the page works with defaults; reported
    console.error("grid-view-config is not valid JSON:", error);
    config = {};
  }
  return config;
}
