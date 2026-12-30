/**
 * AUTO-GENERATED from schema/grid-view-spec.v2.json — DO NOT EDIT BY HAND.
 * Regenerate with: cd frontend && npm run gen:types
 * Drift is guarded by frontend gen:types:check + tests/test_ts_schema_parity.py.
 */

export type GridViewBlock =
  | GridViewHeader
  | GridViewToolbar
  | GridViewFilters
  | GridViewActions
  | GridViewTable
  | GridViewCharts
  | GridViewKpi
  | GridViewCards
  | GridViewCardGroups
  | GridViewGallery
  | GridViewImage
  | GridViewTabs
  | GridViewNav
  | GridViewContent
  | GridViewForm
  | GridViewOverlay
  | GridViewTemplate;
export type GridViewHeader = GridViewBlockBase & {
  type?: "header";
  presentation?: "plain" | "entity" | "split" | "compact" | "hero" | "section";
  nav?: string | null;
  entity?: null | GridViewEntity;
  content?: string | null;
  subtitle?: string;
  icon?: string;
  actions?: string | null;
};
export type JsonValue =
  | string
  | number
  | boolean
  | null
  | {
      [k: string]: JsonValue;
    }
  | JsonValue[];
export type GridViewLinkAction = GridViewActionBase & {
  type?: "link";
  href?: string;
  method?: "get" | "post";
};
export type GridViewToolbar = GridViewBlockBase & {
  type?: "toolbar";
  presentation?: "default" | "compact" | "panel";
  search?: null | GridViewSearch;
  filters?: string | null;
  clear_all?: boolean;
  reload?: boolean;
  counters?: GridViewCounter[];
  actions?: string | null;
  target?: string | null;
};
export type GridViewFilters = GridViewBlockBase & {
  type?: "filters";
  presentation?: "toolbar" | "inline" | "panel" | "drawer";
  schema?: GridViewFilter[];
  state?: GridViewFilterState;
  target?: string | null;
  auto_apply?: boolean;
  navigate_on_change?: boolean;
  facets?: boolean;
  facets_refresh_mode?: "spec" | "in_place";
  facet_params?: string[];
  facets_endpoint?: string;
  drawer_layout?: "compact" | "workspace";
  drawer_sections?: GridViewFilterDrawerSection[];
  fragment_endpoint?: string;
  fragment_target?: string;
  fragment_swap?: string;
  drawer_search?: boolean;
} & {
  [k: string]: unknown;
};
export type GridViewFilterValue = string | number | boolean | string[] | SetFilterModel;
export type SetFilterModel =
  | {
      mode: "empty" | "non_empty";
      match: "exact" | "any_token";
    }
  | {
      values: string[];
      match: "exact" | "any_token";
    };
export type GridViewActions = GridViewBlockBase & {
  type?: "actions";
  presentation?: "inline" | "menu" | "split" | "compact";
  items?: GridViewAction[];
};
export type GridViewAction =
  | GridViewExportAction
  | GridViewOverlayAction
  | GridViewLinkAction
  | GridViewButtonAction
  | GridViewSelectAction
  | GridViewMenuAction;
export type GridViewExportAction = GridViewActionBase & {
  type?: "export";
  format?: "pdf" | "xlsx" | "csv";
  endpoint?: string;
  include_state?: boolean;
};
export type GridViewOverlayAction = GridViewActionBase & {
  type?: "overlay";
  overlay?: string;
};
export type GridViewButtonAction = GridViewActionBase & {
  type?: "button";
  action?: string;
};
export type GridViewSelectAction = GridViewActionBase & {
  type?: "select";
  action?: string;
  button_label?: string;
  options?: GridViewSelectOption[];
  default?: string | number | null;
};
export type GridViewMenuAction = GridViewActionBase & {
  type?: "menu";
  items?: GridViewAction[];
};
export type GridViewTable = GridViewBlockBase & {
  type?: "table";
  backend?: "simple" | "ag_grid";
  columns?: GridViewColumn[];
  column_source?: null | GridViewColumnSource;
  rows?: {
    [k: string]: JsonValue;
  }[];
  datasource?: null | GridViewDataSource;
  header?: GridViewTableHeader;
  search_mode?: "global" | "toolbar" | "column" | "disabled";
  sort?: GridViewSortState;
  settings?: null | GridViewTableSettings;
  edit?: null | GridViewTableEdit;
  assets?: GridViewTemplateAsset[];
  row_action?: null | GridViewAction;
  footer?: null | GridViewTableFooter;
  empty_message?: string;
  empty_action_label?: string;
  empty_action_href?: string;
  loading_label?: string;
  per_page?: number;
  pagination?: null | GridViewTablePagination;
  striped?: boolean;
  hide_sole_section_header?: boolean;
};
/**
 * @minItems 1
 */
