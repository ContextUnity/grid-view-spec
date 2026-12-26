from collections.abc import Mapping

class URLFetcherResponse:
    def __init__(
        self, url: str, body: str | bytes, headers: Mapping[str, str] | None = None
    ) -> None: ...

class URLFetcher:
    def __init__(self) -> None: ...
    def __call__(self, url: str) -> URLFetcherResponse: ...
