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
from typing import TypedDict, TypeVar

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
    GridViewSetPresets,
    decode_filter_value,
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
    wire_json_object,
    wire_json_value,
    wire_literal,
    wire_number,
    wire_optional_int,
    wire_optional_literal,
    wire_optional_number,
    wire_optional_str,
    wire_str,
    wire_str_tuple,
)

T = TypeVar("T")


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
    """Decode the list of objects ``raw[key]``; absent or null is an empty list."""
    value = raw.get(key)
    if value is None:
        return ()
    if not is_object_list(value):
        raise WireError("expected a list of objects", key)
    try:
        return tuple(_at(index, item, decode) for index, item in enumerate(value))
    except WireError as exc:
        raise exc.inside(key)


def _object(raw: Mapping[str, object], key: str, decode: Callable[[Mapping[str, object]], T]) -> T:
    """Decode the object ``raw[key]``; an absent one gives the defaults."""
    return _at(key, raw.get(key, {}), decode)


def _optional(
    raw: Mapping[str, object], key: str, decode: Callable[[Mapping[str, object]], T]
) -> T | None:
    """Decode the object ``raw[key]``; anything but an object is ``None``."""
    value = raw.get(key)
    return _at(key, value, decode) if is_wire_mapping(value) else None


def wire_str_or_int(value: object) -> str | int:
    """Return a select value accepted by the typed action contract."""
    if isinstance(value, str):
        return value
    if isinstance(value, int) and not isinstance(value, bool):
        return value
    return ""


def wire_optional_str_or_int(value: object) -> str | int | None:
    """Return a select default while preserving an explicit ``None``."""
    if value is None:
        return None
    return wire_str_or_int(value)


# --- shared leaves -----------------------------------------------------------


def decode_style(raw: Mapping[str, object]) -> GridViewStyle:
    """Decode a :class:`GridViewStyle` from wire fields."""
    return GridViewStyle(
        width=wire_literal(raw, "width", GRIDVIEW_STYLE_WIDTHS, ""),
        min_width=wire_str(raw.get("min_width")),
        height=wire_str(raw.get("height")),
        min_height=wire_str(raw.get("min_height")),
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
        css_vars=_object(raw, "css_vars", lambda css: {key: str(item) for key, item in css.items()})
    )


def decode_lazy_block(raw: Mapping[str, object]) -> GridViewLazyBlock:
    """Decode per-block lazy-load configuration."""
    return GridViewLazyBlock(
        endpoint=wire_str(raw.get("endpoint")),
        trigger=wire_literal(raw, "trigger", GRIDVIEW_LAZY_TRIGGERS, "visible"),
        params=wire_json_object(raw.get("params", {})),
        method=wire_optional_literal(raw.get("method"), GRIDVIEW_LAZY_HTTP_METHODS),
        placeholder=wire_optional_literal(raw.get("placeholder"), GRIDVIEW_LAZY_PLACEHOLDERS),
        mode=wire_optional_literal(raw.get("mode"), GRIDVIEW_LAZY_MODES),
        timeout_ms=wire_optional_int(raw.get("timeout_ms")),
    )


def decode_lazy_defaults(raw: Mapping[str, object]) -> GridViewLazyDefaults:
    """Decode page-level lazy-load defaults from ``config.lazy``."""
    return GridViewLazyDefaults(
        enabled=wire_bool(raw.get("enabled")),
        method=wire_literal(raw, "method", GRIDVIEW_LAZY_HTTP_METHODS, "get"),
        placeholder=wire_literal(raw, "placeholder", GRIDVIEW_LAZY_PLACEHOLDERS, "skeleton"),
        mode=wire_literal(raw, "mode", GRIDVIEW_LAZY_MODES, "replace"),
        timeout_ms=wire_int(raw.get("timeout_ms"), 30000),
    )


def decode_template_asset(raw: Mapping[str, object]) -> GridViewTemplateAsset:
    """Decode a script/style asset reference."""
    return GridViewTemplateAsset(
        id=wire_str(raw.get("id")),
        kind=wire_literal(raw, "kind", GRIDVIEW_TEMPLATE_ASSET_KINDS, "script"),
        src=wire_str(raw.get("src")),
        defer=wire_bool(raw.get("defer")),
        module=wire_bool(raw.get("module")),
    )


# --- actions -----------------------------------------------------------------


def _decode_action_semantic(
    raw: Mapping[str, object],
) -> tuple[str, GridViewActionVariant, GridViewSemanticTone]:
    """Return ``(icon, variant, tone)`` for any action wire object."""
    icon = wire_str(raw.get("icon"))
    variant = wire_action_variant(raw.get("variant"))
    tone = wire_semantic_tone(raw.get("tone"))
    return icon, variant, tone


def decode_confirm_config(value: object) -> GridViewConfirmConfig | str | None:
    """Decode a confirmation configuration or string."""
    if isinstance(value, str):
        return value.strip() or None
    if is_wire_mapping(value):
        return _at("confirm", value, _decode_confirm_object)
    return None


