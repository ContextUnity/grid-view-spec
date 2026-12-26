"""Pluggable PDF backends (HTML → bytes)."""

from __future__ import annotations

from collections.abc import Callable
from typing import Protocol

# Gets an address and returns a ``weasyprint.urls.URLFetcherResponse``.
UrlFetcher = Callable[[str], object]


class PdfBackend(Protocol):
    def render_html(self, html: str, *, url_fetcher: UrlFetcher | None = None) -> bytes: ...


class WeasyPrintBackend(PdfBackend):
    def render_html(self, html: str, *, url_fetcher: UrlFetcher | None = None) -> bytes:
        import weasyprint
        from weasyprint.urls import URLFetcher

        def fetch(url: str) -> object:
            # Not ``allowed_protocols=("data",)``: WeasyPrint 68.0 then refuses every data: address.
            if url[:5].lower() == "data:":
                return URLFetcher()(url)
            if url_fetcher is None:  # WeasyPrint's own fetcher reads local files and any server
                raise ValueError("only data: addresses load without a url_fetcher")
            return url_fetcher(url)

        pdf_bytes = weasyprint.HTML(string=html, url_fetcher=fetch).write_pdf()
        if pdf_bytes is None:
            msg = "WeasyPrint write_pdf() returned no bytes"
            raise RuntimeError(msg)
        return pdf_bytes


def get_pdf_backend(name: str = "weasyprint") -> PdfBackend:
    if name != "weasyprint":
        raise ValueError(f"unknown PDF engine {name!r}; known engines: weasyprint")
    return WeasyPrintBackend()