export type GridViewTableSettings = ["drawer" | "modal", ...("drawer" | "modal")[]];
export type GridViewCharts = GridViewBlockBase & {
  type?: "charts";
  charts: GridViewChart[];
  presentation?: "grid" | "stack" | "tabs" | "single";
  filters?: string | null;
};
export type GridViewKpi = GridViewBlockBase & {
  type?: "kpi";
  items: KpiSpec[];
  presentation?: "strip" | "cards" | "compact";
};
export type GridViewCards = GridViewBlockBase & {
  type?: "cards";
  cards: GridViewCard[];
  presentation?: "list" | "grid" | "tiles" | "panel";
};
export type GridViewCardGroups = GridViewBlockBase & {
  type?: "card_groups";
  groups?: GridViewCardGroup[];
};
export type GridViewGallery = GridViewBlockBase & {
  type?: "gallery";
  images?: GridViewImageSource[];
  datasource?: null | GridViewDataSource;
  presentation?: "grid" | "carousel" | "masonry" | "filmstrip";
  columns?: number;
  aspect?: string;
  lightbox?: boolean;
};
export type GridViewImage = GridViewBlockBase & {
  type?: "image";
  image: GridViewImageSource;
  fit?: "cover" | "contain" | "fill";
  aspect?: string;
};
export type GridViewTabs = GridViewBlockBase & {
  type?: "tabs";
  tabs: GridViewTab[];
  presentation?: "tabs" | "segmented" | "pills";
};
export type GridViewNav = GridViewBlockBase & {
  type?: "nav";
  items: GridViewNavItem[];
  presentation?: "breadcrumbs" | "tabs" | "sidebar" | "menu" | "back" | "tree";
  levels?: GridViewNavLevel[];
  search_placeholder?: string;
  allow_create?: boolean;
  saved_searches?: boolean;
};
export type GridViewContent = GridViewBlockBase & {
  type?: "content";
  role?: "text" | "info" | "formula" | "empty" | "warning" | "callout" | "banner";
  body?: string;
  tone?: "" | "default" | "info" | "success" | "warning" | "danger";
  dismissible?: boolean;
};
export type GridViewForm = GridViewBlockBase & {
  type?: "form";
  presentation?: "stack" | "inline" | "grid" | "panel";
  fields?: GridViewField[];
  fieldsets?: GridViewFieldset[];
  values?: {
    [k: string]: JsonValue;
  };
  errors?: {
    [k: string]: string[];
  };
  translations?: null | GridViewTranslationEnvelope;
  submit?: null | GridViewAction;
  endpoint?: string;
  method?: "get" | "post";
};
export type GridViewOverlay = GridViewBlockBase & {
  type?: "overlay";
  presentation?: "modal" | "drawer" | "popover";
  spec?: null | GridViewSpecV2;
  content?: string | null;
  size?: "sm" | "md" | "lg" | "xl" | "fullscreen";
  close_on_backdrop?: boolean;
  close_on_escape?: boolean;
};
export type GridViewTemplate = GridViewBlockBase & {
  type?: "template";
  mode?: "file" | "raw";
  template?: string;
  context?: {
    [k: string]: JsonValue;
  };
  html?: string;
  assets?: GridViewTemplateAsset[];
};

/**
 * Flat blocks/layout contract for grid-view-spec 2.x. Host supplies rows separately.
 */
