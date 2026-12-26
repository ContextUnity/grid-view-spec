"""Framework-agnostic GridViewSpec renderer core."""

from __future__ import annotations

import html
import json
from collections.abc import Callable, Mapping, Sequence
from dataclasses import replace
from typing import Literal, overload

from grid_view_spec.render.action_urls import (
    action_href,
    confirm_config_json,
    export_action_href,
    pagination_fragment_href,
    pagination_page_href,
    pagination_page_size_fragment_href,
    pagination_page_size_href,
)
from grid_view_spec.render.ag_grid import ag_grid_spec_config_json
from grid_view_spec.render.bind import (
    currency_parts,
    date_text,
    format_kpi_value,
    kpi_block_rows,
    resolve_kpi_value,
    tone_class,
    with_currency_default,
)
from grid_view_spec.render.block_registry import (
    AG_GRID_PLUGINS_BUNDLE_ID,
    asset_bundles_for_types,
    blocks_require_ag_grid,
)
from grid_view_spec.render.chart_runtime import (
    chart_render_payload,
    chart_rows_for_table,
    enrich_table_row_chart_payload,
)
from grid_view_spec.render.column_settings import (
    column_filter_wire,
    table_column_settings_render_extra,
)
from grid_view_spec.render.context import (
    GridViewAssetPlan,
    GridViewRenderContext,
    GridViewResolvedBlock,
)
from grid_view_spec.render.jinja import grid_view_jinja_env, template_dir_exists
from grid_view_spec.render.request_state import (
    display_rows_for_bind,
    query_from_filter_state,
    search_backend_for_table,
    search_value_from_filter_state,
    table_rows_for_render,
)
from grid_view_spec.render.row_template import (
    row_action_params_json,
    row_link_url,
)
from grid_view_spec.render.tab_panes import build_tab_pane_registry
from grid_view_spec.render.table_edit import column_editor_view, table_edit_config_json
from grid_view_spec.search.cells import cell_items, is_empty_cell_value
from grid_view_spec.types.actions import GridViewAction, GridViewExportAction
from grid_view_spec.types.assets import GridViewTemplateAsset
from grid_view_spec.types.content import GridViewCharts, GridViewKpi
from grid_view_spec.types.export_context import ExportRequestContext
from grid_view_spec.types.host import GridViewHost, data_locale, host_locale
from grid_view_spec.types.json import (
    JsonObject,
    JsonValue,
    RowDict,
    empty_json_map,
    is_json_object,
    json_attr,
)
from grid_view_spec.types.spec import GridViewSpec
from grid_view_spec.types.table_v2 import (
    GridViewTable,
    GridViewTablePagination,
    gridview_table_num_pages,
    gridview_table_page_range,
    gridview_table_page_window,
    is_valid_gridview_table_settings,
)
from grid_view_spec.types.toolbar import GridViewToolbar
from grid_view_spec.types.wire import WireObject, is_object_list
from grid_view_spec.validate.refs import (
    build_block_index,
    iter_all_blocks,
    iter_nested_specs,
    search_bind_target,
)


def _saved_preferences_for_grid(
    host: GridViewHost,
    grid_id: str,
) -> tuple[JsonObject, tuple[str, ...]]:
    subject_id = host.current_subject_id()
    if not subject_id or not grid_id:
        return empty_json_map(), ()
    prefs = host.get_grid_prefs(subject_id, grid_id)
    presets, searches = _page_value(prefs.col_presets), _page_value(prefs.searches)
    return (
        presets if is_json_object(presets) else empty_json_map(),
        tuple(
            item
            for item in (searches if is_object_list(searches) else ())
            if isinstance(item, str) and item.strip()
        ),
    )


def _page_value(stored: object) -> object:
    """A store can hold text or nesting from before the checks of a save; no page must fail."""
    try:
        return json.loads(json_attr(stored).encode("utf-8", "replace"))
    except RecursionError:
        return None


def _has_column_settings(block: GridViewTable) -> bool:
    return block.settings is not None and is_valid_gridview_table_settings(block.settings)