def _decode_confirm_object(raw: Mapping[str, object]) -> GridViewConfirmConfig:
    return GridViewConfirmConfig(
        title=wire_str(raw.get("title", "Confirmation")),
        message=wire_str(raw.get("message", "")),
        tone=wire_literal(raw, "tone", GRIDVIEW_CONFIRM_TONES, "default"),
        confirm_text=wire_str(raw.get("confirm_text", "Confirm")),
        cancel_text=wire_str(raw.get("cancel_text", "Cancel")),
        close_on_backdrop=wire_bool(raw.get("close_on_backdrop", True)),
    )


def decode_link_action(raw: Mapping[str, object]) -> GridViewLinkAction:
    """Decode a link action (also used inside entity headers and menus)."""
    icon, variant, tone = _decode_action_semantic(raw)
    return GridViewLinkAction(
        id=wire_str(raw.get("id")),
        label=wire_str(raw.get("label")),
        icon=icon,
        variant=variant,
        tone=tone,
        target=wire_str(raw.get("target")),
        disabled=wire_bool(raw.get("disabled")),
        reason=wire_str(raw.get("reason")),
        params=wire_json_object(raw.get("params", {})),
        href=wire_str(raw.get("href")),
        method=wire_literal(raw, "method", GRIDVIEW_HTTP_METHODS, "get"),
        confirm=decode_confirm_config(raw.get("confirm")),
    )


def _decode_select_option(raw: Mapping[str, object]) -> GridViewSelectOption:
    return GridViewSelectOption(
        value=wire_str_or_int(raw.get("value")), label=wire_str(raw.get("label"))
    )


def decode_action(raw: Mapping[str, object]) -> GridViewAction:
    """Decode any action variant, dispatching on the ``type`` field."""
    action_type = wire_str(raw.get("type"))
    action_id = wire_str(raw.get("id"))
    label = wire_str(raw.get("label"))
    icon, variant, tone = _decode_action_semantic(raw)
    target = wire_str(raw.get("target"))
    disabled = wire_bool(raw.get("disabled"))
    reason = wire_str(raw.get("reason"))
    params = wire_json_object(raw.get("params", {}))
    confirm = decode_confirm_config(raw.get("confirm"))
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
            endpoint=wire_str(raw.get("endpoint")),
            include_state=wire_bool(raw.get("include_state", True)),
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
            overlay=wire_str(raw.get("overlay")),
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
            action=wire_str(raw.get("action")),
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
            action=wire_str(raw.get("action")),
            button_label=wire_str(raw.get("button_label")),
            options=_each(raw, "options", _decode_select_option),
            default=wire_optional_str_or_int(raw.get("default")),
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
        value=wire_str(raw.get("value")),
        label=wire_str(raw.get("label")),
        children=_each(raw, "children", decode_filter_option),
        exclusive=wire_bool(raw.get("exclusive")),
        meta=wire_json_object(raw.get("meta", {})),
        count=wire_optional_int(raw.get("count")),
        disabled=wire_bool(raw.get("disabled")),
    )


def decode_set_presets(raw: Mapping[str, object]) -> GridViewSetPresets:
    """Decode preset toggles for set-type filters."""
    return GridViewSetPresets(
        select_all=wire_bool(raw.get("select_all", True)),
        empty=wire_bool(raw.get("empty")),
        non_empty=wire_bool(raw.get("non_empty")),
        auto_empty=wire_bool(raw.get("auto_empty", True)),
    )


def decode_filter(raw: Mapping[str, object]) -> GridViewFilter:
    """Decode a single filter schema entry."""
    default_raw = raw.get("default")
    return GridViewFilter(
        id=wire_str(raw.get("id")),
        label=wire_str(raw.get("label")),
        param=wire_str(raw.get("param")),
        type=wire_literal(raw, "type", GRIDVIEW_FILTER_TYPES, "text"),
        scope=wire_literal(raw, "scope", GRIDVIEW_FILTER_SCOPES, "server"),
        options=_each(raw, "options", decode_filter_option),
        options_endpoint=wire_str(raw.get("options_endpoint")),
        placeholder=wire_str(raw.get("placeholder")),
        select_all=wire_bool(raw.get("select_all")),
        select_all_label=wire_str(raw.get("select_all_label")),
        select_all_value=wire_str(raw.get("select_all_value", "__all__")),
        all_exclusive=wire_bool(raw.get("all_exclusive")),
        presets=_optional(raw, "presets", decode_set_presets) or GridViewSetPresets(),
        default=None if default_raw is None else decode_filter_value(default_raw),
        drawer_control=wire_literal(
            raw, "drawer_control", GRIDVIEW_FILTER_DRAWER_CONTROLS, "default"
        ),
    )