export interface GridViewSpecV2 {
  id: string;
  title?: string;
  meta?: GridViewMeta;
  config?: GridViewConfig;
  blocks?: GridViewBlock[];
  layout?: GridViewLayout;
}
export interface GridViewMeta {
  title?: string;
  subtitle?: string;
  icon?: string;
  description?: string;
}
export interface GridViewConfig {
  htmx?: boolean;
  template?: string;
  page_state_scope?: string;
  /**
   * Default for currency columns and KPI items that set no formatter of their own.
   */
  currency_formatter?: {
    currency?: string;
    locale?: string;
    precision?: number;
    show_symbol?: boolean;
    empty_value?: string;
    strict?: boolean;
    symbol_colors?: {
      [k: string]: string;
    };
    precision_by_currency?: {
      [k: string]: number;
    };
  } | null;
  assets?: GridViewTemplateAsset[];
  lazy?: GridViewLazyDefaults;
}
export interface GridViewTemplateAsset {
  id?: string;
  kind?: "script" | "style" | "module";
  src?: string;
  defer?: boolean;
  module?: boolean;
}
export interface GridViewLazyDefaults {
  enabled?: boolean;
  method?: "get" | "post";
  placeholder?: "skeleton" | "spinner" | "empty";
  mode?: "replace" | "merge" | "append";
  timeout_ms?: number;
}
export interface GridViewBlockBase {
  id: string;
  type: string;
  title?: string;
  extra?: {
    [k: string]: JsonValue;
  };
  style?: GridViewStyle;
  trusted_style?: null | GridViewTrustedStyle;
  lazy?: null | GridViewLazyBlock;
}
export interface GridViewStyle {
  width?: "" | "auto" | "full" | "content";
  min_width?: string;
  height?: string;
  min_height?: string;
  overflow?: "" | "visible" | "hidden" | "auto";
  padding?: "" | "none" | "xs" | "sm" | "md" | "lg";
  gap?: "" | "none" | "xs" | "sm" | "md" | "lg";
  tone?: "" | "default" | "muted" | "primary" | "success" | "warning" | "danger";
  surface?: "" | "none" | "plain" | "card" | "panel";
  sticky?: "" | "top" | "bottom";
}
export interface GridViewTrustedStyle {
  css_vars?: {
    [k: string]: string;
  };
}
export interface GridViewLazyBlock {
  endpoint: string;
  trigger?: "load" | "visible" | "manual";
  params?: {
    [k: string]: JsonValue;
  };
  method?: "get" | "post" | null;
  placeholder?: "skeleton" | "spinner" | "empty" | null;
  mode?: "replace" | "merge" | "append" | null;
  timeout_ms?: number | null;
}
export interface GridViewEntity {
  type?: string;
  id?: string;
  title?: string;
  subtitle?: string;
  facts?: GridViewFact[];
  links?: GridViewLinkAction[];
}
export interface GridViewFact {
  label?: string;
  value?: string;
  icon?: string;
  tone?: "" | "muted" | "success" | "warning" | "danger";
}
export interface GridViewActionBase {
  id: string;
  type: string;
  label?: string;
  icon?: string;
  variant?: string;
  tone?: string;
  target?: string;
  disabled?: boolean;
  reason?: string;
  params?: {
    [k: string]: JsonValue;
  };
  confirm?: string | GridViewConfirmConfig | null;
}
export interface GridViewConfirmConfig {
  title?: string;
  message?: string;
  tone?: "default" | "primary" | "warning" | "danger";
  confirm_text?: string;
  cancel_text?: string;
  close_on_backdrop?: boolean;
}
export interface GridViewSearch {
  param?: string;
  value?: string;
  placeholder?: string;
  backend?: "server" | "ag_grid" | "client";
  mode?: "simple" | "smart";
  bind?: string | null;
  saved?: boolean;
  compact?: boolean;
}
export interface GridViewCounter {
  id: string;
  label: string;
  value: string | number;
  tone?: "" | "muted" | "success" | "warning" | "danger";
  field?: string | null;
  total?: number | null;
  server_only?: boolean;
}
export interface GridViewFilter {
  id: string;
  label: string;
  param: string;
  type:
    | "text"
    | "number"
    | "number_range"
    | "select"
    | "grouped_select"
    | "multiselect"
    | "set"
    | "date"
    | "date_range"
    | "boolean";
  scope?: "server" | "client";
  options?: GridViewFilterOption[];
  options_endpoint?: string;
  placeholder?: string;
  select_all?: boolean;
  select_all_label?: string;
  select_all_value?: string;
  all_exclusive?: boolean;
  presets?: GridViewSetPresets;
  default?: null | GridViewFilterValue;
  drawer_control?: "default" | "checklist" | "tree" | "range" | "toggle";
}
export interface GridViewFilterOption {
  value: string;
  label: string;
  children?: GridViewFilterOption[];
  exclusive?: boolean;
  meta?: {};
  count?: number | null;
  disabled?: boolean;
}
export interface GridViewSetPresets {
  select_all?: boolean;
  empty?: boolean;
  non_empty?: boolean;
  auto_empty?: boolean;
}
export interface GridViewFilterState {
  values?: {
    [k: string]: GridViewFilterValue;
  };
}
export interface GridViewFilterDrawerSection {
  id: string;
  label: string;
  filter_ids: string[];
  searchable?: boolean;
  list_size?: "sm" | "md" | "lg";
  panel?: "filters" | "settings";
}
export interface GridViewSelectOption {
  value: string | number;
  label: string;
}
export interface GridViewColumn {
  id: string;
  label: string;
  field?: string;
  type?: "text" | "number" | "currency" | "date" | "datetime" | "boolean" | "link";
  renderer?: string;
  width?: string;
  min_width?: string;
  align?: "" | "left" | "center" | "right";
  sortable?: boolean;
  searchable?: boolean;
  exportable?: boolean;
  wrap?: boolean;
  menu_group?: string;
  editable?: boolean;
  filter?: GridViewFilter | null;
  hidden?: boolean;
  pinned?: "" | "left" | "right";
  extra?: {
    [k: string]: JsonValue;
  };
  currency_formatter?: CurrencyFormatter | null;
  date_time_formatter?: DateTimeFormatter | null;
  editor?: GridViewEditor | null;
  copyable?: boolean;
  header_tooltip?: string;
}
export interface CurrencyFormatter {
  currency?: string;
  locale?: string;
  precision?: number;
  show_symbol?: boolean;
  empty_value?: string;
  strict?: boolean;
  symbol_colors?: {
    [k: string]: string;
  };
  precision_by_currency?: {
    [k: string]: number;
  };
}
export interface DateTimeFormatter {
  format?: "date" | "datetime" | "time" | "iso";
  locale?: string;
  timezone?: string;
  empty_value?: string;
  strict?: boolean;
}
export interface GridViewEditor {
  type?: "text" | "number" | "select" | "checkbox" | "date";
  options?: GridViewSelectOption[];
  display_field?: string;
  empty_label?: string;
  placeholder?: string;
  validators?: GridViewValidator[];
}
export interface GridViewValidator {
  kind:
    | "required"
    | "email"
    | "url"
    | "number"
    | "integer"
    | "min"
    | "max"
    | "min_length"
    | "max_length"
    | "pattern"
    | "domain"
    | "custom";
  value?: string | number | null;
  message?: string;
  name?: string;
}
export interface GridViewColumnSource {
  endpoint: string;
  method?: "get" | "post";
  depends_on?: string[];
  params?: {
    [k: string]: JsonValue;
  };
  anchor?: string;
}
export interface GridViewDataSource {
  endpoint: string;
  method?: "get" | "post";
  params?: {
    [k: string]: JsonValue;
  };
  row_id?: string;
}
export interface GridViewTableHeader {
  groups?: GridViewColumnGroup[];
  groups_order?: string[];
}
export interface GridViewColumnGroup {
  id: string;
  label: string;
  columns?: string[];
}
export interface GridViewSortState {
  by?: GridViewSort[];
}
export interface GridViewSort {
  column: string;
  direction?: "asc" | "desc";
}
export interface GridViewTableEdit {
  mode?: "cell" | "row";
  commit_endpoint?: string;
  commit_callback?: string;
  confirm?: boolean;
}
export interface GridViewTableFooter {
  row?: boolean;
  label?: string;
  label_span?: number;
}
export interface GridViewTablePagination {
  page?: number;
  page_size?: number;
  total?: number;
  mode?: "server" | "client" | "fragment";
  page_param?: string;
  page_size_param?: string;
  fragment_endpoint?: string;
  fragment_target?: string;
  fragment_swap?: string;
  page_endpoint?: string;
  page_size_options?: number[];
}
export interface GridViewChart {
  id: string;
  type?: "bar" | "line" | "pie" | "donut" | "area" | "scatter";
  title?: string;
  x?: string;
  y?: string[];
  data?: {
    [k: string]: JsonValue;
  }[];
  options?: GridViewChartOptions;
}
export interface GridViewChartOptions {
  series?: unknown[];
  label_key?: string;
  value_key?: string;
  group_by?: string;
  aggregate?: "count" | "sum" | "avg" | "min" | "max";
  height?: number;
  orientation?: "vertical" | "horizontal";
  stacked?: boolean;
  data_source?: "static" | "grid_filtered";
  overlay?: {};
  pie_variant?: "center-total";
  tooltip_kind?: "packages";
  y_axis_format?: "number" | "percent" | "symbol";
  y_axis_symbol?: string;
  /**
   * auto follows the page theme; light, dark, or a registered ECharts theme name.
   */
  echarts_theme?: string;
}
export interface KpiSpec {
  label: string;
  format?: "text" | "number" | "currency" | "percent";
  aggregate?: "count" | "sum" | "avg" | "min" | "max";
  column_key?: string | null;
  tone?: "default" | "muted" | "success" | "warning" | "danger";
  icon?: string | null;
  value?: string | number | null;
  currency_formatter?: CurrencyFormatter | null;
  subtitle?: string | null;
  delta?: string | null;
  delta_tone?: "default" | "muted" | "success" | "warning" | "danger" | null;
  href?: string | null;
  tooltip?: string | null;
}
export interface GridViewCard {
  id?: string;
  title?: string;
  subtitle?: string;
  value?: string;
  href?: string;
  icon?: string;
  tone?: "" | "default" | "muted" | "primary" | "success" | "warning" | "danger";
  badge?: string;
  delta?: string;
  delta_tone?: "default" | "muted" | "success" | "warning" | "danger" | null;
  tooltip?: string;
  meta?: {
    [k: string]: JsonValue;
  };
}
export interface GridViewCardGroup {
  id: string;
  title?: string;
  tone?: "default" | "muted" | "success" | "warning" | "danger";
  items?: string[];
  count?: string | number;
  empty_message?: string;
}
export interface GridViewImageSource {
  id: string;
  url?: string;
  alt?: string;
  thumb?: string;
  variants?: GridViewImageVariant[];
  width?: number;
  height?: number;
  href?: string;
  meta?: {
    [k: string]: JsonValue;
  };
}
export interface GridViewImageVariant {
  url: string;
  width?: number;
  height?: number;
  media?: string;
}
export interface GridViewTab {
  id?: string;
  label?: string;
  area?: string;
  block?: string;
  active?: boolean;
  disabled?: boolean;
  badge?: string;
  badge_tone?: string;
}
export interface GridViewNavItem {
  id?: string;
  label?: string;
  href?: string;
  icon?: string;
  active?: boolean;
  disabled?: boolean;
  count?: number | null;
  type?: string;
  parent_id?: string | null;
  children?: GridViewNavItem[];
  extra?: {
    [k: string]: JsonValue;
  };
}
export interface GridViewNavLevel {
  level?: number;
  type?: string;
  label?: string;
  show_count?: boolean;
  count_label?: string;
  can_have_children?: boolean;
  child_type?: string | null;
  selectable?: boolean;
  draggable?: boolean;
  droppable?: boolean;
  accept_drop_types?: string[];
  actions?: string[];
  extra?: {
    [k: string]: JsonValue;
  };
}
export interface GridViewField {
  name: string;
  label?: string;
  type?: "text" | "textarea" | "number" | "select" | "multiselect" | "date" | "date_range" | "boolean" | "file";
  localized?: boolean;
  widget?: string;
  options?: GridViewFilterOption[];
  required?: boolean;
  default?: JsonValue;
  placeholder?: string;
  help?: string;
  validators?: GridViewValidator[];
  visible_when?: null | GridViewFieldCondition;
  extra?: {
    [k: string]: JsonValue;
  };
}
export interface GridViewFieldCondition {
  field: string;
  equals?: JsonValue;
}
export interface GridViewFieldset {
  id: string;
  label?: string;
  fields?: string[];
  columns?: number;
}
export interface GridViewTranslationEnvelope {
  locales: GridViewLocale[];
  default_locale: string;
  fallback_locale?: string | null;
  values?: {
    [k: string]: {
      [k: string]: JsonValue;
    };
  };
  errors?: {
    [k: string]: {
      [k: string]: string[];
    };
  };
}
export interface GridViewLocale {
  code: string;
  label: string;
}
export interface GridViewLayout {
  root?: GridViewArea;
}
export interface GridViewArea {
  id: string;
  type?: "stack" | "grid" | "sidebar" | "split" | "tabs" | "modal" | "table-card";
  blocks?: string[];
  areas?: GridViewArea[];
  style?: GridViewStyle;
  extra?: {
    [k: string]: JsonValue;
  };
}
