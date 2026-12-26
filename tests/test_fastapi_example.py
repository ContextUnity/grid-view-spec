"""The FastAPI example of the documentation over HTTP."""

from __future__ import annotations

import json
from collections.abc import Iterator
from importlib.util import module_from_spec, spec_from_file_location
from io import BytesIO
from pathlib import Path

import pytest
from fastapi import FastAPI
from openpyxl import load_workbook
from starlette.testclient import TestClient

EXAMPLE = Path(__file__).resolve().parents[1] / "demo/fastapi/app.py"


def _client(database: Path, user: str = "") -> TestClient:
    spec = spec_from_file_location("fastapi_example", EXAMPLE)
    assert spec is not None and spec.loader is not None
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    app: object = module.create_app(database)
    assert isinstance(app, FastAPI)
    return TestClient(app, base_url="http://localhost", cookies={"user": user} if user else {})


@pytest.fixture
def database(tmp_path: Path) -> Iterator[Path]:
    from grid_view_spec.export.registry import clear_xlsx_exports

    yield tmp_path / "orders.sqlite3"
    clear_xlsx_exports()


def test_the_page_loads_its_assets_filters_and_exports_the_same_rows(database: Path) -> None:
    client = _client(database, "ada")
    page = client.get("/")
    assert page.status_code == 200
    assert all(name in page.text for name in ("Ada", "Bob", "Cleo", "gridviewspec-charts"))
    assert client.get("/grid/static/gridviewspec.min.js").status_code == 200
    assert "Bob" not in client.get("/?status=new").text
    export = client.get("/grid/export/xlsx/?builder=orders&status=paid")
    sheet = load_workbook(BytesIO(export.content)).active
    assert sheet is not None
    text = json.dumps([[str(cell) for cell in row] for row in sheet.values])
    assert "Bob" in text and "Ada" not in text
    export = client.get("/grid/export/xlsx/?builder=orders&q=cle")
    found = load_workbook(BytesIO(export.content)).active
    assert found is not None
    text = json.dumps([[str(cell) for cell in row] for row in found.values])
    assert "Cleo" in text and "Bob" not in text
    assert 'value="cle"' in client.get("/?q=cle").text
    assert _client(database).get("/grid/export/xlsx/?builder=orders").status_code == 403


def test_an_edit_is_checked_and_stored(database: Path) -> None:
    client = _client(database, "ada")

    def save(order: int, amount: object) -> int:
        return client.post(f"/orders/{order}", json={"values": {"amount": amount}}).status_code

    assert [save(1, 700), save(99, 1), save(10**20, 1)] == [200, 404, 422]
    assert {save(1, bad) for bad in ("-1", "x", "", None, 5.5, "9" * 5000)} == {400}
    assert "700" in client.get("/").text
    client.cookies.clear()
    assert save(1, 5) == 403


def test_saved_views_survive_a_restart_and_belong_to_one_user(database: Path) -> None:
    client = _client(database, "ada")
    view = {"Wide": [{"colId": "customer", "width": 300}]}
    for part in ({"searches": ["ada"]}, {"colPresets": view}):
        answer = client.post("/grid/preferences/", json={"grid_id": "records", **part})
        assert answer.json() == {"status": "ok"}
    page = _client(database, "ada").get("/").text
    assert "Wide" in page and "[&#34;ada&#34;]" in page
    assert "Wide" not in _client(database, "bob").get("/").text
    # A first visit gets the user before the page, so its next save starts from the stored values.
    first = _client(database)
    assert first.get("/", follow_redirects=False).status_code == 307
    assert "Wide" in first.get("/").text
