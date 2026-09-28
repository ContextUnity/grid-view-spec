"""A filter-first, faceted screen — deliberately not another data table."""

from __future__ import annotations

from dataclasses import dataclass

from django.http import HttpRequest
from grid_view_spec import GridViewSpec, validate_spec
from grid_view_spec.types.content import GridViewCard, GridViewCards, GridViewContent
from grid_view_spec.types.filters_v2 import (
    GridViewFilter,
    GridViewFilterOption,
    GridViewFilters,
    GridViewFilterState,
)
from grid_view_spec.types.layout import GridViewArea, GridViewLayout
from grid_view_spec.types.table_v2 import GridViewColumn, GridViewTable
from grid_view_spec.types.toolbar import GridViewToolbar

from demo.data import get_sales, group_sales_by_region


@dataclass(frozen=True, slots=True)
class FilterLabPage:
    spec: GridViewSpec
    rows: tuple[dict, ...]


def _values(request: HttpRequest, name: str) -> tuple[str, ...]:
    return tuple(
        value
        for item in request.GET.getlist(name)
        for value in item.split(",")
        if value
    )


def load_filter_lab_page(request: HttpRequest) -> FilterLabPage:
    all_rows = tuple(get_sales())
    regions = _values(request, "region")
    statuses = _values(request, "status")
    rows = tuple(
        row
        for row in all_rows
        if (not regions or row["region"] in regions)
        and (not statuses or row["status"] in statuses)
    )
    state: dict[str, object] = {}
    if regions:
        state["region"] = regions
    if statuses:
        state["status"] = statuses
    region_options = tuple(
        GridViewFilterOption(
            value=region,
            label=region,
            count=sum(
                row["region"] == region
                and (not statuses or row["status"] in statuses)
                for row in all_rows
            ),
        )
        for region in ("West", "East", "South", "North")
    )
    status_options = tuple(
        GridViewFilterOption(
            value=status,
            label=status.title(),
            count=sum(
                row["status"] == status
                and (not regions or row["region"] in regions)
                for row in all_rows
            ),
        )
        for status in ("shipped", "pending")
    )
    revenue = sum(float(row["amount"]) for row in rows)
    active_regions = ", ".join(item["region"] for item in group_sales_by_region(list(rows))) or "None"
    avg_order_text = f"Average ₴{revenue / len(rows):,.0f} per order" if rows else "No orders matching"
    regions_count = len(group_sales_by_region(list(rows)))
    spec = GridViewSpec(
        id="filter_lab",
        blocks=(
            GridViewContent(
                id="filter_lab_intro",
                role="callout",
                tone="info",
                body="Select one or more Regions and Statuses above. Filters apply automatically (with a 350ms debounce) via HTMX, dynamically updating the KPI cards and data table based on the active selection.",
            ),
            GridViewToolbar(
                id="filter_lab_toolbar",
                filters="filter_lab_filters",
                target="filter_lab_preview",
            ),
            GridViewFilters(
                id="filter_lab_filters",
                schema=(
                    GridViewFilter(
                        id="region", label="Region", param="region", type="multiselect", options=region_options
                    ),
                    GridViewFilter(
                        id="status", label="Status", param="status", type="multiselect", options=status_options
                    ),
                ),
                state=GridViewFilterState(values=state),
                target="filter_lab_preview",
                fragment_endpoint="/filters/fragment/",
                fragment_target="#cm-spec-wrap-filter_lab",
                fragment_swap="innerHTML",
                facets=True,
            ),
            GridViewCards(
                id="filter_lab_results",
                cards=(
                    GridViewCard(id="matched", title="Matching orders", value=str(len(rows)), subtitle=f"{len(rows)} of {len(all_rows)} total records"),
                    GridViewCard(id="revenue", title="Matching revenue", value=f"₴{revenue:,.0f}", subtitle=avg_order_text),
                    GridViewCard(id="coverage", title="Regions represented", value=active_regions, subtitle=f"{regions_count} of 4 regions active"),
                ),
            ),
            GridViewTable(
                id="filter_lab_preview",
                backend="simple",
                columns=(
                    GridViewColumn(id="id", label="Order", field="id", type="number"),
                    GridViewColumn(id="region", label="Region", field="region"),
                    GridViewColumn(id="status", label="Status", field="status", renderer="badge"),
                    GridViewColumn(id="amount", label="Amount", field="amount", type="currency", align="right"),
                ),
                empty_message="No orders match the selected filters.",
                striped=True,
            ),
        ),
        layout=GridViewLayout(
            root=GridViewArea(
                id="root",
                blocks=("filter_lab_intro", "filter_lab_toolbar", "filter_lab_results", "filter_lab_preview"),
            )
        ),
    )
    result = validate_spec(spec)
    assert result.ok, [item.message for item in result.diagnostics]
    return FilterLabPage(spec=spec, rows=rows)
