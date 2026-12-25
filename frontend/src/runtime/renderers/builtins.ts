/**
 * Default AG-Grid cell renderers — wired from column spec `renderer` + `extra`.
 */
import { escapeHtml } from "../../grid-view/escape-html";
import { isSafeLinkUrl } from "../../grid-view/link-url";
import type { CurrencyParts } from "../../types/currency";
import { registerRenderer } from "../../grid-view/registry-api";
import { serializeConfirmAttribute } from "../../grid-view/action-confirmation";
import { dateTimeRenderer } from "./date-time";

type AgCellParams = Record<string, unknown> & {
  value?: unknown;
  data?: Record<string, unknown>;
  colDef?: { field?: string; cellRendererParams?: Record<string, unknown> };
};

export type CurrencyFormatterConfig = {
  currency: string;
  locale: string;
  precision: number;
  showSymbol: boolean;
  emptyValue?: string;
  strict?: boolean;
  symbolColors?: Record<string, string>;
  precisionByCurrency?: Record<string, number>;
};

function isCurrencyFormatterConfig(value: unknown): value is CurrencyFormatterConfig {
  if (
    typeof value !== "object" ||
    value === null ||
    !("currency" in value) ||
    !("locale" in value) ||
    !("precision" in value) ||
    !("showSymbol" in value)
  ) return false;
  const c = value as Record<string, unknown>;
  return (
    typeof c.currency === "string" &&
    typeof c.locale === "string" &&
    typeof c.precision === "number" &&
    typeof c.showSymbol === "boolean" &&
    (!("emptyValue" in c) || typeof c.emptyValue === "string" || c.emptyValue === undefined) &&
    (!("strict" in c) || typeof c.strict === "boolean" || c.strict === undefined)
  );
}

function isValidGrouping(groups: string[]): boolean {
  if (!groups || groups.length < 2) return false;
  const first = groups[0];
  if (first.length < 1 || first.length > 3 || !/^\d+$/.test(first)) return false;
  return groups.slice(1).every((g) => g.length === 3 && /^\d+$/.test(g));
}

/** Normalize a number that uses both a grouping and a decimal separator. */
function mixedSeparatorNumber(body: string, thousands: string, decimal: string): string | null {
  const split = body.lastIndexOf(decimal);
  let intPart = body.slice(0, split);
  const decPart = body.slice(split + 1);
  if (!/^\d+$/.test(decPart)) return null;
  if (intPart.includes(thousands)) {
    const groups = intPart.split(thousands);
    if (!isValidGrouping(groups)) return null;
    intPart = groups.join("");
  } else if (!/^\d+$/.test(intPart)) {
    return null;
  }
  return `${intPart}.${decPart}`;
}

/** Normalize a number with one kind of separator, grouping or decimal by locale. */
function singleSeparatorNumber(body: string, separator: string, groupingLocale: boolean): string | null {
  const groups = body.split(separator);
  if (groups.length > 2 || (groupingLocale && isValidGrouping(groups))) {
    return isValidGrouping(groups) ? groups.join("") : null;
  }
  if (groups.length === 2 && /^\d+$/.test(groups[0]) && /^\d+$/.test(groups[1])) {
    return `${groups[0]}.${groups[1]}`;
  }
  return null;
}

