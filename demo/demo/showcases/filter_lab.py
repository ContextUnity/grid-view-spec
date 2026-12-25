"""Faceted filters: option counts recomputed on the server after every change."""

from __future__ import annotations

import inspect
from dataclasses import dataclass

from django.http import HttpRequest
from django.utils.translation import gettext as _
from grid_view_spec import GridViewSpec, validate_spec
from grid_view_spec.types.content import GridViewCard, GridViewCards
from grid_view_spec.types.filters_v2 import (
    GridViewFilter,
    GridViewFilters,
    GridViewFilterState,
)
from grid_view_spec.types.layout import GridViewArea, GridViewLayout
from grid_view_spec.types.table_v2 import (
    GridViewColumn,
    GridViewTable,
    GridViewTablePagination,
)
from grid_view_spec.types.toolbar import GridViewToolbar

from demo.data import get_recent_orders, sum_by
from demo.showcases.example_dashboard import (
    FACET_PARAMS,
    Selections,
    faceted_order_filters,
    filter_orders,
    selected_values,
    status_column,
)
from demo.showcases.shared import DATE, USD, USD_WHOLE

SAMPLE_SIZE = 400
PAGE_SIZE = 12


@dataclass(frozen=True, slots=True)
class FilterLabPage:
    spec: GridViewSpec
    rows: tuple[dict, ...]  # the rows of the current page
    source: str = ""


def build_filter_lab_spec(
    *,
    matching: tuple[dict, ...],
    sample_size: int,
    filters: tuple[GridViewFilter, ...],
    selections: Selections,
    page: int,
) -> GridViewSpec:
    revenue = sum(row["amount"] for row in matching)
    top = sum_by(matching, "category")[:1]
    return GridViewSpec(
        id="filter_lab",
        blocks=(
            GridViewFilters(
                id="filter_lab_filters",
                # ``filters`` already carries a count and a disabled flag per option.
                schema=filters,
                state=GridViewFilterState(values={k: v for k, v in selections.items() if v}),
                target="filter_lab_orders",
                # Any change re-requests the page and swaps this spec, so counts stay in sync.
                facets=True,
            ),
            GridViewToolbar(id="filter_lab_toolbar", filters="filter_lab_filters", target="filter_lab_orders"),
            GridViewCards(
                id="filter_lab_summary",
                cards=(
                    GridViewCard(
                        id="matched",
                        title=_("Matching orders"),
                        value=f"{len(matching):,}",
                        subtitle=_("of the %(total)s most recent orders") % {"total": sample_size},
                    ),
                    GridViewCard(
                        id="revenue",
                        title=_("Matching revenue"),
                        value=USD_WHOLE.format(revenue),
                        subtitle=(
                            _("%(average)s per order on average") % {"average": USD.format(revenue / len(matching))}
                            if matching
                            else _("No orders in this selection")
                        ),
                    ),
                    GridViewCard(
                        id="top_category",
                        title=_("Top category"),
                        value=top[0]["category"] if top else "—",
                        subtitle=(
                            _("%(share)s of matching revenue") % {"share": f"{top[0]['revenue'] / revenue:.0%}"}
                            if top and revenue
                            else _("No orders in this selection")
                        ),
                    ),
                ),
            ),
            GridViewTable(
                id="filter_lab_orders",
                backend="simple",
                striped=True,
                empty_message=_("No orders match the selected filters."),
                columns=(
                    GridViewColumn(id="number", label=_("Order"), field="number"),
                    GridViewColumn(id="date", label=_("Date"), field="date", type="date", date_time_formatter=DATE),
                    GridViewColumn(id="customer", label=_("Customer"), field="customer"),
                    GridViewColumn(id="region", label=_("Region"), field="region"),
                    GridViewColumn(id="category", label=_("Category"), field="category"),
                    GridViewColumn(id="channel", label=_("Channel"), field="channel"),
                    GridViewColumn(
                        id="amount",
                        label=_("Amount"),
                        field="amount",
                        type="currency",
                        align="right",
                        currency_formatter=USD,
                    ),
                    status_column(),
                ),
                pagination=GridViewTablePagination(
                    page=page,
                    page_size=PAGE_SIZE,
                    total=len(matching),
                    mode="fragment",
                    fragment_endpoint="/filters/fragment/",
                    fragment_target="#cm-spec-wrap-filter_lab",
                    fragment_swap="innerHTML",
                ),
            ),
        ),
        layout=GridViewLayout(
            root=GridViewArea(
                id="root",
                blocks=("filter_lab_toolbar", "filter_lab_summary"),
                areas=(GridViewArea(id="filter_lab_card", type="table-card", blocks=("filter_lab_orders",)),),
            )
        ),
    )


def load_filter_lab_page(request: HttpRequest) -> FilterLabPage:
    sample = get_recent_orders(SAMPLE_SIZE)
    selections = {param: selected_values(request, param) for param in FACET_PARAMS}
    matching = filter_orders(sample, selections, "")
    try:
        page = int(request.GET.get("page", 1))
    except ValueError:
        page = 1
    page = min(max(1, page), max(1, -(-len(matching) // PAGE_SIZE)))
    spec = build_filter_lab_spec(
        matching=matching,
        sample_size=len(sample),
        # Exclude-own: each filter is counted with every *other* filter applied.
        filters=faceted_order_filters(sample, selections, ""),
        selections=selections,
        page=page,
    )
    result = validate_spec(spec)
    assert result.ok, [item.message for item in result.diagnostics]
    return FilterLabPage(
        spec=spec,
        rows=matching[(page - 1) * PAGE_SIZE : page * PAGE_SIZE],
        source=inspect.getsource(load_filter_lab_page) + "\n\n" + inspect.getsource(build_filter_lab_spec),
    )
