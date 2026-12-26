"""Tests for AG-Grid infinite-model server helpers."""

from django.core.exceptions import BadRequest
from django.test import RequestFactory, TestCase

from grid_view_spec.backends.django.ag_grid import parse_infinite_params
from grid_view_spec.search.plan import QueryPlan
from grid_view_spec.types import GridViewColumn, GridViewTable

TABLE = GridViewTable(
    id="grid",
    columns=(
        GridViewColumn(id="name", label="Name"),
        GridViewColumn(id="status", label="Status"),
        GridViewColumn(id="cost", label="Cost", type="number"),
        GridViewColumn(id="a", label="A"),
    ),
)


class ParseInfiniteParamsTests(TestCase):
    def test_defaults(self):
        request = RequestFactory().get("/api/grid/")
        params = parse_infinite_params(request, TABLE)
        self.assertEqual(params.start_row, 0)
        self.assertEqual(params.end_row, 100)
        self.assertEqual(params.visible_cols, ())
        self.assertEqual(params.plan, QueryPlan(locale="en-us"))

    def test_full_query_string(self):
        request = RequestFactory().get(
            "/api/grid/",
            {
                "startRow": "50",
                "endRow": "150",
                "q": "test",
                "cols": "name,status",
                "filters": '{"name":{"filterType":"text","type":"contains","filter":"abc"}}',
                "sort": '[{"colId":"name","sort":"desc"},{"colId":"cost","sort":"asc"}]',
                "action": "dictionary",
                "field": "status",
            },
        )
        params = parse_infinite_params(request, TABLE)
        self.assertEqual(params.start_row, 50)
        self.assertEqual(params.end_row, 150)
        self.assertEqual(params.visible_cols, ("name", "status"))
        column_filter, search = params.plan.filters
        self.assertEqual((column_filter.column_id, search.column_id), ("name", ""))
        # the search box looks where the user looks
        self.assertEqual([col.id for col in search.alternatives[0][0].columns], ["name", "status"])
        sort = [(entry.column.id, entry.descending) for entry in params.plan.sort]
        self.assertEqual(sort, [("name", True), ("cost", False)])
        self.assertEqual(params.action, "dictionary")
        self.assertEqual(params.action_field, "status")

    def test_malformed_params_are_bad_requests(self):
        for query in (
            {"filters": "{"},
            {"filters": "[]"},
            {"filters": '{"a":' * 200_000},
            {"filters": '{"a": ' + "9" * 5000 + "}"},
            {"filters": '{"a": ' + "[" * 200 + "]" * 200 + "}"},
            {"filters": '{"a": NaN}'},
            {"filters": '{"a": 1e999}'},
            {"sort": '[{"a": ' + "[" * 200 + "]" * 200 + "}]"},
            {"sort": "["},
            {"filters": '{"name": {"values": [{"a": 1}]}}'},
            {"filters": '{"name": {"filterType": "cm-expr", "expr": 5}}'},
            {"filters": '{"name": {"filterType": "text", "filter": {"a": 1}}}'},
            {"filters": '{"name": ["zebra"]}'},
            {"sort": "[1]"},
            {"startRow": "abc"},
            {"endRow": "1.5"},
            {"startRow": "-1"},
            {"startRow": "5", "endRow": "4"},
            {"endRow": "1001"},
            {"startRow": "2147483600", "endRow": "2147483648"},
        ):
            with self.subTest(param=str(query)[:60]), self.assertRaises(BadRequest):
                parse_infinite_params(RequestFactory().get("/api/grid/", query), TABLE)

    def test_limits_of_the_row_range(self):
        for query, limit, rows in (
            ({"startRow": "7", "endRow": "7"}, 1000, 0),
            ({"startRow": "5", "endRow": "1005"}, 1000, 1000),
            ({"startRow": "2147483600", "endRow": "2147483647"}, 1000, 47),
            ({"startRow": "200"}, 1000, 100),
            ({"endRow": "5000"}, 5000, 5000),
        ):
            with self.subTest(param=str(query)):
                request = RequestFactory().get("/api/grid/", query)
                params = parse_infinite_params(request, TABLE, max_page_size=limit)
                self.assertEqual(params.end_row - params.start_row, rows)
