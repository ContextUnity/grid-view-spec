/** Shared numeric / locale helpers (core bundle — no ECharts dependency). */

import { pageConfig } from "./page-config";

/** A number with the text that shows it, such as 1.25 with `1.250`; the text belongs to no locale. */
export class NumberCell {
  constructor(readonly number: number, readonly text: string) {}
  toString(): string {
    return this.text;
  }
}

const LOCALE_GROUPING: Record<string, string> = {
  "uk-ua": " ",
  "de-de": ".",
  "pl-pl": " ",
  "fr-fr": " ",
  "en-us": ",",
  "en-gb": ",",
  "ja-jp": ",",
};

const LOCALE_ALIASES: Record<string, string> = {
  uk: "uk-ua",
  en: "en-us",
  de: "de-de",
  pl: "pl-pl",
  fr: "fr-fr",
  ja: "ja-jp",
};

const SYMBOL_SRC = "₴|\\$|€|£|zł|¥|CHF";
const HEAD_RE = new RegExp(
  `^(?:${SYMBOL_SRC}|[A-Z]{3}(?=\\s))?\\s*([-+\\u2212]?)\\s*(?:${SYMBOL_SRC}|[A-Z]{3}(?=\\s))?\\s*`,
);
const TAIL_RE = new RegExp(`(?:${SYMBOL_SRC}|(?<=\\s)[A-Z]{3})$`);
const BODY_RE = /^([\d\s.,]+)(?:[eE]([-+]?\d+))?$/;
const WHOLE_RE = /^(?:\d+|\d{1,3}(?:([ .,])\d{3})(?:\1\d{3})*)$/;
// A minus sign counts at the start of a word: "10-20" and "2024-05-03" hold no negative number.
const IN_TEXT_RE = new RegExp(
  `(?:(?<![^\\s(\\[=:])([-\\u2212])(?:${SYMBOL_SRC})?)?((?:\\d{1,3}(?:[ \\u00a0\\u202f]\\d{3}(?!\\d))+|\\d+)(?:[.,]\\d+)*)`,
  "g",
);

function resolveLocale(locale: string | undefined): string {
  if (locale !== undefined) return locale;
  return typeof document === "undefined" ? "" : (pageConfig().locale ?? "");
}

function groupingForLocale(locale: string): string {
  if (!locale) return "";
  const normalized = locale.trim().replace(/_/g, "-").toLowerCase();
  const name = normalized in LOCALE_GROUPING
    ? normalized
    : (LOCALE_ALIASES[normalized.split("-")[0]] ?? "");
  return name ? LOCALE_GROUPING[name] : ",";
}

/** `body` with a point as its only separator; null when it is not a number. */
function plainDigits(body: string, grouping: string): string | null {
  const cut = Math.max(body.lastIndexOf(","), body.lastIndexOf("."));
  const wholeMatch = WHOLE_RE.exec(body);
  if (
    wholeMatch !== null &&
    (cut < 0 || body[cut] === grouping || body.split(body[cut]).length - 1 > 1)
  ) {
    return body.replace(/[ .,]/g, "");
  }
  const integer = body.slice(0, cut);
  const fraction = body.slice(cut + 1);
  const intMatch = WHOLE_RE.exec(integer || "0");
  if (cut < 0 || intMatch === null || intMatch[1] === body[cut]) {
    return null;
  }
  if ((fraction && !/^\d+$/.test(fraction)) || !(integer || fraction)) {
    return null;
  }
  return `${integer.replace(/[ .,]/g, "")}.${fraction}`;
}

/** Exact number or decimal string for a single number cell (mirror of Python `read_number`). */
export function readNumberString(value: unknown, locale?: string): number | string | null {
  if (typeof value === "boolean") return value ? 1 : 0;
  if (typeof value === "number") return Number.isFinite(value) ? value : null;
  if (value === null || value === undefined) return null;
  const text = String(value).trim().replace(TAIL_RE, "").replace(/\s+$/, "");
  const head = HEAD_RE.exec(text);
  if (!head) return null;
  const body = BODY_RE.exec(text.slice(head[0].length));
  if (!body) return null;
  const grouping = groupingForLocale(resolveLocale(locale));
  const digits = plainDigits(body[1].replace(/\s+$/, "").replace(/\s/g, " "), grouping);
  if (digits === null) return null;
  const sign = head[1] === "" || head[1] === "+" ? "" : "-";
  return body[2] ? `${sign}${digits}e${body[2]}` : `${sign}${digits}`;
}

/** Single number in a cell, or null when the cell is not one number (mirror of Python `read_number`). */
export function readNumber(value: unknown, locale?: string): number | null {
  if (typeof value === "boolean") return value ? 1 : 0;
  if (typeof value === "number") return Number.isFinite(value) ? value : null;
  const exact = readNumberString(value, locale);
  if (exact === null) return null;
  const parsed = typeof exact === "number" ? exact : Number(exact);
  return Number.isFinite(parsed) ? parsed : null;
}

/** Every number in a longer text, for search; parts of a date count one by one (mirror of `numbers_in_text`). */
export function numbersInText(text: unknown, locale?: string): number[] {
  if (text instanceof NumberCell) return [text.number];
  if (typeof text === "number") return Number.isFinite(text) ? [text] : [];
  const hay = String(text ?? "");
  if (!/\d/.test(hay)) return [];
  const loc = resolveLocale(locale);
  const whole = readNumber(hay, loc);
  if (whole !== null) return [whole];
  const values: number[] = [];
  IN_TEXT_RE.lastIndex = 0;
  let match: RegExpExecArray | null;
  while ((match = IN_TEXT_RE.exec(hay)) !== null) {
    const num = readNumber(match[2], loc);
    if (num === null) {
      for (const digits of match[2].match(/\d+/g) ?? []) {
        const part = readNumber(digits, loc);
        if (part !== null) values.push(part);
      }
    } else {
      values.push(match[1] ? (num === 0 ? 0 : -num) : num);
    }
  }
  return values;
}

/** The only number of a text, also with a unit; null for no number or several (mirror of `single_number`). */
export function singleNumber(text: unknown, locale?: string): number | null {
  const values = numbersInText(text, locale);
  return values.length === 1 ? values[0] : null;
}

export function uiLocale(): string | undefined {
  if (typeof document === "undefined" || !document.documentElement) return undefined;
  return document.documentElement.lang || undefined;
}
