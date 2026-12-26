# /// script
# requires-python = ">=3.11"
# dependencies = ["grid-view-spec[fastapi,xlsx]", "uvicorn"]
#
# [tool.uv.sources]
# grid-view-spec = { path = "../..", editable = true }
# ///
"""An orders page on FastAPI: search, filter, chart, editing, export, and saved views in SQLite.

Run it with ``uv run demo/fastapi/app.py`` and open http://127.0.0.1:8384/.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Mapping, Sequence
from contextlib import closing
from pathlib import Path
from typing import Annotated

from fastapi.responses import HTMLResponse, RedirectResponse
from grid_view_spec.backends.fastapi import GridView
from grid_view_spec.export.context import ExportContextLike
from grid_view_spec.export.registry import GridViewExportJob, register_xlsx_export
from grid_view_spec.types import (
    GridPrefs,
    GridViewActions,
    GridViewArea,
    GridViewChart,
    GridViewCharts,
    GridViewColumn,
    GridViewExportAction,
    GridViewFilter,
    GridViewFilterOption,
    GridViewFilters,
    GridViewHost,
    GridViewLayout,
    GridViewSearch,
    GridViewSpec,
    GridViewTable,
    GridViewTableEdit,
    GridViewToolbar,
    JsonScalar,
)
from grid_view_spec.types.json import JsonObject

from fastapi import Body, FastAPI, HTTPException, Request, Response
from fastapi import Path as PathParam

STATUSES = ("new", "paid", "shipped")
DATABASE = Path(__file__).with_name("orders.sqlite3")


class SqlitePrefs:
    """Saved column views and searches of each user; needs only the standard library."""

    def __init__(self, path: Path) -> None:
        self.path = path
        with closing(sqlite3.connect(path)) as db, db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS grid_prefs (subject TEXT, grid TEXT, "
                "presets TEXT NOT NULL, searches TEXT NOT NULL, PRIMARY KEY (subject, grid))"
            )

    def get(self, subject_id: str, grid_id: str) -> GridPrefs:
        with closing(sqlite3.connect(self.path)) as db:
            row = db.execute(
                "SELECT presets, searches FROM grid_prefs WHERE subject = ? AND grid = ?",
                (subject_id, grid_id),
            ).fetchone()
        return GridPrefs(json.loads(row[0]), tuple(json.loads(row[1]))) if row else GridPrefs()

    def save(
        self,
        subject_id: str,
        grid_id: str,
        *,
        col_presets: JsonObject | None,
        searches: Sequence[JsonScalar] | None,
    ) -> None:
        """Write the given parts in one statement; None keeps what another tab has saved."""
        presets = None if col_presets is None else json.dumps(col_presets)
        found = None if searches is None else json.dumps(list(searches))
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute(
                "INSERT INTO grid_prefs VALUES (?1, ?2, coalesce(?3, '{}'), coalesce(?4, '[]')) "
                "ON CONFLICT (subject, grid) DO UPDATE SET "
                "presets = coalesce(?3, presets), searches = coalesce(?4, searches)",
                (subject_id, grid_id, presets, found),
            )


def create_app(database: Path = DATABASE) -> FastAPI:
    with closing(sqlite3.connect(database)) as db, db:
        db.execute(
            "CREATE TABLE IF NOT EXISTS orders (id INTEGER PRIMARY KEY, customer TEXT, status TEXT, amount INTEGER)"
        )
        if not db.execute("SELECT 1 FROM orders").fetchone():
            samples = [("Ada", "new", 120), ("Bob", "paid", 85), ("Cleo", "shipped", 240)]
            db.executemany("INSERT INTO orders (customer, status, amount) VALUES (?, ?, ?)", samples)

    def load_orders(query: Mapping[str, str]) -> list[JsonObject]:
        status = query.get("status", "")
        with closing(sqlite3.connect(database)) as db:
            db.row_factory = sqlite3.Row
            found = db.execute("SELECT * FROM orders WHERE ?1 = '' OR status = ?1 ORDER BY id", (status,))
            return [dict(row) for row in found]

    def orders_spec(rows: Sequence[JsonObject]) -> GridViewSpec:
        options = tuple(GridViewFilterOption(value=name, label=name.title()) for name in STATUSES)
        status = GridViewFilter(id="status", label="Status", param="status", type="select", options=options)
        export = GridViewExportAction(id="xlsx", label="Excel", format="xlsx")
        columns = (
            GridViewColumn(id="customer", label="Customer", sortable=True),
            GridViewColumn(id="status", label="Status", sortable=True),
            GridViewColumn(id="amount", label="Amount", type="number", sortable=True, editable=True),
        )
        return GridViewSpec(
            id="orders",
            title="Orders",
            blocks=(
                GridViewFilters(id="filters", schema=(status,)),
                GridViewActions(id="files", items=(export,)),
                GridViewToolbar(
                    id="toolbar",
                    target="records",
                    filters="filters",
                    actions="files",
                    search=GridViewSearch(saved=True),
                ),
                GridViewCharts(
                    id="charts",
                    charts=(GridViewChart(id="sum", type="bar", x="customer", y=("amount",), data=tuple(rows)),),
                ),
                GridViewTable(
                    id="records",
                    columns=columns,
                    settings=("modal",),
                    edit=GridViewTableEdit(commit_endpoint="/orders/{id}"),
                ),
            ),
            layout=GridViewLayout(root=GridViewArea(id="root", blocks=("toolbar", "charts", "records"))),
        )

    def export_orders(_host: GridViewHost, ctx: ExportContextLike) -> GridViewExportJob:
        rows = load_orders(ctx.query)
        return GridViewExportJob(spec=orders_spec(rows), rows=rows, table_id="records")

    def current_user(request: Request) -> str | None:
        """Your own sign-in belongs here; this example trusts a cookie that anyone can write."""
        return request.cookies.get("user") or None

    def guard(request: Request) -> bool:
        return current_user(request) is not None

    register_xlsx_export("orders", export_orders)
    app = FastAPI()
    grid = GridView(app, guard=guard, current_user=current_user, preferences=SqlitePrefs(database))

    @app.get("/", response_class=HTMLResponse)
    def orders(request: Request) -> Response:
        if current_user(request) is None:
            # First the user, then the page: it holds the saved views of that user.
            answer = RedirectResponse(request.url)
            answer.set_cookie("user", "ada", httponly=True, samesite="lax")
            return answer
        rows = load_orders(request.query_params)
        return grid.page(request, spec=orders_spec(rows), rows=rows)

    @app.post("/orders/{order_id}")
    def save_order(
        request: Request,
        order_id: Annotated[int, PathParam(ge=1, lt=2**63)],
        values: Annotated[dict[str, object], Body(embed=True)],
    ) -> dict[str, object]:
        if current_user(request) is None:
            raise HTTPException(403, "Sign in to edit orders")
        amount = str(values.get("amount", ""))
        if not amount.isdecimal() or len(amount) > 7 or int(amount) > 1_000_000:
            raise HTTPException(400, "The amount is a whole number up to 1,000,000")
        with closing(sqlite3.connect(database)) as db, db:
            changed = db.execute("UPDATE orders SET amount = ? WHERE id = ?", (int(amount), order_id)).rowcount
        if not changed:
            raise HTTPException(404, "There is no such order")
        return {"status": "ok", "row": {"id": order_id, "amount": int(amount)}}

    return app


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(create_app(), port=8384)