def decode_filter_drawer_section(raw: Mapping[str, object]) -> GridViewFilterDrawerSection:
    """Decode a workspace drawer section without accepting untyped filter ids."""
    raw_filter_ids = raw.get("filter_ids")
    filter_ids = (
        tuple(item for item in raw_filter_ids if isinstance(item, str))
        if is_object_list(raw_filter_ids)
        else ()
    )
    return GridViewFilterDrawerSection(
        id=wire_str(raw.get("id")),
        label=wire_str(raw.get("label")),
        filter_ids=filter_ids,
        searchable=wire_bool(raw.get("searchable")),
        list_size=wire_literal(raw, "list_size", GRIDVIEW_FILTER_DRAWER_LIST_SIZES, "md"),
        panel=wire_literal(raw, "panel", GRIDVIEW_FILTER_DRAWER_PANELS, "filters"),
    )


def decode_filter_state(raw: Mapping[str, object]) -> GridViewFilterState:
    """Decode active filter values keyed by param name."""
    return GridViewFilterState(
        values=_object(
            raw,
            "values",
            lambda values: {key: decode_filter_value(item) for key, item in values.items()},
        )
    )


# --- header ------------------------------------------------------------------


def decode_fact(raw: Mapping[str, object]) -> GridViewFact:
    """Decode one entity fact row in a header block."""
    return GridViewFact(
        label=wire_str(raw.get("label")),
        value=wire_str(raw.get("value")),
        icon=wire_str(raw.get("icon")),
        tone=wire_literal(raw, "tone", GRIDVIEW_FACT_TONES, ""),
    )


def decode_entity(raw: Mapping[str, object]) -> GridViewEntity:
    """Decode the entity panel attached to a header block."""
    return GridViewEntity(
        type=wire_str(raw.get("type")),
        id=wire_str(raw.get("id")),
        title=wire_str(raw.get("title")),
        subtitle=wire_str(raw.get("subtitle")),
        facts=_each(raw, "facts", decode_fact),
        links=_each(raw, "links", decode_link_action),
    )


# --- toolbar -----------------------------------------------------------------


def decode_search(raw: Mapping[str, object]) -> GridViewSearch:
    """Decode toolbar search configuration."""
    return GridViewSearch(
        param=wire_str(raw.get("param", "q")),
        value=wire_str(raw.get("value")),
        placeholder=wire_str(raw.get("placeholder")),
        backend=wire_literal(raw, "backend", GRIDVIEW_SEARCH_BACKENDS, "server"),
        mode=wire_literal(raw, "mode", GRIDVIEW_SEARCH_MODES, "smart"),
        bind=wire_optional_str(raw.get("bind")),
        saved=wire_bool(raw.get("saved", True)),
        compact=wire_bool(raw.get("compact", True)),
    )


def decode_counter(raw: Mapping[str, object]) -> GridViewCounter:
    """Decode a toolbar counter badge."""
    field_raw = raw.get("field")
    field = wire_str(field_raw) if field_raw not in (None, "") else None
    total_raw = raw.get("total")
    total = max(0, wire_int(total_raw)) if total_raw not in (None, "") else None
    return GridViewCounter(
        id=wire_str(raw.get("id")),
        label=wire_str(raw.get("label")),
        value=wire_number(raw.get("value")),
        tone=wire_literal(raw, "tone", GRIDVIEW_COUNTER_TONES, ""),
        field=field,
        total=total,
        server_only=wire_bool(raw.get("server_only")),
    )


# --- table -------------------------------------------------------------------


def decode_column_source(raw: Mapping[str, object]) -> GridViewColumnSource:
    """Decode dynamic column metadata fetched from an endpoint."""
    return GridViewColumnSource(
        endpoint=wire_str(raw.get("endpoint")),
        method=wire_literal(raw, "method", GRIDVIEW_DATASOURCE_METHODS, "get"),
        depends_on=wire_str_tuple(raw.get("depends_on")),
        params=wire_json_object(raw.get("params", {})),
        anchor=wire_str(raw.get("anchor")),
    )


def _positive_int_tuple(value: object) -> tuple[int, ...]:
    if is_object_list(value):
        values: list[object] | tuple[object, ...] = value
    elif is_object_tuple(value):
        values = value
    else:
        return ()
    return tuple(number for item in values if (number := wire_int(item)) > 0)


def decode_datasource(raw: Mapping[str, object]) -> GridViewDataSource:
    """Decode a table or gallery row datasource."""
    return GridViewDataSource(
        endpoint=wire_str(raw.get("endpoint")),
        method=wire_literal(raw, "method", GRIDVIEW_DATASOURCE_METHODS, "get"),
        params=wire_json_object(raw.get("params", {})),
        row_id=wire_str(raw.get("row_id", "id")),
    )


def decode_sort_state(raw: Mapping[str, object]) -> GridViewSortState:
    """Decode table sort order."""
    return GridViewSortState(
        by=_each(
            raw,
            "by",
            lambda item: GridViewSort(
                column=wire_str(item.get("column")),
                direction=wire_literal(item, "direction", GRIDVIEW_SORT_DIRECTIONS, "asc"),
            ),
        )
    )


