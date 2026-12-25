"""Shipped label text for hosts without their own translation machinery."""

from __future__ import annotations

from functools import lru_cache
from gettext import NullTranslations, translation
from pathlib import Path

_LOCALE_DIR = Path(__file__).resolve().parents[1] / "locale"


@lru_cache(maxsize=32)
def _catalog(locale: str) -> NullTranslations:
    # gettext itself tries "uk" for "uk_UA"; a key missing there falls through to English.
    languages = [locale.replace("-", "_").lower(), "en"]
    return translation("django", localedir=_LOCALE_DIR, languages=languages)


def shipped_text(locale: str, key: str) -> str:
    """Return the shipped text of ``key`` in ``locale``, its base language, or English."""
    return _catalog(locale).gettext(key)
