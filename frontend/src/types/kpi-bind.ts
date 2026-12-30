/** Mirror of grid_view_spec.types.kpi_bind (maintainer contract). */

export interface KpiSpecDict {
  id?: string;
  label?: string;
  field?: string;
  columnKey?: string;
  column_key?: string;
  aggregate?: string;
  format?: string;
  tone?: string;
  icon?: string;
  subtitle?: string;
  delta?: string;
  deltaTone?: string;
  delta_tone?: string;
  href?: string;
  tooltip?: string;
}

export interface ResolvedKpiDict {
  label?: string;
  valueFmt?: string;
  rawValue?: number;
  tone?: string;
  icon?: string;
  subtitle?: string;
  delta?: string;
  deltaTone?: string;
  delta_tone?: string;
  href?: string;
  tooltip?: string;
}