def _column_settings_extra(host: GridViewHost, block: GridViewTable) -> JsonObject:
    extra = table_column_settings_render_extra(block)
    if block.backend != "simple":
        return extra  # the AG Grid configuration carries the presets
    presets, _ = _saved_preferences_for_grid(host, block.id)
    return {**extra, "presets_json": json_attr(presets)}


def preference_grid_ids(spec: GridViewSpec) -> frozenset[str]:
    """Grid ids whose saved preferences :func:`build_render_context` asks the host for."""
    ids: set[str] = set()
    for block in iter_all_blocks(spec):
        if isinstance(block, GridViewTable):
            if block.backend == "ag_grid" or _has_column_settings(block):
                ids.add(block.id)
        elif isinstance(block, GridViewToolbar) and block.search and block.search.saved:
            ids.add(search_bind_target(block) or block.id)
    return frozenset(ids)


def build_render_context(
    spec: GridViewSpec,
    rows: Sequence[RowDict],
    *,
    host: GridViewHost,
) -> GridViewRenderContext:
    """Resolve blocks, bind rows, and plan assets for one render pass."""
    index = build_block_index(spec)
    filter_state = host.filter_state_from_request(spec)
    export_ctx = ExportRequestContext(
        query=query_from_filter_state(filter_state), locale=data_locale(host)
    )
    source_rows = tuple(rows)
    display_rows = display_rows_for_bind(spec, source_rows, export_ctx, index=index)
    has_charts = any(isinstance(block, GridViewCharts) for block in index.values())
    chart_source_table_id = _simple_chart_source_table_id(spec) if has_charts else None

    # The server reads one search; an AG Grid table beside other tables has a name of its own.
    tables = [block for block in index.values() if isinstance(block, GridViewTable)]
    own_state = {t.id for t in tables if t.backend == "ag_grid"} if len(tables) > 1 else set[str]()

    resolved: dict[str, GridViewResolvedBlock] = {}
    for block_id, indexed_block in index.items():
        block = with_currency_default(indexed_block, spec.config.currency_formatter)
        render_block = block
        extra: JsonObject = empty_json_map()
        bound_rows: tuple[RowDict, ...] = ()
        if isinstance(block, GridViewTable):
            backend = search_backend_for_table(spec, block_id, index=index)
            bound_rows = table_rows_for_render(
                block,
                source_rows,
                export_ctx,
                search_backend=backend,
            )
            if _has_column_settings(block):
                extra = _column_settings_extra(host, block)
            elif block.settings is not None:
                render_block = replace(block, settings=None)
            # The computed values win: ``extra`` must not name a commit address that no rule checks.
            edit_json = table_edit_config_json(block)
            extra = {**block.extra, **extra, "edit_config_json": edit_json}
            if block.backend == "ag_grid":
                presets, searches = _saved_preferences_for_grid(host, block_id)
                extra = {
                    **extra,
                    "own_state": block_id in own_state,
                    "ag_grid_spec_config_json": ag_grid_spec_config_json(
                        block,
                        block_id,
                        rows=bound_rows,
                        presets=presets,
                        searches=searches,
                    ),
                }
            if block.id == chart_source_table_id:
                bound_rows = tuple(enrich_table_row_chart_payload(row) for row in bound_rows)
                extra = {**extra, "chart_source": True}
        elif isinstance(block, GridViewKpi):
            bound_rows = kpi_block_rows(block, display_rows)
            kpi_values: list[JsonValue] = [
                format_kpi_value(
                    item.value
                    if item.value is not None
                    else resolve_kpi_value(item, bound_rows, export_ctx.locale),
                    item.format,
                    item.currency_formatter,
                )
                for item in block.items
            ]
            extra = {"kpi_values": tuple(kpi_values)}
        elif isinstance(block, GridViewCharts):
            table_rows = _chart_bind_table_rows(spec, index, source_rows, export_ctx)
            chart_rows = chart_rows_for_table(table_rows)
            payloads = tuple(chart_render_payload(chart, chart_rows) for chart in block.charts)
            extra = {"chart_payloads": payloads}
        if isinstance(block, GridViewToolbar) and block.search is not None:
            target_id = search_bind_target(block)
            if target_id:
                target = index.get(target_id)
                if isinstance(target, GridViewTable):
                    backend = search_backend_for_table(spec, target_id, index=index)
                    bound_rows = table_rows_for_render(
                        target,
                        source_rows,
                        export_ctx,
                        search_backend=backend,
                    )
            search = block.search
            if target_id in own_state:
                search = replace(search, param=f"{target_id}.q")
                render_block = replace(block, search=search)
            pref_grid_id = target_id or block.id
            extra = {
                "search_value": search_value_from_filter_state(search, filter_state),
                "pref_grid_id": pref_grid_id,
            }
            if block.search.saved:
                _, saved = _saved_preferences_for_grid(host, pref_grid_id)
                extra["saved_searches_json"] = json_attr(saved)
        resolved[block_id] = GridViewResolvedBlock(block=render_block, rows=bound_rows, extra=extra)

    block_types = frozenset(block.type for block in index.values())
    block_assets_list: list[GridViewTemplateAsset] = []
    for block in index.values():
        if isinstance(block, GridViewTable):
            block_assets_list.extend(block.assets)
    manifest_bundles = asset_bundles_for_types(block_types)
    if blocks_require_ag_grid(index.values()):
        manifest_bundles = tuple(dict.fromkeys((*manifest_bundles, AG_GRID_PLUGINS_BUNDLE_ID)))
    assets = GridViewAssetPlan(
        block_types=block_types,
        manifest_bundles=manifest_bundles,
        config_assets=tuple(
            asset for nested in iter_nested_specs(spec) for asset in nested.config.assets
        ),
        block_assets=tuple(block_assets_list),
    )
    return GridViewRenderContext(
        spec=spec,
        blocks=resolved,
        assets=assets,
        tab_panes=build_tab_pane_registry(spec),
    )