function parseFormattedNumber(value: unknown, locale: string): number | string | null {
  if (typeof value === "number") {
    return Number.isFinite(value) ? value : null;
  }
  if (typeof value !== "string") {
    return null;
  }
  let cleaned = value.trim().replace(/\u00a0/g, " ");
  if (!cleaned) return null;
  cleaned = cleaned.replace(/[\$€£₴¥]/g, "").trim();
  cleaned = cleaned.replace(/^[A-Z]{3}\s+/, "").replace(/\s+[A-Z]{3}$/, "").trim();
  if (!cleaned) return null;

  let sign = "";
  let bodyWithSpaces = cleaned;
  if (cleaned.startsWith("-") || cleaned.startsWith("+")) {
    sign = cleaned.startsWith("-") ? "-" : "";
    const rest = cleaned.slice(1).trim();
    if (!rest || rest.startsWith("+") || rest.startsWith("-")) {
      return null;
    }
    bodyWithSpaces = rest;
  }

  // Space grouping validation
  if (bodyWithSpaces.includes(" ")) {
    let intPart = bodyWithSpaces;
    if (bodyWithSpaces.includes(",") && bodyWithSpaces.includes(".")) {
      const lastComma = bodyWithSpaces.lastIndexOf(",");
      const lastDot = bodyWithSpaces.lastIndexOf(".");
      const decPos = Math.max(lastComma, lastDot);
      intPart = bodyWithSpaces.slice(0, decPos);
      if (bodyWithSpaces.slice(decPos).includes(" ")) return null;
    } else if (bodyWithSpaces.includes(",")) {
      const parts = bodyWithSpaces.split(",");
      if (parts.length === 2) {
        intPart = parts[0];
        if (parts[1].includes(" ")) return null;
      }
    } else if (bodyWithSpaces.includes(".")) {
      const parts = bodyWithSpaces.split(".");
      if (parts.length === 2) {
        intPart = parts[0];
        if (parts[1].includes(" ")) return null;
      }
    }

    const spaceGroups = intPart.split(" ");
    if (spaceGroups.length > 1 && !isValidGrouping(spaceGroups)) {
      return null;
    }
  }

  const noSpaces = bodyWithSpaces.replace(/ /g, "");
  const body = noSpaces;
  if (!body) return null;

  const hasComma = body.includes(",");
  const hasDot = body.includes(".");
  const loc = locale.toLowerCase();
  const isDotGroupingLocale = loc.startsWith("de");
  const isCommaGroupingLocale = loc.startsWith("en") || loc.startsWith("ja");

  let number: string | null;
  if (hasComma && hasDot) {
    // Whichever separator comes last is the decimal one: 1.234,56 or 1,234.56.
    number = body.lastIndexOf(",") > body.lastIndexOf(".")
      ? mixedSeparatorNumber(body, ".", ",")
      : mixedSeparatorNumber(body, ",", ".");
  } else if (hasComma) {
    number = singleSeparatorNumber(body, ",", isCommaGroupingLocale);
  } else if (hasDot) {
    number = singleSeparatorNumber(body, ".", isDotGroupingLocale);
  } else {
    number = /^\d+$/.test(body) ? body : null;
  }

  return number === null ? null : `${sign}${number}`;
}


