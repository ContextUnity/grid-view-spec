"""Chart runtime bind builders and semantic data resolution."""

from __future__ import annotations

from collections.abc import Iterator, Sequence

from grid_view_spec.types.chart_server import (
    ChartPaletteColor,
    ChartRuntimeConfig,
    ChartSpec,
    ChartType,
    KpiAggregate,
    SeriesSpec,
)
from grid_view_spec.types.chart_wire import (
    ChartBindDict,
    ChartOverlayDict,
    ChartSeriesPointDict,
    ChartSliceDict,
    ResolvedChartData,
    SeriesBindDict,
)
from grid_view_spec.types.json import RowDict
from grid_view_spec.types.numbers import read_float

__all__ = [
    "aggregate_grouped",
    "build_chart_runtime",
    "resolve_chart_data",
]


def build_chart_runtime(spec: ChartSpec, rows: Sequence[RowDict]) -> ChartRuntimeConfig:
    row_list = list(rows)
    bind = _build_bind(spec, row_list)
    runtime = ChartRuntimeConfig(
        id=spec.id,
        chart_type=spec.chart_type.value,
        height=spec.height,
        data_source=spec.data_source.value,
        bind=bind,
        title=spec.title,
        overlay=spec.overlay,
        echarts_theme=spec.echarts_theme,
    )
    return runtime


def resolve_chart_data(
    spec: ChartSpec, rows: Sequence[RowDict], locale: str = ""
) -> ResolvedChartData:
    """Normalize ``ChartSpec`` + rows into categories, series, or pie slices.

    ``locale`` is that of numbers that the rows hold as text.
    """
    row_list = [_with_numbers(row, spec, locale) for row in rows]
    overlay = spec.overlay.to_dict() if spec.overlay is not None else None

    if spec.chart_type in (ChartType.PIE, ChartType.DONUT):
        return _resolve_pie_or_donut(spec, row_list, overlay)

    if spec.series:
        return _resolve_series_chart(spec, row_list, overlay)

    if spec.group_by:
        return _resolve_grouped_chart(spec, row_list, overlay)

    return _resolve_simple_value_chart(spec, row_list, overlay)


def _with_numbers(row: RowDict, spec: ChartSpec, locale: str) -> RowDict:
    keys = (spec.value_key or "value", *(series.key for series in spec.series))
    texts = [key for key in keys if isinstance(row.get(key), str)]
    return {**row, **{key: read_float(row[key], locale) for key in texts}} if texts else row


def _positive_rows(rows: Sequence[RowDict], value_key: str) -> Iterator[tuple[RowDict, float]]:
    """Rows that can form a slice, with their parsed value."""
    for row in rows:
        value = read_float(row.get(value_key))
        if value is not None and value > 0:
            yield row, value


def _resolve_pie_or_donut(
    spec: ChartSpec,
    rows: Sequence[RowDict],
    overlay: ChartOverlayDict | None,
) -> ResolvedChartData:
    label_key = spec.label_key or "label"
    value_key = spec.value_key or "value"
    slices: list[ChartSliceDict] = []
    if spec.group_by:
        totals: dict[str, float] = {}
        for row, value in _positive_rows(rows, value_key):
            label = str(row.get(spec.group_by, ""))
            totals[label] = totals.get(label, 0.0) + value
        for slice_index, (label, value) in enumerate(totals.items()):
            slices.append(
                ChartSliceDict(
                    label=label,
                    value=value,
                    color=ChartPaletteColor.cycle(slice_index).value,
                )
            )
        return ResolvedChartData(
            chartType=spec.chart_type.value,
            categories=[],
            series=[],
            slices=slices,
            overlay=overlay,
        )
    for slice_index, (row, value) in enumerate(_positive_rows(rows, value_key)):
        color = row.get("color")
        slice_color = (
            color
            if isinstance(color, str) and color
            else ChartPaletteColor.cycle(slice_index).value
        )
        slices.append(
            ChartSliceDict(label=str(row.get(label_key, "")), value=value, color=slice_color)
        )
    return ResolvedChartData(
        chartType=spec.chart_type.value,
        categories=[],
        series=[],
        slices=slices,
        overlay=overlay,
    )


def _category_result(
    spec: ChartSpec,
    categories: list[str],
    series: list[ChartSeriesPointDict],
    overlay: ChartOverlayDict | None,
) -> ResolvedChartData:
    return ResolvedChartData(
        chartType=spec.chart_type.value,
        categories=categories,
        series=series,
        slices=[],
        overlay=overlay,
    )


def _group_totals(
    rows: Sequence[RowDict], group_by: str, value_key: str, aggregate: KpiAggregate
) -> dict[str, float]:
    return {
        str(item["label"]): read_float(item["value"]) or 0.0
        for item in aggregate_grouped(rows, group_by, value_key, aggregate)
    }


def _resolve_series_chart(
    spec: ChartSpec,
    rows: Sequence[RowDict],
    overlay: ChartOverlayDict | None,
) -> ResolvedChartData:
    if spec.group_by:
        return _resolve_grouped_series_chart(spec, rows, spec.group_by, overlay)
    category_key = spec.x_key or "label"
    categories = [str(row.get(category_key, "")) for row in rows]
    series: list[ChartSeriesPointDict] = []
    for series_spec in spec.series:
        values: list[float] = []
        for row in rows:
            packages_loss = (
                spec.tooltip_kind == "packages"
                and series_spec.key == "included"
                and row.get("_loss_mode")
            )
            if packages_loss:
                values.append(0.0)
                continue
            parsed = read_float(row.get(series_spec.key))
            values.append(0.0 if parsed is None else parsed)
        series.append(
            ChartSeriesPointDict(
                name=series_spec.label or series_spec.key,
                values=values,
                color=series_spec.color,
            )
        )
    return _category_result(spec, categories, series, overlay)