def _chart_bind_table_rows(
    spec: GridViewSpec,
    index: Mapping[str, object],
    source_rows: tuple[RowDict, ...],
    export_ctx: ExportRequestContext,
) -> tuple[RowDict, ...]:
    """Bind charts to the same primary simple table that can refresh them."""
    source_table_id = _simple_chart_source_table_id(spec)
    if source_table_id is None:
        return source_rows
    for block in spec.blocks:
        if not isinstance(block, GridViewTable) or block.id != source_table_id:
            continue
        backend = search_backend_for_table(spec, block.id, index=index)
        return table_rows_for_render(
            block,
            source_rows,
            export_ctx,
            search_backend=backend,
        )
    return source_rows


def _simple_chart_source_table_id(spec: GridViewSpec) -> str | None:
    """Return the one simple table that owns page-level chart refreshes."""
    for block in spec.blocks:
        if isinstance(block, GridViewTable) and block.backend == "simple":
            return block.id
    return None


def jinja_action_href_helpers(
    *,
    host: GridViewHost,
    spec: GridViewSpec,
    filter_state: Mapping[str, object],
) -> tuple[
    Callable[[GridViewAction], str],
    Callable[[GridViewExportAction], str],
    Callable[[GridViewTablePagination, int], str],
    Callable[[GridViewTablePagination, int], str],
    Callable[[GridViewTablePagination, int], str],
    Callable[[GridViewTablePagination, int], str],
]:
    def render_action_href(action: GridViewAction) -> str:
        return action_href(action, host=host, spec=spec, filter_state=filter_state)

    def render_export_action_href(action: GridViewExportAction) -> str:
        return export_action_href(action, host=host, spec=spec, filter_state=filter_state)

    def render_pagination_href(pagination: GridViewTablePagination, page: int) -> str:
        return pagination_fragment_href(pagination, page=page, filter_state=filter_state)

    def render_pagination_page_href(pagination: GridViewTablePagination, page: int) -> str:
        return pagination_page_href(pagination, page=page, filter_state=filter_state)

    def render_pagination_size_page_href(
        pagination: GridViewTablePagination, page_size: int
    ) -> str:
        return pagination_page_size_href(pagination, page_size=page_size, filter_state=filter_state)

    def render_pagination_size_fragment_href(
        pagination: GridViewTablePagination, page_size: int
    ) -> str:
        return pagination_page_size_fragment_href(
            pagination, page_size=page_size, filter_state=filter_state
        )

    return (
        render_action_href,
        render_export_action_href,
        render_pagination_href,
        render_pagination_page_href,
        render_pagination_size_page_href,
        render_pagination_size_fragment_href,
    )