def decode_table_settings(raw: object) -> GridViewTableSettings | None:
    """Decode the selected column-settings surfaces."""
    if not is_object_list(raw):
        return None
    raw_surfaces = wire_str_tuple(raw)
    if len(raw_surfaces) != len(raw):
        return None
    surfaces = tuple(raw_surfaces)
    return surfaces if is_valid_gridview_table_settings(surfaces) else None


def decode_table_edit(raw: Mapping[str, object]) -> GridViewTableEdit:
    """Decode inline edit configuration for a table."""
    return GridViewTableEdit(
        mode=wire_literal(raw, "mode", GRIDVIEW_TABLE_EDIT_MODES, "cell"),
        commit_endpoint=wire_str(raw.get("commit_endpoint")),
        commit_callback=wire_str(raw.get("commit_callback")),
        confirm=wire_bool(raw.get("confirm")),
    )


def decode_table_header(raw: Mapping[str, object]) -> GridViewTableHeader:
    """Decode grouped column header metadata."""
    return GridViewTableHeader(
        groups=_each(
            raw,
            "groups",
            lambda item: GridViewColumnGroup(
                id=wire_str(item.get("id")),
                label=wire_str(item.get("label")),
                columns=wire_str_tuple(item.get("columns")),
            ),
        ),
        groups_order=wire_str_tuple(raw.get("groups_order")),
    )


def decode_table_footer(raw: Mapping[str, object]) -> GridViewTableFooter:
    """Decode optional aggregate footer row settings."""
    return GridViewTableFooter(
        row=wire_bool(raw.get("row")),
        label=wire_str(raw.get("label")),
        label_span=wire_int(raw.get("label_span")),
    )


def decode_table_pagination(raw: Mapping[str, object]) -> GridViewTablePagination:
    """Decode server/client/fragment paging for a simple table."""
    return GridViewTablePagination(
        page=max(1, wire_int(raw.get("page"), default=1)),
        page_size=wire_int(raw.get("page_size"), default=25),
        total=max(0, wire_int(raw.get("total"), default=0)),
        mode=wire_literal(raw, "mode", GRIDVIEW_TABLE_PAGINATION_MODES, "server"),
        page_param=wire_str(raw.get("page_param")) or "page",
        page_size_param=wire_str(raw.get("page_size_param")) or "page_size",
        fragment_endpoint=wire_str(raw.get("fragment_endpoint")),
        fragment_target=wire_str(raw.get("fragment_target")),
        fragment_swap=wire_str(raw.get("fragment_swap")) or "outerHTML",
        page_endpoint=wire_str(raw.get("page_endpoint")),
        page_size_options=_positive_int_tuple(raw.get("page_size_options")),
    )


def decode_currency_formatter(raw: object) -> CurrencyFormatter | None:
    """Decode a currency formatter configuration from untrusted wire input."""
    if not is_wire_mapping(raw):
        return None
    precision = raw.get("precision", 2)
    colors_raw = raw.get("symbol_colors")
    precisions_raw = raw.get("precision_by_currency")
    colors = (
        {key: value for key, value in colors_raw.items() if isinstance(value, str)}
        if is_wire_mapping(colors_raw)
        else {}
    )
    precisions = (
        {key: value for key, value in precisions_raw.items() if type(value) is int}
        if is_wire_mapping(precisions_raw)
        else {}
    )
    return CurrencyFormatter(
        currency=wire_str(raw.get("currency"), default="UAH") or "UAH",
        locale=wire_str(raw.get("locale"), default="uk-UA") or "uk-UA",
        precision=(
            precision
            if isinstance(precision, int)
            and not isinstance(precision, bool)
            and 0 <= precision <= 6
            else 2
        ),
        show_symbol=wire_bool(raw.get("show_symbol"), default=True),
        empty_value=wire_str(raw.get("empty_value"), default="—"),
        strict=wire_bool(raw.get("strict"), default=False),
        symbol_colors=colors,
        precision_by_currency=precisions,
    )


def _decode_date_time_format(value: object) -> DateTimeFormat:
    """Require one of the supported date and time output formats."""
    if value == "date":
        return "date"
    if value == "datetime":
        return "datetime"
    if value == "time":
        return "time"
    if value == "iso":
        return "iso"
    raise WireError("expected date, datetime, time, or iso", "format")


def decode_date_time_formatter(raw: Mapping[str, object]) -> DateTimeFormatter:
    """Decode a date and time formatter, rejecting malformed wire values."""
    format_value = _decode_date_time_format(raw.get("format", "datetime"))
    locale = raw.get("locale", "uk-UA")
    timezone = raw.get("timezone", "UTC")
    empty_value = raw.get("empty_value", "—")
    strict = raw.get("strict", False)
    if not isinstance(locale, str):
        raise WireError("expected a string", "locale")
    if not isinstance(timezone, str):
        raise WireError("expected a string", "timezone")
    if not isinstance(empty_value, str):
        raise WireError("expected a string", "empty_value")
    if not isinstance(strict, bool):
        raise WireError("expected a boolean", "strict")

    return DateTimeFormatter(
        format=format_value,
        locale=locale,
        timezone=timezone,
        empty_value=empty_value,
        strict=strict,
    )