export function formatCurrencyParts(
  value: unknown, formatter: unknown, currencyOverride: unknown = null,
): CurrencyParts {
  if (!isCurrencyFormatterConfig(formatter)) return ["", "", "", ""];
  const fallback: CurrencyParts = [formatter.emptyValue ?? "", "", "", ""];
  try {
    if (value === undefined || value === null || (typeof value === "string" && !value.trim()) ||
        typeof value === "boolean" || (formatter.strict && typeof value === "string")) return fallback;
    const currency = currencyOverride === null || currencyOverride === undefined || currencyOverride === ""
      ? formatter.currency : currencyOverride;
    if (typeof currency !== "string" || !/^[A-Z]{3}$/.test(currency.toUpperCase())) return fallback;
    const code = currency.toUpperCase();
    const precision = formatter.precisionByCurrency?.[code] ?? formatter.precision;
    if (!Number.isInteger(precision) || precision < 0 || precision > 6) return fallback;
    const color = formatter.symbolColors?.[code] ?? "";
    if (typeof color !== "string" || (color && !/^#[0-9a-fA-F]{3}(?:[0-9a-fA-F]{3})?$/.test(color))) return fallback;
    const number = parseFormattedNumber(value, formatter.locale);
    if (number === null) return fallback;
    const formatted = new Intl.NumberFormat(
      formatter.locale,
      formatter.showSymbol
        ? { style: "currency", currency: code, minimumFractionDigits: precision, maximumFractionDigits: precision }
        : { minimumFractionDigits: precision, maximumFractionDigits: precision },
    ).formatToParts(number as number);
    const index = formatted.findIndex((part) => part.type === "currency");
    if (index < 0) return [formatted.map((part) => part.value).join(""), "", "", ""];
    return [
      formatted.slice(0, index).map((part) => part.value).join(""),
      formatted[index].value,
      formatted.slice(index + 1).map((part) => part.value).join(""),
      color,
    ];
  } catch (error) { // allow-discard: the formatter's empty value is shown; reported
    console.warn("currency formatting failed:", value, error);
    return fallback;
  }
}

function moneyRenderer(params: AgCellParams): string {
  try {
    const value = params.value;
    const formatter = params.colDef?.cellRendererParams?.currencyFormatter;
    if (formatter !== undefined && formatter !== null) {
      const field = params.colDef?.field || "";
      const [prefix, symbol, suffix, color] = formatCurrencyParts(
        value, formatter, params.data?.[`${field}_currency`],
      );
      const safeValue = escapeHtml(prefix) +
        (symbol ? (color ? `<span style="color:${color}">${escapeHtml(symbol)}</span>` : escapeHtml(symbol)) : "") +
        escapeHtml(suffix);
      const cssClass = String(params.colDef?.cellRendererParams?.css_class || "");
      return cssClass ? `<span class="${escapeHtml(cssClass)}">${safeValue}</span>` : safeValue;
    }

    if (
      value === undefined ||
      value === null ||
      (typeof value === "string" && value.trim() === "") ||
      typeof value === "boolean"
    ) return "";

    const field = params.colDef?.field || "";
    const rowCurr = params.data?.[`${field}_currency`];
    const curr = (typeof rowCurr === "string" && rowCurr) || "UAH";
    const symbols: Record<string, string> = { USD: "$", EUR: "€", UAH: "₴", PLN: "zł", GBP: "£" };
    const sym = symbols[curr] || curr;
    const numValue = Number(value);
    const useDecimals = curr !== "UAH";
    const displayValue = useDecimals
      ? numValue.toLocaleString("uk-UA", { minimumFractionDigits: 2, maximumFractionDigits: 2 })
      : Math.round(numValue).toLocaleString("uk-UA");
    const cssClass = String(params.colDef?.cellRendererParams?.css_class || "");
    const inner =
      escapeHtml(displayValue) + ` ${escapeHtml(sym)}`;
    return cssClass ? `<span class="${escapeHtml(cssClass)}">${inner}</span>` : inner;
  } catch (error) { // allow-discard: the cell stays blank; reported
    console.warn("money cell formatting failed:", error);
    return "";
  }
}

function linkRenderer(params: AgCellParams): string {
  const field = params.colDef?.field || "";
  const extra = params.colDef?.cellRendererParams || {};
  const url = params.data?.[`${field}__url`];
  const text = params.value ?? "";
  const action = extra.action ? String(extra.action) : "";
  const recordKey = String(extra.record_key || "id");
  const rowId = params.data?.[recordKey];
  const rowAttr = rowId != null ? ` data-cm-row-id="${escapeHtml(rowId)}"` : "";
  const confirm = serializeConfirmAttribute(extra.confirm);
  const confirmAttr = confirm ? ` data-cm-confirm="${escapeHtml(confirm)}"` : "";
  if (typeof url === "string" && url && isSafeLinkUrl(url)) {
    const actionAttr = action ? ` data-cm-cell-action="${escapeHtml(action)}"` : "";
    return (
      `<a href="${escapeHtml(url)}" class="cm-grid-link cm-link"${actionAttr}${rowAttr}${confirmAttr}` +
      ` style="font-weight:500;color:var(--cm-primary)">${escapeHtml(text)}</a>`
    );
  }
  if (action) {
    return (
      `<span class="cm-grid-link cm-link" role="button" tabindex="0"` +
      ` data-cm-cell-action="${escapeHtml(action)}"${rowAttr}${confirmAttr}` +
      ` style="font-weight:500;cursor:pointer;color:var(--cm-primary)">${escapeHtml(text)}</span>`
    );
  }
  return escapeHtml(text);
}

function badgeRenderer(params: AgCellParams): string {
  const value = params.value;
  if (value === undefined || value === null || value === "") return "";
  const extra = params.colDef?.cellRendererParams || {};
  const badges = (extra.badges as Record<string, string>) || {};
  const labels = (extra.badge_labels as Record<string, string>) || {};
  const labelField = extra.label_field ? String(extra.label_field) : "";
  const key = String(value);
  const cls = badges[key] || "badge-slate";
  let label = labels[key] || key;
  if (labelField && params.data?.[labelField] != null) {
    label = String(params.data[labelField]);
  }
  return `<span class="badge ${escapeHtml(cls)}">${escapeHtml(label)}</span>`;
}

function dateRenderer(params: AgCellParams): string {
  const value = params.value;
  if (!value) return "";
  const date = new Date(String(value));
  if (Number.isNaN(date.getTime())) return escapeHtml(value);
  return escapeHtml(date.toLocaleDateString("uk-UA"));
}

function buttonRenderer(params: AgCellParams): string {
  const extra = params.colDef?.cellRendererParams || {};
  const action = String(extra.action || "");
  if (!action) return escapeHtml(params.value ?? "");
  const label =
    String(extra.label || "") ||
    (extra.label_from_field && params.data
      ? String(params.data[String(extra.label_from_field)] || "")
      : "") ||
    String(params.value ?? "");
  const btnClass = String(extra.button_class || "cm-record-detail-btn");
  const recordKey = String(extra.record_key || "id");
  const rowId = params.data?.[recordKey];
  const confirm = serializeConfirmAttribute(extra.confirm);
  const confirmAttr = confirm ? ` data-cm-confirm="${escapeHtml(confirm)}"` : "";
  return (
    `<button type="button" class="${escapeHtml(btnClass)}"` +
    ` data-cm-cell-action="${escapeHtml(action)}"` +
    ` data-cm-row-id="${escapeHtml(rowId ?? "")}"${confirmAttr}>${escapeHtml(label)}</button>`
  );
}
function imageRenderer(params: AgCellParams): string {
  const value = params.value;
  if (!value || typeof value !== "string") {
    return '<div class="cm-grid-img-cell flex items-center justify-center text-slate-400 text-xs">📦</div>';
  }
  return (
    `<div class="cm-grid-img-cell flex items-center justify-center" style="width:36px;height:36px;margin:auto">` +
    `<img src="${escapeHtml(value)}" alt="" style="width:36px;height:36px;object-fit:contain;border-radius:4px" loading="lazy" />` +
    `<span class="text-xs text-slate-400" style="display:none">📦</span>` +
    `</div>`
  );
}

/** `error` events do not bubble: one capturing listener serves the images of all cells. */
function showImageFallback(event: Event): void {
  const image = event.target;
  if (!(image instanceof HTMLImageElement) || !image.closest(".cm-grid-img-cell")) return;
  image.style.display = "none";
  const fallback = image.nextElementSibling;
  if (fallback instanceof HTMLElement) fallback.style.display = "inline";
}

let _registered = false;

export function initBuiltinRenderers(): void {
  if (_registered) return;
  _registered = true;
  document.addEventListener("error", showImageFallback, true);
  registerRenderer("money", moneyRenderer);
  registerRenderer("link", linkRenderer);
  registerRenderer("badge", badgeRenderer);
  registerRenderer("date", dateRenderer);
  registerRenderer("dateTimeRenderer", dateTimeRenderer);
  registerRenderer("button", buttonRenderer);
  registerRenderer("image", imageRenderer);
  registerRenderer("thumbnail", imageRenderer);
}
