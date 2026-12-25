/**
 * Which URLs a link may carry. The Python owner is `types/link_url.py`; both are
 * checked against `tests/fixtures/link_url_conformance.json`.
 */
const LINK_SCHEMES = new Set(["http", "https", "mailto", "tel"]);

export function isSafeLinkUrl(url: string): boolean {
  // Browsers drop tab and line breaks anywhere in a URL, and leading controls and spaces.
  const text = url.replace(/[\t\r\n]/g, "");
  let start = 0;
  while (start < text.length && text.charCodeAt(start) <= 32) start += 1;
  const scheme = /^([^/?#:]*):/.exec(text.slice(start));
  return scheme === null || LINK_SCHEMES.has(scheme[1].toLowerCase());
}

/**
 * Whether a request for `url` from the page at `page` stays on the page's own http(s)
 * origin; `data:` and `blob:` URLs and other hosts do not.
 */
export function isOwnOriginUrl(url: string, page: string = window.location.href): boolean {
  try {
    const target = new URL(url, page);
    return /^https?:$/.test(target.protocol) && target.origin === new URL(page).origin;
  } catch { // allow-discard: an unparsable URL names no origin
    return false;
  }
}