def decode_editor(raw: Mapping[str, object]) -> GridViewEditor:
    """Decode a column editor."""
    return GridViewEditor(
        type=wire_literal(raw, "type", GRIDVIEW_EDITOR_TYPES, "text"),
        options=_each(raw, "options", _decode_select_option),
        display_field=wire_str(raw.get("display_field")),
        empty_label=wire_str(raw.get("empty_label")),
        placeholder=wire_str(raw.get("placeholder")),
        validators=_each(raw, "validators", decode_validator),
    )


def decode_column(raw: Mapping[str, object]) -> GridViewColumn:
    """Decode one table column definition."""
    formatter_raw = raw.get("currency_formatter")
    if formatter_raw is None:
        formatter_raw = raw.get("formatter")
    date_time_formatter_raw = raw.get("date_time_formatter")
    return GridViewColumn(
        id=wire_str(raw.get("id")),
        label=wire_str(raw.get("label")),
        field=wire_str(raw.get("field")),
        type=wire_literal(raw, "type", GRIDVIEW_COLUMN_TYPES, "text"),
        renderer=wire_str(raw.get("renderer")),
        width=wire_str(raw.get("width")),
        min_width=wire_str(raw.get("min_width")),
        align=wire_literal(raw, "align", GRIDVIEW_COLUMN_ALIGNS, ""),
        sortable=wire_bool(raw.get("sortable", True)),
        searchable=wire_bool(raw.get("searchable", True)),
        exportable=wire_bool(raw.get("exportable", True)),
        wrap=wire_bool(raw.get("wrap")),
        menu_group=wire_str(raw.get("menu_group")),
        editable=wire_bool(raw.get("editable")),
        filter=_optional(raw, "filter", decode_filter),
        hidden=wire_bool(raw.get("hidden")),
        pinned=wire_literal(raw, "pinned", GRIDVIEW_COLUMN_PINNEDS, ""),
        extra=wire_json_object(raw.get("extra", {})),
        currency_formatter=decode_currency_formatter(formatter_raw),
        date_time_formatter=(
            None
            if date_time_formatter_raw is None
            else _at("date_time_formatter", date_time_formatter_raw, decode_date_time_formatter)
        ),
        editor=_optional(raw, "editor", decode_editor),
    )


# --- form --------------------------------------------------------------------


def decode_validator(raw: Mapping[str, object]) -> GridViewValidator:
    """Decode a single form field validator rule."""
    return GridViewValidator(
        kind=wire_literal(raw, "kind", GRIDVIEW_VALIDATOR_KINDS, "required"),
        value=wire_optional_number(raw.get("value")),
        message=wire_str(raw.get("message")),
        name=wire_str(raw.get("name")),
    )


def decode_field(raw: Mapping[str, object]) -> GridViewField:
    """Decode one form field definition."""
    condition_raw = raw.get("visible_when")
    return GridViewField(
        name=wire_str(raw.get("name")),
        label=wire_str(raw.get("label")),
        type=wire_literal(raw, "type", GRIDVIEW_FIELD_TYPES, "text"),
        localized=wire_bool(raw.get("localized")),
        widget=wire_str(raw.get("widget")),
        options=_each(raw, "options", decode_filter_option),
        required=wire_bool(raw.get("required")),
        default=wire_json_value(raw.get("default")),
        placeholder=wire_str(raw.get("placeholder")),
        help=wire_str(raw.get("help")),
        validators=_each(raw, "validators", decode_validator),
        visible_when=(
            GridViewFieldCondition(
                field=wire_str(condition_raw.get("field")),
                equals=wire_json_value(condition_raw.get("equals")),
            )
            if is_wire_mapping(condition_raw)
            else None
        ),
        extra=wire_json_object(raw.get("extra", {})),
    )


def decode_fieldset(raw: Mapping[str, object]) -> GridViewFieldset:
    """Decode a grouped set of form fields."""
    return GridViewFieldset(
        id=wire_str(raw.get("id")),
        label=wire_str(raw.get("label")),
        fields=wire_str_tuple(raw.get("fields")),
        columns=wire_int(raw.get("columns"), 1),
    )


def _form_errors(value: object) -> dict[str, tuple[str, ...]]:
    """Decode server-side validation errors keyed by field name."""
    if not is_wire_mapping(value):
        return {}
    return {key: wire_str_tuple(item) for key, item in value.items()}


