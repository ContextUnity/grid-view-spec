# Composer checklist

Quick routing when authoring a page:

| Need | Use |
|------|-----|
| Page identity | `GridViewHeader` |
| Section heading | `GridViewHeader(presentation="section")` |
| Entity aside | `GridViewHeader.content` → `GridViewTemplate` id |
| Breadcrumbs, links | `GridViewNav` |
| Resource tree | `GridViewNav(presentation="tree")` |
| Page-wide toolbar | `GridViewToolbar` at root, `target=None` |
| Table-bound toolbar | `GridViewToolbar` in `table-card`, `target=table_id` |
| Filters | `GridViewFilters` (`target=None` or scoped block id) |
| Search | `GridViewSearch` inside toolbar (one per table) |
| Commands / export | `GridViewActions` |
| Tabular data | `GridViewTable` |
| Dynamic columns | `GridViewTable.column_source` |
| Inline editing | `GridViewTable.edit` + `GridViewColumn.editable`, optional `GridViewColumn.editor` |
| Custom cell | `GridViewColumn.renderer` |
| Column checklist filter | `GridViewColumn.filter` with `type="set"` |
| KPI / charts | `GridViewKpi`, `GridViewCharts` |
| Cards, titled lists | `GridViewCards`, `GridViewCardGroups` |
| Images | `GridViewGallery`, `GridViewImage` |
| Notice, callout | `GridViewContent` |
| Tabs | `GridViewTabs` |
| Declarative form | `GridViewForm` |
| Bespoke wizard/UI | `GridViewTemplate` |
| Modal / drawer | `GridViewOverlay` |
| Placement | `GridViewLayout` + `GridViewArea` |

Hard separation:

- definitions → `spec.blocks`
- placement → `spec.layout`
- page filter schema → `GridViewFilters`
- toolbar → layout block, never embedded in table template
