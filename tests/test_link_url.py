"""The link and same-site URL rules, shared with the browser through one fixture."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from grid_view_spec.types.link_url import is_safe_link_url, is_same_site_row_url, is_same_site_url
from grid_view_spec.types.wire import is_object_list, is_wire_mapping

_FIXTURE = Path(__file__).parent / "fixtures/link_url_conformance.json"


def _cases() -> list[tuple[str, bool, bool]]:
    raw: object = json.loads(_FIXTURE.read_text(encoding="utf-8"))
    assert is_object_list(raw)
    cases: list[tuple[str, bool, bool]] = []
    for row in raw:
        assert is_wire_mapping(row)
        url, safe, same_site = row["url"], row["safe"], row["same_site"]
        assert isinstance(url, str) and isinstance(safe, bool) and isinstance(same_site, bool)
        cases.append((url, safe, same_site))
    return cases


@pytest.mark.parametrize(("url", "safe", "same_site"), _cases())
def test_link_url_conformance(url: str, safe: bool, same_site: bool) -> None:
    assert is_safe_link_url(url) is safe
    assert is_same_site_url(url) is same_site
    assert is_same_site_row_url(url) is same_site