def _translation_errors(value: object) -> dict[str, dict[str, tuple[str, ...]]]:
    """Decode locale-keyed server-side validation errors."""
    if not is_wire_mapping(value):
        return {}
    errors: dict[str, dict[str, tuple[str, ...]]] = {}
    for locale, raw_errors in value.items():
        if is_wire_mapping(raw_errors):
            errors[locale] = {key: wire_str_tuple(item) for key, item in raw_errors.items()}
    return errors


def decode_locale(raw: Mapping[str, object]) -> GridViewLocale:
    """Decode one declared form locale."""
    return GridViewLocale(code=wire_str(raw.get("code")), label=wire_str(raw.get("label")))


def decode_translation_envelope(raw: Mapping[str, object]) -> GridViewTranslationEnvelope:
    """Decode localized form values and host-authoritative errors."""
    values_raw = raw.get("values", {})
    return GridViewTranslationEnvelope(
        locales=_each(raw, "locales", decode_locale),
        default_locale=wire_str(raw.get("default_locale")),
        fallback_locale=wire_optional_str(raw.get("fallback_locale")),
        values={key: wire_json_object(item) for key, item in values_raw.items()}
        if is_wire_mapping(values_raw)
        else {},
        errors=_translation_errors(raw.get("errors", {})),
    )


# --- media -------------------------------------------------------------------


def decode_image_source(raw: Mapping[str, object]) -> GridViewImageSource:
    """Decode an image or gallery item source."""
    return GridViewImageSource(
        id=wire_str(raw.get("id")),
        url=wire_str(raw.get("url")),
        alt=wire_str(raw.get("alt")),
        thumb=wire_str(raw.get("thumb")),
        variants=_each(
            raw,
            "variants",
            lambda item: GridViewImageVariant(
                url=wire_str(item.get("url")),
                width=wire_int(item.get("width")),
                height=wire_int(item.get("height")),
                media=wire_str(item.get("media")),
            ),
        ),
        width=wire_int(raw.get("width")),
        height=wire_int(raw.get("height")),
        href=wire_str(raw.get("href")),
        meta=wire_json_object(raw.get("meta", {})),
    )


def decode_nav_level(raw: Mapping[str, object]) -> GridViewNavLevel:
    child_type_raw = raw.get("child_type")
    return GridViewNavLevel(
        level=wire_int(raw.get("level")),
        type=wire_str(raw.get("type")),
        label=wire_str(raw.get("label")),
        show_count=wire_bool(raw.get("show_count")),
        count_label=wire_str(raw.get("count_label")),
        can_have_children=wire_bool(raw.get("can_have_children", True)),
        child_type=wire_str(child_type_raw) if isinstance(child_type_raw, str) else None,
        selectable=wire_bool(raw.get("selectable", True)),
        draggable=wire_bool(raw.get("draggable")),
        droppable=wire_bool(raw.get("droppable")),
        accept_drop_types=wire_str_tuple(raw.get("accept_drop_types")),
        actions=wire_str_tuple(raw.get("actions")),
        extra=wire_json_object(raw.get("extra", {})),
    )


def decode_nav_item(raw: Mapping[str, object]) -> GridViewNavItem:
    count_raw = raw.get("count")
    parent_id_raw = raw.get("parent_id")
    return GridViewNavItem(
        id=wire_str(raw.get("id")),
        label=wire_str(raw.get("label")),
        href=wire_str(raw.get("href")),
        icon=wire_str(raw.get("icon")),
        active=wire_bool(raw.get("active")),
        disabled=wire_bool(raw.get("disabled")),
        count=(
            wire_int(count_raw)
            if count_raw is not None and not isinstance(count_raw, bool)
            else None
        ),
        type=wire_str(raw.get("type")),
        parent_id=wire_str(parent_id_raw) if isinstance(parent_id_raw, str) else None,
        children=_each(raw, "children", decode_nav_item),
        extra=wire_json_object(raw.get("extra", {})),
    )


# --- blocks ------------------------------------------------------------------