@overload
def render_grid_view_spec(
    spec: GridViewSpec,
    rows: Sequence[RowDict],
    *,
    host: GridViewHost,
    backend: Literal["html"] = "html",
) -> str: ...


@overload
def render_grid_view_spec(
    spec: GridViewSpec,
    rows: Sequence[RowDict],
    *,
    host: GridViewHost,
    backend: Literal["context"],
) -> GridViewRenderContext: ...


@overload
def render_grid_view_spec(
    spec: GridViewSpec,
    rows: Sequence[RowDict],
    *,
    host: GridViewHost,
    backend: Literal["json"],
) -> WireObject: ...


def render_grid_view_spec(
    spec: GridViewSpec,
    rows: Sequence[RowDict],
    *,
    host: GridViewHost,
    backend: str = "html",
) -> str | GridViewRenderContext | WireObject:
    """Render a spec to HTML or return the resolved context when ``backend='context'``."""
    ctx = build_render_context(spec, rows, host=host)
    if backend == "context":
        return ctx
    if backend == "json":
        from grid_view_spec.render.context_wire import render_context_to_wire

        return render_context_to_wire(ctx)
    if backend != "html":
        raise ValueError(f"unsupported render backend: {backend!r}")
    if template_dir_exists():
        env = grid_view_jinja_env()
        template = env.get_template("spec.html")
        filter_state = host.filter_state_from_request(spec)
        (
            render_action_href_fn,
            render_export_action_href_fn,
            render_pagination_href_fn,
            render_pagination_page_href_fn,
            render_pagination_size_page_href_fn,
            render_pagination_size_fragment_href_fn,
        ) = jinja_action_href_helpers(
            host=host,
            spec=spec,
            filter_state=filter_state,
        )
        return template.render(
            ctx=ctx,
            host=host,
            spec=spec,
            tab_panes=ctx.tab_panes,
            filter_state=filter_state,
            action_href=render_action_href_fn,
            confirm_config_json=confirm_config_json,
            export_action_href=render_export_action_href_fn,
            pagination_href=render_pagination_href_fn,
            pagination_page_href=render_pagination_page_href_fn,
            pagination_size_page_href=render_pagination_size_page_href_fn,
            pagination_size_fragment_href=render_pagination_size_fragment_href_fn,
            gridview_table_num_pages=gridview_table_num_pages,
            gridview_table_page_range=gridview_table_page_range,
            gridview_table_page_window=gridview_table_page_window,
            row_link_url=row_link_url,
            row_action_params_json=row_action_params_json,
            column_filter_wire=column_filter_wire,
            currency_parts=currency_parts,
            date_text=date_text,
            tone_class=tone_class,
            is_empty=is_empty_cell_value,
            locale=host_locale(host),
            data_locale=data_locale(host),
            cell_items=cell_items,
            column_editor=column_editor_view,
        )
    return _placeholder_html(ctx)


def _placeholder_html(ctx: GridViewRenderContext) -> str:
    spec_id = html.escape(ctx.spec.id)
    block_ids = html.escape(", ".join(sorted(ctx.blocks)))
    return (
        f'<div class="cm-grid-view-spec" data-spec-id="{spec_id}">'
        f'<span data-blocks="{block_ids}"></span></div>'
    )
