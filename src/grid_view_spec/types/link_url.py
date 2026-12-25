"""Which URLs a spec may carry. The TypeScript owner is ``frontend/src/grid-view/link-url.ts``."""

from __future__ import annotations

import re

_LINK_SCHEMES = frozenset({"http", "https", "mailto", "tel"})
# Browsers drop tab and line breaks anywhere in a URL, and leading controls and spaces.
_DROPPED = str.maketrans("", "", "\t\r\n")
_LEADING = "".join(map(chr, range(33)))
_SCHEME = re.compile(r"([^/?#:]*):")


def _as_browser_reads(url: str) -> str:
    return url.translate(_DROPPED).lstrip(_LEADING)


def is_safe_link_url(url: str) -> bool:
    """Return ``True`` for a URL without a scheme, or with an allowed one."""
    scheme = _SCHEME.match(_as_browser_reads(url))
    return scheme is None or scheme.group(1).lower() in _LINK_SCHEMES


def is_same_site_url(url: str) -> bool:
    """Return ``True`` for a URL that stays on the site that serves the page.

    Absolute URLs (any scheme) and protocol-relative ones are not: browsers read a backslash
    as a slash, so ``/\\host`` and ``\\\\host`` name another host like ``//host``.
    """
    text = _as_browser_reads(url).replace("\\", "/")
    return _SCHEME.match(text) is None and not text.startswith("//")


def is_same_site_row_url(template: str) -> bool:
    """Whether a row endpoint stays on this site whatever fills its ``{id}``.

    A row without an id fills ``""``, turning ``/{id}/host`` into ``//host``; a
    letter in ``{id}:`` makes a scheme.
    """
    return all(is_same_site_url(template.replace("{id}", value)) for value in ("", "a"))