def _card_group_count(value: object) -> str | int:
    if isinstance(value, bool):
        return 0
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(value)
    if isinstance(value, str):
        return value
    return 0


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
        id=wire_str(raw.get("id")),
        title=wire_str(raw.get("title")),
        extra=wire_json_object(raw.get("extra", {})),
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
    block_type = wire_str(raw.get("type"))

    if block_type == "header":
        return GridViewHeader(
            **common,
            presentation=wire_literal(raw, "presentation", GRIDVIEW_HEADER_PRESENTATIONS, "plain"),
            nav=wire_optional_str(raw.get("nav")),
            entity=_optional(raw, "entity", decode_entity),
            content=wire_optional_str(raw.get("content")),
            subtitle=wire_str(raw.get("subtitle")),
            icon=wire_str(raw.get("icon")),
            actions=wire_optional_str(raw.get("actions")),
        )
    if block_type == "toolbar":
        return GridViewToolbar(
            **common,
            presentation=wire_literal(
                raw, "presentation", GRIDVIEW_TOOLBAR_PRESENTATIONS, "default"
            ),
            search=_optional(raw, "search", decode_search),
            filters=wire_optional_str(raw.get("filters")),
            clear_all=wire_bool(raw.get("clear_all", True)),
            reload=wire_bool(raw.get("reload")),
            counters=_each(raw, "counters", decode_counter),
            actions=wire_optional_str(raw.get("actions")),
            target=wire_optional_str(raw.get("target")),
        )
    if block_type == "filters":
        facet_params = wire_str_tuple(raw.get("facet_params"))
        return GridViewFilters(
            **common,
            presentation=wire_literal(
                raw, "presentation", GRIDVIEW_FILTERS_PRESENTATIONS, "toolbar"
            ),
            schema=_each(raw, "schema", decode_filter),
            state=_object(raw, "state", decode_filter_state),
            target=wire_optional_str(raw.get("target")),
            auto_apply=wire_bool(raw.get("auto_apply", True)),
            navigate_on_change=wire_bool(raw.get("navigate_on_change", True)),
            fragment_endpoint=wire_str(raw.get("fragment_endpoint")),
            fragment_target=wire_str(raw.get("fragment_target")),
            fragment_swap=wire_str(raw.get("fragment_swap")) or "outerHTML",
            facets=wire_bool(raw.get("facets")),
            facets_refresh_mode=wire_literal(
                raw, "facets_refresh_mode", GRIDVIEW_FILTERS_FACETS_REFRESH_MODES, "spec"
            ),
            facet_params=facet_params,
            facets_endpoint=wire_str(raw.get("facets_endpoint")),
            drawer_layout=wire_literal(
                raw, "drawer_layout", GRIDVIEW_FILTER_DRAWER_LAYOUTS, "compact"
            ),
            drawer_sections=_each(raw, "drawer_sections", decode_filter_drawer_section),
            drawer_search=wire_bool(raw.get("drawer_search", True)),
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
            settings=decode_table_settings(raw.get("settings")),
            edit=_optional(raw, "edit", decode_table_edit),
            assets=_each(raw, "assets", decode_template_asset),
            row_action=_optional(raw, "row_action", decode_action),
            footer=_optional(raw, "footer", decode_table_footer),
            empty_message=wire_str(raw.get("empty_message")),
            per_page=wire_int(raw.get("per_page")),
            pagination=_optional(raw, "pagination", decode_table_pagination),
            striped=wire_bool(raw.get("striped")),
            hide_sole_section_header=wire_bool(raw.get("hide_sole_section_header", True)),
        )
    if block_type == "charts":
        return GridViewCharts(
            **common,
            charts=_each(
                raw,
                "charts",
                lambda item: GridViewChart(
                    id=wire_str(item.get("id")),
                    type=wire_literal(item, "type", GRIDVIEW_CHART_TYPES, "bar"),
                    title=wire_str(item.get("title")),
                    x=wire_str(item.get("x")),
                    y=wire_str_tuple(item.get("y")),
                    data=_each(item, "data", wire_json_object),
                    options=wire_json_object(item.get("options", {})),
                ),
            ),
            presentation=wire_literal(raw, "presentation", GRIDVIEW_CHARTS_PRESENTATIONS, "grid"),
            filters=wire_optional_str(raw.get("filters")),
        )
    if block_type == "kpi":
        return GridViewKpi(
            **common,
            items=_each(
                raw,
                "items",
                lambda item: KpiSpec(
                    label=wire_str(item.get("label")),
                    format=wire_literal(
                        item, "format", GRIDVIEW_COLUMN_FORMATS, ColumnFormat.NUMBER
                    ),
                    aggregate=wire_literal(
                        item, "aggregate", GRIDVIEW_KPI_AGGREGATES, KpiAggregate.COUNT
                    ),
                    column_key=wire_optional_str(item.get("column_key")),
                    tone=wire_literal(item, "tone", GRIDVIEW_KPI_TONES, "default"),
                    icon=wire_optional_str(item.get("icon")),
                    value=wire_optional_number(item.get("value")),
                    currency_formatter=decode_currency_formatter(item.get("currency_formatter")),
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
                    id=wire_str(item.get("id")),
                    title=wire_str(item.get("title")),
                    subtitle=wire_str(item.get("subtitle")),
                    value=wire_str(item.get("value")),
                    href=wire_str(item.get("href")),
                    icon=wire_str(item.get("icon")),
                    tone=wire_literal(item, "tone", GRIDVIEW_CARD_TONES, ""),
                    meta=wire_json_object(item.get("meta", {})),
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
                    id=wire_str(item.get("id")),
                    title=wire_str(item.get("title")),
                    tone=wire_literal(item, "tone", GRIDVIEW_KPI_TONES, "default"),
                    items=wire_str_tuple(item.get("items")),
                    count=_card_group_count(item.get("count", 0)),
                    empty_message=wire_str(item.get("empty_message", "—")),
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
                    id=wire_str(item.get("id")),
                    label=wire_str(item.get("label")),
                    area=wire_str(item.get("area")),
                    block=wire_str(item.get("block")),
                    active=wire_bool(item.get("active")),
                    disabled=wire_bool(item.get("disabled")),
                    badge=wire_str(item.get("badge")),
                    badge_tone=wire_semantic_tone(item.get("badge_tone")),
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
            search_placeholder=wire_str(raw.get("search_placeholder")),
            allow_create=wire_bool(raw.get("allow_create")),
            saved_searches=wire_bool(raw.get("saved_searches")),
        )
    if block_type == "content":
        return GridViewContent(
            **common,
            role=wire_literal(raw, "role", GRIDVIEW_CONTENT_ROLES, "text"),
            body=wire_str(raw.get("body")),
            tone=wire_semantic_tone(raw.get("tone")),
            dismissible=wire_bool(raw.get("dismissible")),
        )
    if block_type == "form":
        return GridViewForm(
            **common,
            presentation=wire_literal(raw, "presentation", GRIDVIEW_FORM_PRESENTATIONS, "stack"),
            fields=_each(raw, "fields", decode_field),
            fieldsets=_each(raw, "fieldsets", decode_fieldset),
            values=wire_json_object(raw.get("values", {})),
            errors=_form_errors(raw.get("errors")),
            translations=_optional(raw, "translations", decode_translation_envelope),
            submit=_optional(raw, "submit", decode_action),
            method=wire_literal(raw, "method", GRIDVIEW_FORM_METHODS, "post"),
            endpoint=wire_str(raw.get("endpoint")),
        )
    if block_type == "overlay":
        return GridViewOverlay(
            **common,
            presentation=wire_literal(raw, "presentation", GRIDVIEW_OVERLAY_PRESENTATIONS, "modal"),
            spec=_optional(raw, "spec", _decode_spec),
            content=wire_optional_str(raw.get("content")),
            size=wire_literal(raw, "size", GRIDVIEW_OVERLAY_SIZES, "lg"),
            close_on_backdrop=wire_bool(raw.get("close_on_backdrop", True)),
            close_on_escape=wire_bool(raw.get("close_on_escape", True)),
        )
    if block_type == "template":
        return GridViewTemplate(
            **common,
            mode=wire_literal(raw, "mode", GRIDVIEW_TEMPLATE_MODES, "file"),
            template=wire_str(raw.get("template")),
            context=wire_json_object(raw.get("context", {})),
            html=wire_str(raw.get("html")),
            assets=_each(raw, "assets", decode_template_asset),
        )
    if block_type == "gallery":
        return GridViewGallery(
            **common,
            images=_each(raw, "images", decode_image_source),
            datasource=_optional(raw, "datasource", decode_datasource),
            presentation=wire_literal(raw, "presentation", GRIDVIEW_GALLERY_PRESENTATIONS, "grid"),
            columns=wire_int(raw.get("columns")),
            aspect=wire_str(raw.get("aspect")),
            lightbox=wire_bool(raw.get("lightbox", True)),
        )
    if block_type == "image":
        return GridViewImage(
            **common,
            image=_at("image", raw.get("image", {"id": common["id"]}), decode_image_source),
            fit=wire_literal(raw, "fit", GRIDVIEW_IMAGE_FITS, "cover"),
            aspect=wire_str(raw.get("aspect")),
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
        id=wire_str(raw.get("id", "root")),
        type=wire_literal(raw, "type", GRIDVIEW_AREA_TYPES, "stack"),
        blocks=wire_str_tuple(raw.get("blocks")),
        areas=_each(raw, "areas", _decode_area),
        style=_object(raw, "style", decode_style),
        extra=wire_json_object(raw.get("extra", {})),
    )


def _decode_meta(raw: Mapping[str, object]) -> GridViewMeta:
    return GridViewMeta(
        title=wire_str(raw.get("title")),
        subtitle=wire_str(raw.get("subtitle")),
        icon=wire_str(raw.get("icon")),
        description=wire_str(raw.get("description")),
    )


def decode_config(raw: Mapping[str, object]) -> GridViewConfig:
    """Decode page-level host configuration."""
    return GridViewConfig(
        htmx=wire_bool(raw.get("htmx", True)),
        template=wire_str(raw.get("template")),
        page_state_scope=wire_str(raw.get("page_state_scope")),
        currency_formatter=decode_currency_formatter(raw.get("currency_formatter")),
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
    spec_id = wire_str(wire.get("id"))
    if not spec_id:
        raise WireError("spec id is required", "id")
    return GridViewSpec(
        id=spec_id,
        title=wire_str(wire.get("title")),
        meta=_object(wire, "meta", _decode_meta),
        config=_object(wire, "config", decode_config),
        blocks=_each(wire, "blocks", _decode_block),
        layout=_object(
            wire, "layout", lambda raw: GridViewLayout(root=_object(raw, "root", _decode_area))
        ),
    )