def _resolve_grouped_chart(
    spec: ChartSpec,
    rows: Sequence[RowDict],
    overlay: ChartOverlayDict | None,
) -> ResolvedChartData:
    group_by = spec.group_by or "label"
    value_key = spec.value_key or "value"
    totals = _group_totals(rows, group_by, value_key, spec.aggregate)
    values = list(totals.values())
    series = [ChartSeriesPointDict(name=value_key, values=values, color=None)]
    return _category_result(spec, list(totals), series, overlay)


def _resolve_simple_value_chart(
    spec: ChartSpec,
    rows: Sequence[RowDict],
    overlay: ChartOverlayDict | None,
) -> ResolvedChartData:
    category_key = spec.x_key or "label"
    value_key = spec.value_key or "value"
    categories = [str(row.get(category_key, "")) for row in rows]
    values: list[float] = []
    for row in rows:
        parsed = read_float(row.get(value_key))
        values.append(0.0 if parsed is None else parsed)
    return _category_result(
        spec, categories, [ChartSeriesPointDict(name=value_key, values=values, color=None)], overlay
    )


def _pie_bind(spec: ChartSpec, rows: list[RowDict]) -> ChartBindDict:
    bind = ChartBindDict(
        labelKey=spec.label_key or "label",
        valueKey=spec.value_key or "value",
        rows=rows,
    )
    if spec.group_by:
        bind["groupBy"] = spec.group_by
    if spec.pie_variant:
        bind["pieVariant"] = spec.pie_variant
    return bind


def _series_bind(spec: ChartSpec, rows: list[RowDict]) -> ChartBindDict:
    bind = ChartBindDict(
        xKey=spec.x_key,
        series=[_series_dict(series) for series in spec.series],
        rows=rows,
    )
    if spec.group_by:
        bind["groupBy"] = spec.group_by
        bind["aggregate"] = spec.aggregate.value
    if spec.orientation:
        bind["orientation"] = spec.orientation
    if spec.stacked:
        bind["stacked"] = True
    if spec.tooltip_kind:
        bind["tooltipKind"] = spec.tooltip_kind
    if spec.y_axis_format:
        bind["yAxisFormat"] = spec.y_axis_format
    if spec.y_axis_symbol:
        bind["yAxisSymbol"] = spec.y_axis_symbol
    return bind


def _build_bind(spec: ChartSpec, rows: Sequence[RowDict]) -> ChartBindDict:
    row_list = list(rows)
    if spec.chart_type in (ChartType.PIE, ChartType.DONUT):
        return _pie_bind(spec, row_list)

    if spec.series:
        return _series_bind(spec, row_list)

    if spec.group_by:
        return ChartBindDict(
            groupBy=spec.group_by,
            valueKey=spec.value_key or "value",
            aggregate=spec.aggregate.value,
            rows=row_list,
        )

    return ChartBindDict(
        xKey=spec.x_key,
        valueKey=spec.value_key or "value",
        aggregate=spec.aggregate.value,
        rows=row_list,
    )


def _resolve_grouped_series_chart(
    spec: ChartSpec,
    rows: Sequence[RowDict],
    group_by: str,
    overlay: ChartOverlayDict | None,
) -> ResolvedChartData:
    """One category per ``group_by`` value; each series aggregates its own key."""
    categories = list(dict.fromkeys(str(row.get(group_by, "")) for row in rows))
    series: list[ChartSeriesPointDict] = []
    for series_spec in spec.series:
        totals = _group_totals(rows, group_by, series_spec.key, spec.aggregate)
        series.append(
            ChartSeriesPointDict(
                name=series_spec.label or series_spec.key,
                values=[totals.get(category, 0.0) for category in categories],
                color=series_spec.color,
            )
        )
    return _category_result(spec, categories, series, overlay)


def _series_dict(series: SeriesSpec) -> SeriesBindDict:
    payload: SeriesBindDict = SeriesBindDict(key=series.key)
    if series.label:
        payload["label"] = series.label
    if series.color:
        payload["color"] = series.color
    if series.series_type:
        payload["seriesType"] = series.series_type
    return payload


def aggregate_grouped(
    rows: Sequence[RowDict],
    group_by: str,
    value_key: str,
    aggregate: KpiAggregate = KpiAggregate.SUM,
) -> list[RowDict]:
    buckets: dict[str, list[float]] = {}
    for row in rows:
        label = str(row.get(group_by, ""))
        parsed = read_float(row.get(value_key))
        if parsed is None:
            continue
        buckets.setdefault(label, []).append(parsed)

    result: list[RowDict] = []
    for label, values in buckets.items():
        if aggregate == KpiAggregate.COUNT:
            value: float | int = len(values)
        elif aggregate == KpiAggregate.AVG:
            value = sum(values) / len(values) if values else 0
        elif aggregate == KpiAggregate.MIN:
            value = min(values) if values else 0
        elif aggregate == KpiAggregate.MAX:
            value = max(values) if values else 0
        else:
            value = sum(values)
        result.append({"label": label, "value": value})
    return result
