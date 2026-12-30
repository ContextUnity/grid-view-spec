"""Decode wire-format JSON into typed :class:`GridViewSpec` objects.

Inverse of :func:`grid_view_spec.validate.wire.spec_to_wire`. Encoding walks
dataclass fields recursively; decoding is explicit per type so ``basedpyright``
can verify every constructed value against its contract.

Public entry point: :func:`decode_spec`. Completeness (encode ↔ decode symmetry)
is guarded by ``tests/test_gridviewspec_roundtrip.py``.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import fields, is_dataclass
from typing import TypedDict, TypeVar, get_args

from grid_view_spec.types.actions import (
    GRIDVIEW_ACTIONS_PRESENTATIONS,
    GRIDVIEW_CONFIRM_TONES,
    GRIDVIEW_EXPORT_FORMATS,
    GRIDVIEW_HTTP_METHODS,
    GridViewAction,
    GridViewActions,
    GridViewButtonAction,
    GridViewConfirmConfig,
    GridViewExportAction,
    GridViewLinkAction,
    GridViewMenuAction,
    GridViewOverlayAction,
    GridViewSelectAction,
    GridViewSelectOption,
)
from grid_view_spec.types.assets import GRIDVIEW_TEMPLATE_ASSET_KINDS, GridViewTemplateAsset
from grid_view_spec.types.chart_server import KpiAggregate
from grid_view_spec.types.content import (
    GRIDVIEW_CARD_TONES,
    GRIDVIEW_CARDS_PRESENTATIONS,
    GRIDVIEW_CHART_TYPES,
    GRIDVIEW_CHARTS_PRESENTATIONS,
    GRIDVIEW_COLUMN_FORMATS,
    GRIDVIEW_CONTENT_ROLES,
    GRIDVIEW_KPI_AGGREGATES,
    GRIDVIEW_KPI_PRESENTATIONS,
    GRIDVIEW_KPI_TONES,
    GRIDVIEW_TABS_PRESENTATIONS,
    GRIDVIEW_TEMPLATE_MODES,
    ColumnFormat,
    GridViewCard,
    GridViewCardGroup,
    GridViewCardGroups,
    GridViewCards,
    GridViewChart,
    GridViewCharts,
    GridViewContent,
    GridViewKpi,
    GridViewTab,
    GridViewTabs,
    GridViewTemplate,
    KpiSpec,
)
from grid_view_spec.types.date_time_formatter import DateTimeFormat
from grid_view_spec.types.filters_v2 import (
    FILTER_MATCH_VALUES,
    GRIDVIEW_FILTER_DRAWER_CONTROLS,
    GRIDVIEW_FILTER_DRAWER_LAYOUTS,
    GRIDVIEW_FILTER_DRAWER_LIST_SIZES,
    GRIDVIEW_FILTER_DRAWER_PANELS,
    GRIDVIEW_FILTER_SCOPES,
    GRIDVIEW_FILTER_TYPES,
    GRIDVIEW_FILTERS_FACETS_REFRESH_MODES,
    GRIDVIEW_FILTERS_PRESENTATIONS,
    GridViewFilter,
    GridViewFilterDrawerSection,
    GridViewFilterOption,
    GridViewFilters,
    GridViewFilterState,
    GridViewFilterValue,
    GridViewSetPresets,
    SetFilterModel,
    is_set_filter_model,
)
from grid_view_spec.types.form import (
    GRIDVIEW_FIELD_TYPES,
    GRIDVIEW_FORM_METHODS,
    GRIDVIEW_FORM_PRESENTATIONS,
    GRIDVIEW_VALIDATOR_KINDS,
    GridViewField,
    GridViewFieldCondition,
    GridViewFieldset,
    GridViewForm,
    GridViewLocale,
    GridViewTranslationEnvelope,
    GridViewValidator,
)
from grid_view_spec.types.formatters import CurrencyFormatter, DateTimeFormatter
from grid_view_spec.types.header import (
    GRIDVIEW_FACT_TONES,
    GRIDVIEW_HEADER_PRESENTATIONS,
    GridViewEntity,
    GridViewFact,
    GridViewHeader,
)
from grid_view_spec.types.json import JsonObject
from grid_view_spec.types.layout import (
    GRIDVIEW_AREA_TYPES,
    GRIDVIEW_STYLE_OVERFLOWS,
    GRIDVIEW_STYLE_SPACINGS,
    GRIDVIEW_STYLE_STICKIES,
    GRIDVIEW_STYLE_SURFACES,
    GRIDVIEW_STYLE_TONES,
    GRIDVIEW_STYLE_WIDTHS,
    GridViewArea,
    GridViewLayout,
    GridViewStyle,
    GridViewTrustedStyle,
)
from grid_view_spec.types.lazy import (
    GRIDVIEW_LAZY_HTTP_METHODS,
    GRIDVIEW_LAZY_MODES,
    GRIDVIEW_LAZY_PLACEHOLDERS,
    GRIDVIEW_LAZY_TRIGGERS,
    GridViewLazyBlock,
    GridViewLazyDefaults,
)
from grid_view_spec.types.media import (
    GRIDVIEW_GALLERY_PRESENTATIONS,
    GRIDVIEW_IMAGE_FITS,
    GridViewGallery,
    GridViewImage,
    GridViewImageSource,
    GridViewImageVariant,
)
from grid_view_spec.types.nav import (
    GRIDVIEW_NAV_PRESENTATIONS,
    GridViewNav,
    GridViewNavItem,
    GridViewNavLevel,
)
from grid_view_spec.types.overlay import (
    GRIDVIEW_OVERLAY_PRESENTATIONS,
    GRIDVIEW_OVERLAY_SIZES,
    GridViewOverlay,
)
from grid_view_spec.types.semantic import (
    GridViewActionVariant,
    GridViewSemanticTone,
    wire_action_variant,
    wire_semantic_tone,
)
from grid_view_spec.types.spec import GridViewBlock, GridViewSpec
from grid_view_spec.types.spec_meta import GridViewConfig, GridViewMeta
from grid_view_spec.types.table_v2 import (
    GRIDVIEW_COLUMN_ALIGNS,
    GRIDVIEW_COLUMN_PINNEDS,
    GRIDVIEW_COLUMN_TYPES,
    GRIDVIEW_DATASOURCE_METHODS,
    GRIDVIEW_EDITOR_TYPES,
    GRIDVIEW_SORT_DIRECTIONS,
    GRIDVIEW_TABLE_BACKENDS,
    GRIDVIEW_TABLE_EDIT_MODES,
    GRIDVIEW_TABLE_PAGINATION_MODES,
    GRIDVIEW_TABLE_SEARCH_MODES,
    GRIDVIEW_TABLE_SETTINGS_SURFACES,
    GridViewColumn,
    GridViewColumnGroup,
    GridViewColumnSource,
    GridViewDataSource,
    GridViewEditor,
    GridViewSort,
    GridViewSortState,
    GridViewTable,
    GridViewTableEdit,
    GridViewTableFooter,
    GridViewTableHeader,
    GridViewTablePagination,
    GridViewTableSettings,
    is_valid_gridview_table_settings,
)
from grid_view_spec.types.toolbar import (
    GRIDVIEW_COUNTER_TONES,
    GRIDVIEW_SEARCH_BACKENDS,
    GRIDVIEW_SEARCH_MODES,
    GRIDVIEW_TOOLBAR_PRESENTATIONS,
    GridViewCounter,
    GridViewSearch,
    GridViewToolbar,
)
from grid_view_spec.types.wire import (
    is_object_dict,
    is_object_list,
    is_object_tuple,
    is_wire_mapping,
)
from grid_view_spec.validate.wire import (
    WireError,
    wire_bool,
    wire_int,
    wire_int_tuple,
    wire_json_at,
    wire_json_object,
    wire_list,
    wire_literal,
    wire_number,
    wire_optional_int,
    wire_optional_literal,
    wire_optional_number,
    wire_optional_str,
    wire_optional_str_or_int,
    wire_str,
    wire_str_or_int,
    wire_str_tuple,
)

T = TypeVar("T")

_DATE_TIME_FORMATS: frozenset[DateTimeFormat] = frozenset(get_args(DateTimeFormat))


def _at(step: str | int, value: object, decode: Callable[[Mapping[str, object]], T]) -> T:
    """Decode the object at ``step``, or at no step for the root.

    Every nested object is entered here, so that an error carries its whole path.
    """
    try:
        if not is_wire_mapping(value):
            raise WireError("expected an object")
        return decode(value)
    except WireError as exc:
        raise exc.inside(step)
    except ValueError as exc:  # A dataclass refused its fields.
        raise WireError(str(exc), step) from exc


def _each(
    raw: Mapping[str, object], key: str, decode: Callable[[Mapping[str, object]], T]
) -> tuple[T, ...]:
    """Decode the list of objects ``raw[key]``; an absent one is an empty list."""
    items = wire_list(raw, key)
    try:
        return tuple(_at(index, item, decode) for index, item in enumerate(items))
    except WireError as exc:
        raise exc.inside(key)


def _object(raw: Mapping[str, object], key: str, decode: Callable[[Mapping[str, object]], T]) -> T:
    """Decode the object ``raw[key]``; an absent one gives the defaults."""
    return _at(key, raw.get(key, {}), decode)


def _optional(
    raw: Mapping[str, object], key: str, decode: Callable[[Mapping[str, object]], T]
) -> T | None:
    """Decode the object ``raw[key]``; an absent or null one is ``None``."""
    value = raw.get(key)
    return None if value is None else _at(key, value, decode)


# --- shared leaves -----------------------------------------------------------


def decode_style(raw: Mapping[str, object]) -> GridViewStyle:
    """Decode a :class:`GridViewStyle` from wire fields."""
    return GridViewStyle(
        width=wire_literal(raw, "width", GRIDVIEW_STYLE_WIDTHS, ""),
        min_width=wire_str(raw, "min_width"),
        height=wire_str(raw, "height"),
        min_height=wire_str(raw, "min_height"),
        overflow=wire_literal(raw, "overflow", GRIDVIEW_STYLE_OVERFLOWS, ""),
        padding=wire_literal(raw, "padding", GRIDVIEW_STYLE_SPACINGS, ""),
        gap=wire_literal(raw, "gap", GRIDVIEW_STYLE_SPACINGS, ""),
        tone=wire_literal(raw, "tone", GRIDVIEW_STYLE_TONES, ""),
        surface=wire_literal(raw, "surface", GRIDVIEW_STYLE_SURFACES, ""),
        sticky=wire_literal(raw, "sticky", GRIDVIEW_STYLE_STICKIES, ""),
    )


def decode_trusted_style(raw: Mapping[str, object]) -> GridViewTrustedStyle:
    """Decode host-controlled CSS variables for a block."""
    return GridViewTrustedStyle(
        css_vars=_object(raw, "css_vars", lambda css: {name: wire_str(css, name) for name in css})
    )


def decode_lazy_block(raw: Mapping[str, object]) -> GridViewLazyBlock:
    """Decode per-block lazy-load configuration."""
    return GridViewLazyBlock(
        endpoint=wire_str(raw, "endpoint"),
        trigger=wire_literal(raw, "trigger", GRIDVIEW_LAZY_TRIGGERS, "visible"),
        params=_object(raw, "params", wire_json_object),
        method=wire_optional_literal(raw, "method", GRIDVIEW_LAZY_HTTP_METHODS),
        placeholder=wire_optional_literal(raw, "placeholder", GRIDVIEW_LAZY_PLACEHOLDERS),
        mode=wire_optional_literal(raw, "mode", GRIDVIEW_LAZY_MODES),
        timeout_ms=wire_optional_int(raw, "timeout_ms"),
    )


def decode_lazy_defaults(raw: Mapping[str, object]) -> GridViewLazyDefaults:
    """Decode page-level lazy-load defaults from ``config.lazy``."""
    return GridViewLazyDefaults(
        enabled=wire_bool(raw, "enabled"),
        method=wire_literal(raw, "method", GRIDVIEW_LAZY_HTTP_METHODS, "get"),
        placeholder=wire_literal(raw, "placeholder", GRIDVIEW_LAZY_PLACEHOLDERS, "skeleton"),
        mode=wire_literal(raw, "mode", GRIDVIEW_LAZY_MODES, "replace"),
        timeout_ms=wire_int(raw, "timeout_ms", 30000),
    )


def decode_template_asset(raw: Mapping[str, object]) -> GridViewTemplateAsset:
    """Decode a script/style asset reference."""
    return GridViewTemplateAsset(
        id=wire_str(raw, "id"),
        kind=wire_literal(raw, "kind", GRIDVIEW_TEMPLATE_ASSET_KINDS, "script"),
        src=wire_str(raw, "src"),
        defer=wire_bool(raw, "defer"),
        module=wire_bool(raw, "module"),
    )


# --- actions -----------------------------------------------------------------


def _decode_action_semantic(
    raw: Mapping[str, object],
) -> tuple[str, GridViewActionVariant, GridViewSemanticTone]:
    """Return ``(icon, variant, tone)`` for any action wire object."""
    icon = wire_str(raw, "icon")
    variant = wire_action_variant(wire_str(raw, "variant"))
    tone = wire_semantic_tone(wire_str(raw, "tone"))
    return icon, variant, tone


def _confirm(raw: Mapping[str, object]) -> GridViewConfirmConfig | str | None:
    """Decode ``raw["confirm"]``, a configuration or a text."""
    if isinstance(raw.get("confirm"), str):
        return wire_str(raw, "confirm").strip() or None
    return _optional(raw, "confirm", decode_confirm_config)


def decode_confirm_config(raw: Mapping[str, object]) -> GridViewConfirmConfig:
    """Decode a confirmation configuration."""
    return GridViewConfirmConfig(
        title=wire_str(raw, "title", "Confirmation"),
        message=wire_str(raw, "message"),
        tone=wire_literal(raw, "tone", GRIDVIEW_CONFIRM_TONES, "default"),
        confirm_text=wire_str(raw, "confirm_text", "Confirm"),
        cancel_text=wire_str(raw, "cancel_text", "Cancel"),
        close_on_backdrop=wire_bool(raw, "close_on_backdrop", True),
    )


def decode_link_action(raw: Mapping[str, object]) -> GridViewLinkAction:
    """Decode a link action (also used inside entity headers and menus)."""
    wire_literal(raw, "type", frozenset({"link"}), "link")
    icon, variant, tone = _decode_action_semantic(raw)
    return GridViewLinkAction(
        id=wire_str(raw, "id"),
        label=wire_str(raw, "label"),
        icon=icon,
        variant=variant,
        tone=tone,
        target=wire_str(raw, "target"),
        disabled=wire_bool(raw, "disabled"),
        reason=wire_str(raw, "reason"),
        params=_object(raw, "params", wire_json_object),
        href=wire_str(raw, "href"),
        method=wire_literal(raw, "method", GRIDVIEW_HTTP_METHODS, "get"),
        confirm=_confirm(raw),
    )


def _decode_select_option(raw: Mapping[str, object]) -> GridViewSelectOption:
    return GridViewSelectOption(value=wire_str_or_int(raw, "value"), label=wire_str(raw, "label"))


def decode_action(raw: Mapping[str, object]) -> GridViewAction:
    """Decode any action variant, dispatching on the ``type`` field."""
    action_type = wire_str(raw, "type")
    action_id = wire_str(raw, "id")
    label = wire_str(raw, "label")
    icon, variant, tone = _decode_action_semantic(raw)
    target = wire_str(raw, "target")
    disabled = wire_bool(raw, "disabled")
    reason = wire_str(raw, "reason")
    params = _object(raw, "params", wire_json_object)
    confirm = _confirm(raw)
    if action_type == "export":
        return GridViewExportAction(
            id=action_id,
            label=label,
            icon=icon,
            variant=variant,
            tone=tone,
            target=target,
            disabled=disabled,
            reason=reason,
            params=params,
            confirm=confirm,
            format=wire_literal(raw, "format", GRIDVIEW_EXPORT_FORMATS, "xlsx"),
            endpoint=wire_str(raw, "endpoint"),
            include_state=wire_bool(raw, "include_state", True),
        )
    if action_type == "overlay":
        return GridViewOverlayAction(
            id=action_id,
            label=label,
            icon=icon,
            variant=variant,
            tone=tone,
            target=target,
            disabled=disabled,
            reason=reason,
            params=params,
            confirm=confirm,
            overlay=wire_str(raw, "overlay"),
        )
    if action_type == "link":
        return decode_link_action(raw)
    if action_type == "button":
        return GridViewButtonAction(
            id=action_id,
            label=label,
            icon=icon,
            variant=variant,
            tone=tone,
            target=target,
            disabled=disabled,
            reason=reason,
            params=params,
            action=wire_str(raw, "action"),
            confirm=confirm,
        )
    if action_type == "select":
        return GridViewSelectAction(
            id=action_id,
            label=label,
            icon=icon,
            variant=variant,
            tone=tone,
            target=target,
            disabled=disabled,
            reason=reason,
            params=params,
            action=wire_str(raw, "action"),
            button_label=wire_str(raw, "button_label"),
            options=_each(raw, "options", _decode_select_option),
            default=wire_optional_str_or_int(raw, "default"),
            confirm=confirm,
        )
    if action_type == "menu":
        return GridViewMenuAction(
            id=action_id,
            label=label,
            icon=icon,
            variant=variant,
            tone=tone,
            target=target,
            disabled=disabled,
            reason=reason,
            params=params,
            confirm=confirm,
            items=_each(raw, "items", decode_action),
        )
    raise WireError(f"unknown action type {action_type!r}", "type")


# --- filters -----------------------------------------------------------------


def decode_filter_option(raw: Mapping[str, object]) -> GridViewFilterOption:
    """Decode a selectable filter option (supports nested children)."""
    return GridViewFilterOption(
        value=wire_str(raw, "value"),
        label=wire_str(raw, "label"),
        children=_each(raw, "children", decode_filter_option),
        exclusive=wire_bool(raw, "exclusive"),
        meta=_object(raw, "meta", wire_json_object),
        count=wire_optional_int(raw, "count"),
        disabled=wire_bool(raw, "disabled"),
    )


def decode_set_presets(raw: Mapping[str, object]) -> GridViewSetPresets:
    """Decode preset toggles for set-type filters."""
    return GridViewSetPresets(
        select_all=wire_bool(raw, "select_all", True),
        empty=wire_bool(raw, "empty"),
        non_empty=wire_bool(raw, "non_empty"),
        auto_empty=wire_bool(raw, "auto_empty", True),
    )


def _set_filter_model(raw: Mapping[str, object]) -> SetFilterModel:
    wire_literal(raw, "match", FILTER_MATCH_VALUES, "exact")
    wire_literal(raw, "mode", frozenset({"empty", "non_empty"}), "empty")
    wire_str_tuple(raw, "values")
    if is_set_filter_model(raw):
        return raw
    raise WireError("expected a set filter model: match, and either mode or values")


def _filter_value(raw: Mapping[str, object], key: str) -> GridViewFilterValue:
    """Decode a filter value; the shape of the JSON value determines its variant."""
    value = raw[key]
    if isinstance(value, (str, bool, int, float)):
        return value
    if is_object_list(value):
        return wire_str_tuple(raw, key)
    if is_wire_mapping(value):
        return _at(key, value, _set_filter_model)
    raise WireError("expected a filter value", key)


def decode_filter(raw: Mapping[str, object]) -> GridViewFilter:
    """Decode a single filter schema entry."""
    return GridViewFilter(
        id=wire_str(raw, "id"),
        label=wire_str(raw, "label"),
        param=wire_str(raw, "param"),
        type=wire_literal(raw, "type", GRIDVIEW_FILTER_TYPES, "text"),
        scope=wire_literal(raw, "scope", GRIDVIEW_FILTER_SCOPES, "server"),
        options=_each(raw, "options", decode_filter_option),
        options_endpoint=wire_str(raw, "options_endpoint"),
        placeholder=wire_str(raw, "placeholder"),
        select_all=wire_bool(raw, "select_all"),
        select_all_label=wire_str(raw, "select_all_label"),
        select_all_value=wire_str(raw, "select_all_value", "__all__"),
        all_exclusive=wire_bool(raw, "all_exclusive"),
        presets=_object(raw, "presets", decode_set_presets),
        default=None if raw.get("default") is None else _filter_value(raw, "default"),
        drawer_control=wire_literal(
            raw, "drawer_control", GRIDVIEW_FILTER_DRAWER_CONTROLS, "default"
        ),
    )


def decode_filter_drawer_section(raw: Mapping[str, object]) -> GridViewFilterDrawerSection:
    """Decode a workspace drawer section."""
    return GridViewFilterDrawerSection(
        id=wire_str(raw, "id"),
        label=wire_str(raw, "label"),
        filter_ids=wire_str_tuple(raw, "filter_ids"),
        searchable=wire_bool(raw, "searchable"),
        list_size=wire_literal(raw, "list_size", GRIDVIEW_FILTER_DRAWER_LIST_SIZES, "md"),
        panel=wire_literal(raw, "panel", GRIDVIEW_FILTER_DRAWER_PANELS, "filters"),
    )


def decode_filter_state(raw: Mapping[str, object]) -> GridViewFilterState:
    """Decode active filter values keyed by param name."""
    return GridViewFilterState(
        values=_object(
            raw,
            "values",
            lambda values: {name: _filter_value(values, name) for name in values},
        )
    )


# --- header ------------------------------------------------------------------


def decode_fact(raw: Mapping[str, object]) -> GridViewFact:
    """Decode one entity fact row in a header block."""
    return GridViewFact(
        label=wire_str(raw, "label"),
        value=wire_str(raw, "value"),
        icon=wire_str(raw, "icon"),
        tone=wire_literal(raw, "tone", GRIDVIEW_FACT_TONES, ""),
    )


def decode_entity(raw: Mapping[str, object]) -> GridViewEntity:
    """Decode the entity panel attached to a header block."""
    return GridViewEntity(
        type=wire_str(raw, "type"),
        id=wire_str(raw, "id"),
        title=wire_str(raw, "title"),
        subtitle=wire_str(raw, "subtitle"),
        facts=_each(raw, "facts", decode_fact),
        links=_each(raw, "links", decode_link_action),
    )


# --- toolbar -----------------------------------------------------------------


def decode_search(raw: Mapping[str, object]) -> GridViewSearch:
    """Decode toolbar search configuration."""
    return GridViewSearch(
        param=wire_str(raw, "param", "q"),
        value=wire_str(raw, "value"),
        placeholder=wire_str(raw, "placeholder"),
        backend=wire_literal(raw, "backend", GRIDVIEW_SEARCH_BACKENDS, "server"),
        mode=wire_literal(raw, "mode", GRIDVIEW_SEARCH_MODES, "smart"),
        bind=wire_optional_str(raw, "bind"),
        saved=wire_bool(raw, "saved", True),
        compact=wire_bool(raw, "compact", True),
    )


def decode_counter(raw: Mapping[str, object]) -> GridViewCounter:
    """Decode a toolbar counter badge."""
    total = wire_optional_int(raw, "total")
    return GridViewCounter(
        id=wire_str(raw, "id"),
        label=wire_str(raw, "label"),
        value=wire_number(raw, "value"),
        tone=wire_literal(raw, "tone", GRIDVIEW_COUNTER_TONES, ""),
        field=wire_optional_str(raw, "field") or None,
        total=None if total is None else max(0, total),
        server_only=wire_bool(raw, "server_only"),
    )


# --- table -------------------------------------------------------------------


def decode_column_source(raw: Mapping[str, object]) -> GridViewColumnSource:
    """Decode dynamic column metadata fetched from an endpoint."""
    return GridViewColumnSource(
        endpoint=wire_str(raw, "endpoint"),
        method=wire_literal(raw, "method", GRIDVIEW_DATASOURCE_METHODS, "get"),
        depends_on=wire_str_tuple(raw, "depends_on"),
        params=_object(raw, "params", wire_json_object),
        anchor=wire_str(raw, "anchor"),
    )


def decode_datasource(raw: Mapping[str, object]) -> GridViewDataSource:
    """Decode a table or gallery row datasource."""
    return GridViewDataSource(
        endpoint=wire_str(raw, "endpoint"),
        method=wire_literal(raw, "method", GRIDVIEW_DATASOURCE_METHODS, "get"),
        params=_object(raw, "params", wire_json_object),
        row_id=wire_str(raw, "row_id", "id"),
    )


def decode_sort_state(raw: Mapping[str, object]) -> GridViewSortState:
    """Decode table sort order."""
    return GridViewSortState(
        by=_each(
            raw,
            "by",
            lambda item: GridViewSort(
                column=wire_str(item, "column"),
                direction=wire_literal(item, "direction", GRIDVIEW_SORT_DIRECTIONS, "asc"),
            ),
        )
    )


def _table_settings(raw: Mapping[str, object]) -> GridViewTableSettings | None:
    """Decode the selected column-settings surfaces."""
    if raw.get("settings") is None:
        return None
    surfaces = wire_str_tuple(raw, "settings")
    if not is_valid_gridview_table_settings(surfaces):
        known = ", ".join(sorted(GRIDVIEW_TABLE_SETTINGS_SURFACES))
        raise WireError(f"must name one or more of {known}, each once", "settings")
    return surfaces


def decode_table_edit(raw: Mapping[str, object]) -> GridViewTableEdit:
    """Decode inline edit configuration for a table."""
    return GridViewTableEdit(
        mode=wire_literal(raw, "mode", GRIDVIEW_TABLE_EDIT_MODES, "cell"),
        commit_endpoint=wire_str(raw, "commit_endpoint"),
        commit_callback=wire_str(raw, "commit_callback"),
        confirm=wire_bool(raw, "confirm"),
    )


def decode_table_header(raw: Mapping[str, object]) -> GridViewTableHeader:
    """Decode grouped column header metadata."""
    return GridViewTableHeader(
        groups=_each(
            raw,
            "groups",
            lambda item: GridViewColumnGroup(
                id=wire_str(item, "id"),
                label=wire_str(item, "label"),
                columns=wire_str_tuple(item, "columns"),
            ),
        ),
        groups_order=wire_str_tuple(raw, "groups_order"),
    )


def decode_table_footer(raw: Mapping[str, object]) -> GridViewTableFooter:
    """Decode optional aggregate footer row settings."""
    return GridViewTableFooter(
        row=wire_bool(raw, "row"),
        label=wire_str(raw, "label"),
        label_span=wire_int(raw, "label_span"),
    )


def decode_table_pagination(raw: Mapping[str, object]) -> GridViewTablePagination:
    """Decode server/client/fragment paging for a simple table."""
    return GridViewTablePagination(
        page=max(1, wire_int(raw, "page", 1)),
        page_size=wire_int(raw, "page_size", 25),
        total=max(0, wire_int(raw, "total", 0)),
        mode=wire_literal(raw, "mode", GRIDVIEW_TABLE_PAGINATION_MODES, "server"),
        page_param=wire_str(raw, "page_param") or "page",
        page_size_param=wire_str(raw, "page_size_param") or "page_size",
        fragment_endpoint=wire_str(raw, "fragment_endpoint"),
        fragment_target=wire_str(raw, "fragment_target"),
        fragment_swap=wire_str(raw, "fragment_swap") or "outerHTML",
        page_endpoint=wire_str(raw, "page_endpoint"),
        page_size_options=tuple(
            size for size in wire_int_tuple(raw, "page_size_options") if size > 0
        ),
    )


def decode_currency_formatter(raw: Mapping[str, object]) -> CurrencyFormatter:
    """Decode a currency formatter configuration."""
    precision = wire_int(raw, "precision", 2)
    return CurrencyFormatter(
        currency=wire_str(raw, "currency") or "UAH",
        locale=wire_str(raw, "locale") or "uk-UA",
        precision=precision if 0 <= precision <= 6 else 2,
        show_symbol=wire_bool(raw, "show_symbol", True),
        empty_value=wire_str(raw, "empty_value", "—"),
        strict=wire_bool(raw, "strict"),
        symbol_colors=_object(
            raw, "symbol_colors", lambda colors: {code: wire_str(colors, code) for code in colors}
        ),
        precision_by_currency=_object(
            raw,
            "precision_by_currency",
            lambda sizes: {code: wire_int(sizes, code) for code in sizes},
        ),
    )


def decode_date_time_formatter(raw: Mapping[str, object]) -> DateTimeFormatter:
    """Decode a date and time formatter."""
    return DateTimeFormatter(
        format=wire_literal(raw, "format", _DATE_TIME_FORMATS, "datetime"),
        locale=wire_str(raw, "locale", "uk-UA"),
        timezone=wire_str(raw, "timezone", "UTC"),
        empty_value=wire_str(raw, "empty_value", "—"),
        strict=wire_bool(raw, "strict"),
    )


def decode_editor(raw: Mapping[str, object]) -> GridViewEditor:
    """Decode a column editor."""
    return GridViewEditor(
        type=wire_literal(raw, "type", GRIDVIEW_EDITOR_TYPES, "text"),
        options=_each(raw, "options", _decode_select_option),
        display_field=wire_str(raw, "display_field"),
        empty_label=wire_str(raw, "empty_label"),
        placeholder=wire_str(raw, "placeholder"),
        validators=_each(raw, "validators", decode_validator),
    )


def decode_column(raw: Mapping[str, object]) -> GridViewColumn:
    """Decode one table column definition."""
    return GridViewColumn(
        id=wire_str(raw, "id"),
        label=wire_str(raw, "label"),
        field=wire_str(raw, "field"),
        type=wire_literal(raw, "type", GRIDVIEW_COLUMN_TYPES, "text"),
        renderer=wire_str(raw, "renderer"),
        width=wire_str(raw, "width"),
        min_width=wire_str(raw, "min_width"),
        align=wire_literal(raw, "align", GRIDVIEW_COLUMN_ALIGNS, ""),
        sortable=wire_bool(raw, "sortable", True),
        searchable=wire_bool(raw, "searchable", True),
        exportable=wire_bool(raw, "exportable", True),
        wrap=wire_bool(raw, "wrap"),
        menu_group=wire_str(raw, "menu_group"),
        editable=wire_bool(raw, "editable"),
        filter=_optional(raw, "filter", decode_filter),
        hidden=wire_bool(raw, "hidden"),
        pinned=wire_literal(raw, "pinned", GRIDVIEW_COLUMN_PINNEDS, ""),
        extra=_object(raw, "extra", wire_json_object),
        currency_formatter=(
            _optional(raw, "currency_formatter", decode_currency_formatter)
            or _optional(raw, "formatter", decode_currency_formatter)
        ),
        date_time_formatter=_optional(raw, "date_time_formatter", decode_date_time_formatter),
        editor=_optional(raw, "editor", decode_editor),
        copyable=wire_bool(raw, "copyable"),
        header_tooltip=wire_str(raw, "header_tooltip"),
    )


# --- form --------------------------------------------------------------------


def decode_validator(raw: Mapping[str, object]) -> GridViewValidator:
    """Decode a single form field validator rule."""
    return GridViewValidator(
        kind=wire_literal(raw, "kind", GRIDVIEW_VALIDATOR_KINDS, "required"),
        value=wire_optional_number(raw, "value"),
        message=wire_str(raw, "message"),
        name=wire_str(raw, "name"),
    )


def decode_field(raw: Mapping[str, object]) -> GridViewField:
    """Decode one form field definition."""
    return GridViewField(
        name=wire_str(raw, "name"),
        label=wire_str(raw, "label"),
        type=wire_literal(raw, "type", GRIDVIEW_FIELD_TYPES, "text"),
        localized=wire_bool(raw, "localized"),
        widget=wire_str(raw, "widget"),
        options=_each(raw, "options", decode_filter_option),
        required=wire_bool(raw, "required"),
        default=wire_json_at("default", raw.get("default")),
        placeholder=wire_str(raw, "placeholder"),
        help=wire_str(raw, "help"),
        validators=_each(raw, "validators", decode_validator),
        visible_when=_optional(
            raw,
            "visible_when",
            lambda item: GridViewFieldCondition(
                field=wire_str(item, "field"), equals=wire_json_at("equals", item.get("equals"))
            ),
        ),
        extra=_object(raw, "extra", wire_json_object),
    )


def decode_fieldset(raw: Mapping[str, object]) -> GridViewFieldset:
    """Decode a grouped set of form fields."""
    return GridViewFieldset(
        id=wire_str(raw, "id"),
        label=wire_str(raw, "label"),
        fields=wire_str_tuple(raw, "fields"),
        columns=wire_int(raw, "columns", 1),
    )


def _form_errors(raw: Mapping[str, object]) -> dict[str, tuple[str, ...]]:
    """Decode server-side validation errors keyed by field name."""
    return {name: wire_str_tuple(raw, name) for name in raw}


def decode_locale(raw: Mapping[str, object]) -> GridViewLocale:
    """Decode one declared form locale."""
    return GridViewLocale(code=wire_str(raw, "code"), label=wire_str(raw, "label"))


def decode_translation_envelope(raw: Mapping[str, object]) -> GridViewTranslationEnvelope:
    """Decode localized form values and host-authoritative errors."""
    return GridViewTranslationEnvelope(
        locales=_each(raw, "locales", decode_locale),
        default_locale=wire_str(raw, "default_locale"),
        fallback_locale=wire_optional_str(raw, "fallback_locale"),
        values=_object(
            raw, "values", lambda by: {code: _object(by, code, wire_json_object) for code in by}
        ),
        errors=_object(
            raw, "errors", lambda by: {code: _object(by, code, _form_errors) for code in by}
        ),
    )


# --- media -------------------------------------------------------------------


def decode_image_source(raw: Mapping[str, object]) -> GridViewImageSource:
    """Decode an image or gallery item source."""
    return GridViewImageSource(
        id=wire_str(raw, "id"),
        url=wire_str(raw, "url"),
        alt=wire_str(raw, "alt"),
        thumb=wire_str(raw, "thumb"),
        variants=_each(
            raw,
            "variants",
            lambda item: GridViewImageVariant(
                url=wire_str(item, "url"),
                width=wire_int(item, "width"),
                height=wire_int(item, "height"),
                media=wire_str(item, "media"),
            ),
        ),
        width=wire_int(raw, "width"),
        height=wire_int(raw, "height"),
        href=wire_str(raw, "href"),
        meta=_object(raw, "meta", wire_json_object),
    )


def decode_nav_level(raw: Mapping[str, object]) -> GridViewNavLevel:
    return GridViewNavLevel(
        level=wire_int(raw, "level"),
        type=wire_str(raw, "type"),
        label=wire_str(raw, "label"),
        show_count=wire_bool(raw, "show_count"),
        count_label=wire_str(raw, "count_label"),
        can_have_children=wire_bool(raw, "can_have_children", True),
        child_type=wire_optional_str(raw, "child_type"),
        selectable=wire_bool(raw, "selectable", True),
        draggable=wire_bool(raw, "draggable"),
        droppable=wire_bool(raw, "droppable"),
        accept_drop_types=wire_str_tuple(raw, "accept_drop_types"),
        actions=wire_str_tuple(raw, "actions"),
        extra=_object(raw, "extra", wire_json_object),
    )


def decode_nav_item(raw: Mapping[str, object]) -> GridViewNavItem:
    return GridViewNavItem(
        id=wire_str(raw, "id"),
        label=wire_str(raw, "label"),
        href=wire_str(raw, "href"),
        icon=wire_str(raw, "icon"),
        active=wire_bool(raw, "active"),
        disabled=wire_bool(raw, "disabled"),
        count=wire_optional_int(raw, "count"),
        type=wire_str(raw, "type"),
        parent_id=wire_optional_str(raw, "parent_id"),
        children=_each(raw, "children", decode_nav_item),
        extra=_object(raw, "extra", wire_json_object),
    )


# --- charts ------------------------------------------------------------------

_CHART_ORIENTATIONS = frozenset({"vertical", "horizontal"})
_CHART_OPTION_READERS: dict[str, Callable[[Mapping[str, object], str], object]] = {
    "series": wire_list,
    "label_key": wire_str,
    "value_key": wire_str,
    "group_by": wire_str,
    "aggregate": wire_str,
    "height": wire_int,
    "orientation": lambda raw, key: wire_literal(raw, key, _CHART_ORIENTATIONS, "vertical"),
    "stacked": wire_bool,
    "data_source": wire_str,
    "overlay": lambda raw, key: _object(raw, key, wire_json_object),
    "pie_variant": wire_str,
    "tooltip_kind": wire_str,
    "y_axis_format": wire_str,
    "y_axis_symbol": wire_str,
    "echarts_theme": wire_str,
}


def _chart_options(raw: Mapping[str, object]) -> JsonObject:
    """Decode chart options.

    ``validate_spec`` judges the words that ``wire_str`` reads here and, under the strict
    policy, unknown keys.
    """
    for key in raw.keys() & _CHART_OPTION_READERS.keys():
        _CHART_OPTION_READERS[key](raw, key)
    return wire_json_object(raw)


# --- blocks ------------------------------------------------------------------


class _CommonBlockKwargs(TypedDict):
    """Keyword arguments shared by every :class:`GridViewBlock` variant."""

    id: str
    title: str
    extra: JsonObject
    style: GridViewStyle
    trusted_style: GridViewTrustedStyle | None
    lazy: GridViewLazyBlock | None


def _common_block_kwargs(raw: Mapping[str, object]) -> _CommonBlockKwargs:
    """Decode the fields :class:`GridViewBlockBase` defines for all block types."""
    return _CommonBlockKwargs(
        id=wire_str(raw, "id"),
        title=wire_str(raw, "title"),
        extra=_object(raw, "extra", wire_json_object),
        style=_object(raw, "style", decode_style),
        trusted_style=_optional(raw, "trusted_style", decode_trusted_style),
        lazy=_optional(raw, "lazy", decode_lazy_block),
    )


# Decoding, validation and encoding all recurse over the tree.
_MAX_WIRE_DEPTH = 128


class WireDepthError(WireError):
    """A wire value or spec is nested past the limit; do not encode it back."""


def check_wire_depth(value: object) -> None:
    """Raise :class:`WireDepthError` for a wire value, or a spec object, nested too deeply."""
    level: list[object] = [value]
    for _ in range(_MAX_WIRE_DEPTH):
        children: list[object] = []
        for node in level:
            if is_object_dict(node):
                children.extend(node.values())
            elif is_object_list(node) or is_object_tuple(node):
                children.extend(node)
            elif is_dataclass(node):
                for item in fields(node):
                    child: object = getattr(node, item.name)
                    children.append(child)
        if not children:
            return
        level = children
    raise WireDepthError(f"wire value is nested deeper than {_MAX_WIRE_DEPTH} levels")


def decode_block(raw: Mapping[str, object]) -> GridViewBlock:
    """Decode any block variant, dispatching on the ``type`` field."""
    check_wire_depth(raw)
    return _at("", raw, _decode_block)


def _decode_block(raw: Mapping[str, object]) -> GridViewBlock:
    """Decode a block whose depth the caller has checked."""
    common = _common_block_kwargs(raw)
    block_type = wire_str(raw, "type")

    if block_type == "header":
        return GridViewHeader(
            **common,
            presentation=wire_literal(raw, "presentation", GRIDVIEW_HEADER_PRESENTATIONS, "plain"),
            nav=wire_optional_str(raw, "nav"),
            entity=_optional(raw, "entity", decode_entity),
            content=wire_optional_str(raw, "content"),
            subtitle=wire_str(raw, "subtitle"),
            icon=wire_str(raw, "icon"),
            actions=wire_optional_str(raw, "actions"),
        )
    if block_type == "toolbar":
        return GridViewToolbar(
            **common,
            presentation=wire_literal(
                raw, "presentation", GRIDVIEW_TOOLBAR_PRESENTATIONS, "default"
            ),
            search=_optional(raw, "search", decode_search),
            filters=wire_optional_str(raw, "filters"),
            clear_all=wire_bool(raw, "clear_all", True),
            reload=wire_bool(raw, "reload"),
            counters=_each(raw, "counters", decode_counter),
            actions=wire_optional_str(raw, "actions"),
            target=wire_optional_str(raw, "target"),
        )
    if block_type == "filters":
        return GridViewFilters(
            **common,
            presentation=wire_literal(
                raw, "presentation", GRIDVIEW_FILTERS_PRESENTATIONS, "toolbar"
            ),
            schema=_each(raw, "schema", decode_filter),
            state=_object(raw, "state", decode_filter_state),
            target=wire_optional_str(raw, "target"),
            auto_apply=wire_bool(raw, "auto_apply", True),
            navigate_on_change=wire_bool(raw, "navigate_on_change", True),
            fragment_endpoint=wire_str(raw, "fragment_endpoint"),
            fragment_target=wire_str(raw, "fragment_target"),
            fragment_swap=wire_str(raw, "fragment_swap") or "outerHTML",
            facets=wire_bool(raw, "facets"),
            facets_refresh_mode=wire_literal(
                raw, "facets_refresh_mode", GRIDVIEW_FILTERS_FACETS_REFRESH_MODES, "spec"
            ),
            facet_params=wire_str_tuple(raw, "facet_params"),
            facets_endpoint=wire_str(raw, "facets_endpoint"),
            drawer_layout=wire_literal(
                raw, "drawer_layout", GRIDVIEW_FILTER_DRAWER_LAYOUTS, "compact"
            ),
            drawer_sections=_each(raw, "drawer_sections", decode_filter_drawer_section),
            drawer_search=wire_bool(raw, "drawer_search", True),
        )
    if block_type == "actions":
        return GridViewActions(
            **common,
            presentation=wire_literal(
                raw, "presentation", GRIDVIEW_ACTIONS_PRESENTATIONS, "inline"
            ),
            items=_each(raw, "items", decode_action),
        )
    if block_type == "table":
        return GridViewTable(
            **common,
            backend=wire_literal(raw, "backend", GRIDVIEW_TABLE_BACKENDS, "simple"),
            columns=_each(raw, "columns", decode_column),
            column_source=_optional(raw, "column_source", decode_column_source),
            rows=_each(raw, "rows", wire_json_object),
            datasource=_optional(raw, "datasource", decode_datasource),
            header=_object(raw, "header", decode_table_header),
            search_mode=wire_literal(raw, "search_mode", GRIDVIEW_TABLE_SEARCH_MODES, "global"),
            sort=_object(raw, "sort", decode_sort_state),
            settings=_table_settings(raw),
            edit=_optional(raw, "edit", decode_table_edit),
            assets=_each(raw, "assets", decode_template_asset),
            row_action=_optional(raw, "row_action", decode_action),
            footer=_optional(raw, "footer", decode_table_footer),
            empty_message=wire_str(raw, "empty_message"),
            empty_action_label=wire_str(raw, "empty_action_label"),
            empty_action_href=wire_str(raw, "empty_action_href"),
            loading_label=wire_str(raw, "loading_label"),
            per_page=wire_int(raw, "per_page"),
            pagination=_optional(raw, "pagination", decode_table_pagination),
            striped=wire_bool(raw, "striped"),
            hide_sole_section_header=wire_bool(raw, "hide_sole_section_header", True),
        )
    if block_type == "charts":
        return GridViewCharts(
            **common,
            charts=_each(
                raw,
                "charts",
                lambda item: GridViewChart(
                    id=wire_str(item, "id"),
                    type=wire_literal(item, "type", GRIDVIEW_CHART_TYPES, "bar"),
                    title=wire_str(item, "title"),
                    x=wire_str(item, "x"),
                    y=wire_str_tuple(item, "y"),
                    data=_each(item, "data", wire_json_object),
                    options=_object(item, "options", _chart_options),
                ),
            ),
            presentation=wire_literal(raw, "presentation", GRIDVIEW_CHARTS_PRESENTATIONS, "grid"),
            filters=wire_optional_str(raw, "filters"),
        )
    if block_type == "kpi":
        return GridViewKpi(
            **common,
            items=_each(
                raw,
                "items",
                lambda item: KpiSpec(
                    label=wire_str(item, "label"),
                    format=wire_literal(
                        item, "format", GRIDVIEW_COLUMN_FORMATS, ColumnFormat.NUMBER
                    ),
                    aggregate=wire_literal(
                        item, "aggregate", GRIDVIEW_KPI_AGGREGATES, KpiAggregate.COUNT
                    ),
                    column_key=wire_optional_str(item, "column_key"),
                    tone=wire_literal(item, "tone", GRIDVIEW_KPI_TONES, "default"),
                    icon=wire_optional_str(item, "icon"),
                    value=wire_optional_number(item, "value"),
                    currency_formatter=_optional(
                        item, "currency_formatter", decode_currency_formatter
                    ),
                    subtitle=wire_optional_str(item, "subtitle"),
                    delta=wire_optional_str(item, "delta"),
                    delta_tone=(
                        None
                        if item.get("delta_tone") is None
                        else (
                            "muted"
                            if wire_literal(item, "delta_tone", GRIDVIEW_KPI_TONES, "default")
                            == "muted"
                            else "success"
                            if wire_literal(item, "delta_tone", GRIDVIEW_KPI_TONES, "default")
                            == "success"
                            else "warning"
                            if wire_literal(item, "delta_tone", GRIDVIEW_KPI_TONES, "default")
                            == "warning"
                            else "danger"
                            if wire_literal(item, "delta_tone", GRIDVIEW_KPI_TONES, "default")
                            == "danger"
                            else "default"
                        )
                    ),
                    href=wire_optional_str(item, "href"),
                    tooltip=wire_optional_str(item, "tooltip"),
                ),
            ),
            presentation=wire_literal(raw, "presentation", GRIDVIEW_KPI_PRESENTATIONS, "strip"),
        )
    if block_type == "cards":
        return GridViewCards(
            **common,
            cards=_each(
                raw,
                "cards",
                lambda item: GridViewCard(
                    id=wire_str(item, "id"),
                    title=wire_str(item, "title"),
                    subtitle=wire_str(item, "subtitle"),
                    value=wire_str(item, "value"),
                    href=wire_str(item, "href"),
                    icon=wire_str(item, "icon"),
                    tone=wire_literal(item, "tone", GRIDVIEW_CARD_TONES, ""),
                    badge=wire_str(item, "badge"),
                    delta=wire_str(item, "delta"),
                    delta_tone=(
                        None
                        if item.get("delta_tone") is None
                        else (
                            "muted"
                            if wire_literal(item, "delta_tone", GRIDVIEW_KPI_TONES, "default")
                            == "muted"
                            else "success"
                            if wire_literal(item, "delta_tone", GRIDVIEW_KPI_TONES, "default")
                            == "success"
                            else "warning"
                            if wire_literal(item, "delta_tone", GRIDVIEW_KPI_TONES, "default")
                            == "warning"
                            else "danger"
                            if wire_literal(item, "delta_tone", GRIDVIEW_KPI_TONES, "default")
                            == "danger"
                            else "default"
                        )
                    ),
                    tooltip=wire_str(item, "tooltip"),
                    meta=_object(item, "meta", wire_json_object),
                ),
            ),
            presentation=wire_literal(raw, "presentation", GRIDVIEW_CARDS_PRESENTATIONS, "grid"),
        )
    if block_type == "card_groups":
        return GridViewCardGroups(
            **common,
            groups=_each(
                raw,
                "groups",
                lambda item: GridViewCardGroup(
                    id=wire_str(item, "id"),
                    title=wire_str(item, "title"),
                    tone=wire_literal(item, "tone", GRIDVIEW_KPI_TONES, "default"),
                    items=wire_str_tuple(item, "items"),
                    count=wire_str_or_int(item, "count", 0),
                    empty_message=wire_str(item, "empty_message", "—"),
                ),
            ),
        )
    if block_type == "tabs":
        return GridViewTabs(
            **common,
            tabs=_each(
                raw,
                "tabs",
                lambda item: GridViewTab(
                    id=wire_str(item, "id"),
                    label=wire_str(item, "label"),
                    area=wire_str(item, "area"),
                    block=wire_str(item, "block"),
                    active=wire_bool(item, "active"),
                    disabled=wire_bool(item, "disabled"),
                    badge=wire_str(item, "badge"),
                    badge_tone=wire_semantic_tone(wire_str(item, "badge_tone")),
                ),
            ),
            presentation=wire_literal(raw, "presentation", GRIDVIEW_TABS_PRESENTATIONS, "tabs"),
        )
    if block_type == "nav":
        return GridViewNav(
            **common,
            presentation=wire_literal(raw, "presentation", GRIDVIEW_NAV_PRESENTATIONS, "menu"),
            items=_each(raw, "items", decode_nav_item),
            levels=_each(raw, "levels", decode_nav_level),
            search_placeholder=wire_str(raw, "search_placeholder"),
            allow_create=wire_bool(raw, "allow_create"),
            saved_searches=wire_bool(raw, "saved_searches"),
        )
    if block_type == "content":
        return GridViewContent(
            **common,
            role=wire_literal(raw, "role", GRIDVIEW_CONTENT_ROLES, "text"),
            body=wire_str(raw, "body"),
            tone=wire_semantic_tone(wire_str(raw, "tone")),
            dismissible=wire_bool(raw, "dismissible"),
        )
    if block_type == "form":
        return GridViewForm(
            **common,
            presentation=wire_literal(raw, "presentation", GRIDVIEW_FORM_PRESENTATIONS, "stack"),
            fields=_each(raw, "fields", decode_field),
            fieldsets=_each(raw, "fieldsets", decode_fieldset),
            values=_object(raw, "values", wire_json_object),
            errors=_object(raw, "errors", _form_errors),
            translations=_optional(raw, "translations", decode_translation_envelope),
            submit=_optional(raw, "submit", decode_action),
            method=wire_literal(raw, "method", GRIDVIEW_FORM_METHODS, "post"),
            endpoint=wire_str(raw, "endpoint"),
        )
    if block_type == "overlay":
        return GridViewOverlay(
            **common,
            presentation=wire_literal(raw, "presentation", GRIDVIEW_OVERLAY_PRESENTATIONS, "modal"),
            spec=_optional(raw, "spec", _decode_spec),
            content=wire_optional_str(raw, "content"),
            size=wire_literal(raw, "size", GRIDVIEW_OVERLAY_SIZES, "lg"),
            close_on_backdrop=wire_bool(raw, "close_on_backdrop", True),
            close_on_escape=wire_bool(raw, "close_on_escape", True),
        )
    if block_type == "template":
        return GridViewTemplate(
            **common,
            mode=wire_literal(raw, "mode", GRIDVIEW_TEMPLATE_MODES, "file"),
            template=wire_str(raw, "template"),
            context=_object(raw, "context", wire_json_object),
            html=wire_str(raw, "html"),
            assets=_each(raw, "assets", decode_template_asset),
        )
    if block_type == "gallery":
        return GridViewGallery(
            **common,
            images=_each(raw, "images", decode_image_source),
            datasource=_optional(raw, "datasource", decode_datasource),
            presentation=wire_literal(raw, "presentation", GRIDVIEW_GALLERY_PRESENTATIONS, "grid"),
            columns=wire_int(raw, "columns"),
            aspect=wire_str(raw, "aspect"),
            lightbox=wire_bool(raw, "lightbox", True),
        )
    if block_type == "image":
        return GridViewImage(
            **common,
            image=_at("image", raw.get("image", {"id": common["id"]}), decode_image_source),
            fit=wire_literal(raw, "fit", GRIDVIEW_IMAGE_FITS, "cover"),
            aspect=wire_str(raw, "aspect"),
        )
    raise WireError(f"unknown block type {block_type!r}", "type")


# --- spec --------------------------------------------------------------------


def decode_area(raw: Mapping[str, object]) -> GridViewArea:
    """Decode one layout area node (recursive)."""
    check_wire_depth(raw)
    return _decode_area(raw)


def _decode_area(raw: Mapping[str, object]) -> GridViewArea:
    """Decode an area tree whose depth the caller has checked."""
    return GridViewArea(
        id=wire_str(raw, "id", "root"),
        type=wire_literal(raw, "type", GRIDVIEW_AREA_TYPES, "stack"),
        blocks=wire_str_tuple(raw, "blocks"),
        areas=_each(raw, "areas", _decode_area),
        style=_object(raw, "style", decode_style),
        extra=_object(raw, "extra", wire_json_object),
    )


def _decode_meta(raw: Mapping[str, object]) -> GridViewMeta:
    return GridViewMeta(
        title=wire_str(raw, "title"),
        subtitle=wire_str(raw, "subtitle"),
        icon=wire_str(raw, "icon"),
        description=wire_str(raw, "description"),
    )


def decode_config(raw: Mapping[str, object]) -> GridViewConfig:
    """Decode page-level host configuration."""
    return GridViewConfig(
        htmx=wire_bool(raw, "htmx", True),
        template=wire_str(raw, "template"),
        page_state_scope=wire_str(raw, "page_state_scope"),
        currency_formatter=_optional(raw, "currency_formatter", decode_currency_formatter),
        assets=_each(raw, "assets", decode_template_asset),
        lazy=_object(raw, "lazy", decode_lazy_defaults),
    )


def decode_spec(raw: object) -> GridViewSpec:
    """Decode a full GridViewSpec wire object, or raise :class:`WireError`."""
    if not is_wire_mapping(raw):
        raise WireError("expected object for spec")
    check_wire_depth(raw)
    spec = _decode_spec(raw)
    # Defaults can nest the encoded form deeper than the input; it must decode again.
    check_wire_depth(spec)
    return spec


def _decode_spec(wire: Mapping[str, object]) -> GridViewSpec:
    """Decode a spec, or a nested overlay spec, inside the depth checks of :func:`decode_spec`."""
    spec_id = wire_str(wire, "id")
    if not spec_id:
        raise WireError("spec id is required", "id")
    return GridViewSpec(
        id=spec_id,
        title=wire_str(wire, "title"),
        meta=_object(wire, "meta", _decode_meta),
        config=_object(wire, "config", decode_config),
        blocks=_each(wire, "blocks", _decode_block),
        layout=_object(
            wire, "layout", lambda raw: GridViewLayout(root=_object(raw, "root", _decode_area))
        ),
    )
