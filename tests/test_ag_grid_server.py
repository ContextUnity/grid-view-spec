"""Tests for AG-Grid infinite-model server helpers."""

from django.contrib.auth.models import User
from django.core.exceptions import BadRequest
from django.test import RequestFactory, TestCase

from grid_view_spec.backends.django.ag_grid.server import (
    apply_grid_filters,
    apply_grid_sort,
    parse_infinite_params,
)
from grid_view_spec.backends.django.models import GridPreference


class ParseInfiniteParamsTests(TestCase):
    def test_defaults(self):
        request = RequestFactory().get("/api/grid/")
        params = parse_infinite_params(request)
        self.assertEqual(params.start_row, 0)
        self.assertEqual(params.end_row, 100)
        self.assertEqual(params.search_query, "")
        self.assertEqual(params.visible_cols, ())
        self.assertEqual(params.filters, {})
        self.assertEqual(params.sort_model, [])

    def test_full_query_string(self):
        request = RequestFactory().get(
            "/api/grid/",
            {
                "startRow": "50",
                "endRow": "150",
                "q": "test",
                "cols": "name,status",
                "filters": '{"name":{"filterType":"text","type":"contains","filter":"abc"}}',
                "sort": '[{"colId":"name","sort":"desc"}]',
                "action": "dictionary",
                "field": "status",
            },
        )
        params = parse_infinite_params(request)
        self.assertEqual(params.start_row, 50)
        self.assertEqual(params.end_row, 150)
        self.assertEqual(params.search_query, "test")
        self.assertEqual(params.visible_cols, ("name", "status"))
        self.assertIn("name", params.filters)
        self.assertEqual(params.sort_model[0]["colId"], "name")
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
            {"sort": "{}"},
            {"sort": "[1]"},
            {"startRow": "abc"},
            {"endRow": "1.5"},
            {"startRow": "-1"},
            {"startRow": "5", "endRow": "4"},
            {"endRow": "1001"},
            {"startRow": "2147483600", "endRow": "2147483648"},
        ):
            with self.subTest(param=str(query)[:60]), self.assertRaises(BadRequest):
                parse_infinite_params(RequestFactory().get("/api/grid/", query))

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
                params = parse_infinite_params(request, max_page_size=limit)
                self.assertEqual(params.end_row - params.start_row, rows)


class ApplyGridHelpersTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="gridtest", password="x")
        GridPreference.objects.create(user=self.user, grid_id="zebra", col_presets={}, searches=[])
        GridPreference.objects.create(user=self.user, grid_id="alpha", col_presets={}, searches=[])

    def test_text_contains(self):
        qs = GridPreference.objects.filter(user=self.user)
        filtered = apply_grid_filters(
            qs,
            {"grid_id": {"filterType": "text", "type": "contains", "filter": "lph"}},
            {"grid_id": "grid_id"},
        )
        self.assertEqual(filtered.count(), 1)
        first = filtered.first()
        assert first is not None
        self.assertEqual(first.grid_id, "alpha")

    def test_set_filter(self):
        qs = GridPreference.objects.filter(user=self.user)
        filtered = apply_grid_filters(
            qs,
            {"grid_id": {"values": ["zebra"]}},
            {"grid_id": "grid_id"},
        )
        self.assertEqual(filtered.count(), 1)
        first = filtered.first()
        assert first is not None
        self.assertEqual(first.grid_id, "zebra")

    def test_set_filter_empty_mode(self):
        GridPreference.objects.create(user=self.user, grid_id="", col_presets={}, searches=[])
        qs = GridPreference.objects.filter(user=self.user)
        filtered = apply_grid_filters(
            qs,
            {"grid_id": {"mode": "empty"}},
            {"grid_id": "grid_id"},
        )
        self.assertEqual(filtered.count(), 1)
        first = filtered.first()
        assert first is not None
        self.assertEqual(first.grid_id, "")

    def test_set_filter_non_empty_mode(self):
        GridPreference.objects.create(user=self.user, grid_id="", col_presets={}, searches=[])
        qs = GridPreference.objects.filter(user=self.user)
        filtered = apply_grid_filters(
            qs,
            {"grid_id": {"mode": "non_empty"}},
            {"grid_id": "grid_id"},
        )
        ids = set(filtered.values_list("grid_id", flat=True))
        self.assertEqual(ids, {"alpha", "zebra"})

    def test_sort_ascending(self):
        qs = GridPreference.objects.filter(user=self.user)
        sorted_qs = apply_grid_sort(
            qs,
            [{"colId": "grid_id", "sort": "asc"}],
            {"grid_id": "grid_id"},
            tie_breaker="id",
        )
        ids = list(sorted_qs.values_list("grid_id", flat=True))
        self.assertEqual(ids, ["alpha", "zebra"])
