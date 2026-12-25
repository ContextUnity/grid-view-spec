from __future__ import annotations

from dataclasses import dataclass, field

from grid_view_spec.types.assets import GridViewTemplateAsset
from grid_view_spec.types.formatters import CurrencyFormatter
from grid_view_spec.types.lazy import GridViewLazyDefaults


@dataclass(frozen=True, slots=True)
class GridViewMeta:
    title: str = ""
    subtitle: str = ""
    icon: str = ""
    description: str = ""


@dataclass(frozen=True, slots=True)
class GridViewConfig:
    htmx: bool = True
    template: str = ""
    assets: tuple[GridViewTemplateAsset, ...] = ()
    lazy: GridViewLazyDefaults = field(default_factory=GridViewLazyDefaults)
    page_state_scope: str = ""
    # Default for currency columns and KPI items that set no formatter of their own.
    currency_formatter: CurrencyFormatter | None = None
