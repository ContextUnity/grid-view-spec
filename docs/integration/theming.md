# Theming with CSS tokens

Both table backends — `simple` (server-rendered HTML) and `ag_grid` (AG Grid Community) —
read from one set of CSS custom properties. Override the tokens once and both table types,
plus the toolbar, filters, KPI, cards, and callouts, follow the same palette.

```mermaid
flowchart TD
  PKG[gridviewspec.css: light + dark themes] --> BASE
  HOST[Host override: any --cm-* token] --> BASE
  PKG --> TABLE[--cm-table-* tokens]
  BASE[--cm-bg / --cm-surface / --cm-border / --cm-text / --cm-primary / --cm-hover] --> TABLE
  TABLE --> SIMPLE[.cm-table simple backend]
  AGTHEME[gridviewspec-ag-grid-theme.css] -->|maps --ag-* → --cm-table-*| AG[.ag-theme-quartz ag_grid backend]
  TABLE --> AGTHEME
```

## Token layers

| Layer | Defined by | Examples | Purpose |
|-------|-----------|---------|---------|
| Base `--cm-*` | package (`tokens.css`), light and dark; the host overrides any of them | `--cm-bg`, `--cm-surface`, `--cm-border`, `--cm-text`, `--cm-muted`, `--cm-hover`, `--cm-primary`, `--cm-success`, `--cm-info`, `--cm-warning`, `--cm-danger`, `--cm-violet` | App palette — theme every surface uniformly |
| Derived `--cm-*` | package (`tokens.css`), computed from the base hues | `--cm-primary-soft`, `--cm-accent`, `--cm-accent-{green,blue,amber,red,purple,slate}-{fg,bg}` | Badges, soft selections; follow the base hues in both themes |
| Table `--cm-table-*` | package (`tokens.css`) | `--cm-table-font-size`, `--cm-table-row-height`, `--cm-table-header-bg`, `--cm-table-surface-bg`, `--cm-table-border-color`, `--cm-table-row-hover-bg`, `--cm-table-cell-padding-x` | Table geometry + chrome; derive from base tokens |
| Semantic `--cm-tone-*` | package (`semantic-tones.css`) | `--cm-tone-info-*`, `--cm-tone-success-*`, `--cm-tone-warning-*`, `--cm-tone-danger-*` | Tones for callouts, banners, badges, period pills |
| AG-Grid `--ag-*` | package (`gridviewspec-ag-grid-theme.css`) maps them to `--cm-table-*` / `--cm-*` | `--ag-font-size`, `--ag-row-height`, `--ag-background-color`, `--ag-border-color`, `--ag-header-background-color` | Bridge so AG Grid reads the same tokens as Simple Table |

The package ships a complete light and dark palette, and components take their colours from
tokens, so one override recolours every block.

## Loading the CSS

```django
{% load grid_view_spec %}
{% grid_view_spec_assets part='css' %}          {# gridviewspec.min.css — tokens + all blocks #}
```

`part='css'` is required on every grid page; it defines `--cm-table-*`, `--cm-page-*`,
`--cm-tone-*`, and all block styles. AG Grid pages also need AG Grid's own stylesheets and the
theme bridge that maps `--ag-*` → `--cm-table-*`. The runtime adds them at boot. To have them in
`<head>`, use `{% grid_view_spec_assets part='css' force_ag_grid=True %}`, or mark the request
in the view — see [Template tags](../reference/template-tags.md#page-assets-unified-loader).

For Starlette/Forge, the same files are served from `/static/grid_view_spec/` (see
`grid_view_spec.backends.starlette.static`).

## Overriding tokens

Load the host stylesheet **after** the package CSS. The colour themes have zero specificity
(`:where(...)`), so a plain `:root` rule beats them in any order. The table, page, z-index, and
toast tokens are declared in a plain `:root` rule, where the later stylesheet wins.

```django
{% load static %}
{% load grid_view_spec %}
{% grid_view_spec_assets part='css' %}
<link rel="stylesheet" href="{% static 'app/theme.css' %}?v=2">  {# after gridviewspec.css #}
```

```css
/* app/theme.css — unify both table backends with one palette */
:root {
  --cm-bg: #ffffff;
  --cm-surface: #ffffff;
  --cm-border: rgba(15, 23, 42, 0.12);
  --cm-text: #0f172a;
  --cm-muted: #64748b;
  --cm-primary: #4f46e5;          /* brand accent: buttons, selection, focused chrome */
  --cm-hover: rgba(79, 70, 229, 0.08);
  --cm-stripe-bg: rgba(15, 23, 42, 0.03);
  --cm-table-head-bg: #f1f5f9;    /* table header; does not follow --cm-bg */

  /* Optional: tighten table geometry for both simple + ag_grid */
  --cm-table-font-size: 0.8125rem;
  --cm-table-row-height: 32px;
  --cm-table-cell-padding-x: 10px;
}
```

Because `--cm-table-header-bg: var(--cm-table-head-bg)`,
`--cm-table-surface-bg: var(--cm-table-shell-bg, var(--cm-surface))`,
`--cm-table-border-color: var(--cm-border)`, and
`--cm-table-row-hover-bg: var(--cm-hover)`, setting these tokens on `:root` recolors both table
backends. AG-Grid follows via the theme bridge
(`--ag-background-color: var(--cm-table-surface-bg)`, `--ag-border-color: var(--cm-table-border-color)`, …).

### Override levels

| You set… | Effect |
|----------|--------|
| `--cm-*` base on `:root` | Recolors tables, toolbar, filters, cards, callouts, KPI — everything |
| `--cm-table-*` | Table-only chrome (geometry, header/cell sizing, surface/shadow) without touching other blocks |
| `--cm-table-shell-bg` / `--cm-table-head-bg` | Table shell and header backgrounds. The package sets `--cm-table-head-bg` in both themes; `--cm-table-shell-bg` is unset and falls back to `--cm-surface` |
| `--cm-tone-*` | Semantic tones for callouts/badges/pills. By default they derive from `--cm-info`, `--cm-success`, `--cm-warning`, `--cm-danger` |

## Light and dark themes

Light is the default. The dark theme applies under `data-theme="dark"` or the `dark` class.
Set it on `<html>`:

```html
<html data-theme="dark">
```

The runtime reads the same switch: AG Grid swaps `.ag-theme-quartz` /
`.ag-theme-quartz-dark`, and charts with `echarts_theme="auto"` redraw when the attribute or
class on `<html>` changes. To follow the operating system, set the attribute from
`matchMedia("(prefers-color-scheme: dark)")` in the host.

On a wrapper element the switch changes the base, accent, and tone colours inside it, but not the
table chrome, the AG Grid theme class, or the charts. See [Scoped theming](#scoped-theming-per-grid).

Override a token per theme with the same selectors:

```css
:root { --cm-primary: #4f46e5; }
[data-theme="dark"] { --cm-primary: #818cf8; }
```

Both selectors have the same specificity on `<html>`, so keep the dark rule last.

`--cm-primary-contrast` is the text colour on a `--cm-primary` fill; set it together with the
accent when the accent's lightness changes.

## Scoped theming (per grid)

Override tokens on a wrapper element to theme one grid without affecting the rest of the page:

```html
<div class="doctor-grid-theme">
  {% render_grid_view_spec page.spec page.rows %}
</div>
```

```css
.doctor-grid-theme {
  --cm-primary: #0d9488;       /* teal accent for this grid only */
  --cm-table-row-height: 36px;
  --cm-table-surface-bg: #f0fdfa;
  --cm-table-border-color: #99f6e4;
}
```

Both backends respond to the scope. Set the `--cm-table-*` colour tokens directly here: their
defaults, such as `--cm-table-surface-bg: var(--cm-surface)`, are computed once on `:root`, so
changing `--cm-surface` or `--cm-border` on a wrapper does not change them. The derived
`--cm-primary-soft`, `--cm-accent-*`, and `--cm-tone-*` tokens behave the same way unless the
wrapper has a `data-theme` attribute.

## Tuning table density

Table geometry tokens are safe to override directly — both backends read them:

```css
:root {
  --cm-table-font-size: 0.75rem;       /* row text size */
  --cm-table-line-height: 1.4;
  --cm-table-row-height: 30px;         /* body row height */
  --cm-table-header-height: 34px;      /* header row height */
  --cm-table-cell-padding-x: 10px;     /* horizontal cell padding */
  --cm-table-cell-padding-y: 6px;
  --cm-table-surface-radius: 10px;      /* table card corners */
  --cm-table-filter-panel-width: 320px;/* column filter popover */
}
```

## Reference: token list

| Token | Default / fallback | Used by |
|------|--------------------|---------|
| `--cm-bg` | `#f7f6f2` / `#1b1f29` | Page background, inputs |
| `--cm-surface` | `#ffffff` / `#252b39` | Cards, callouts, filter panels, table shell, menus |
| `--cm-surface-2`, `--cm-surface-3` | `#efede7`, `#e8e5dd` / `#2e3546`, `#374057` | Raised surfaces, skeleton shimmer |
| `--cm-border` | `#dedbd2` / `#394154` | Dividers, table borders, button borders |
| `--cm-text` | `#272b33` / `#e1e6f0` | Body text, cell text |
| `--cm-muted` | `#596273` / `#a6b1c7` | Secondary text, header labels |
| `--cm-hover` | translucent ink / translucent light | Row hover, icon hover bg |
| `--cm-stripe-bg` | translucent ink / translucent light | Zebra stripe rows |
| `--cm-table-head-bg` | `#eceae3` / `#293040` | Table header background |
| `--cm-primary` | `#b85a16` / `#eb9a52` | Accent: primary buttons, selection, focus |
| `--cm-primary-contrast` | `#ffffff` / `#17120c` | Text on a `--cm-primary` fill |
| `--cm-success` | `#157347` / `#58cc99` | Success tone, green badges, active sort/filter icon |
| `--cm-info` | `#1d5fa7` / `#7eb0ea` | Info tone, blue badges |
| `--cm-warning` | `#8a6100` / `#e3b95a` | Warning tone, amber badges |
| `--cm-danger` | `#b8323e` / `#e67c84` | Danger tone, red badges, validation errors |
| `--cm-violet`, `--cm-orange` | `#6944b5`, `#b4550f` / `#b69bec`, `#f0a060` | Purple badges, pinned-column marks |
| `--cm-backdrop` | dark translucent | Overlay and dialog backdrop |
| `--cm-shadow` | theme shadow | Menus and popovers |
| `--cm-table-font-size` | `0.6875rem` | Cell + AG-Grid font size |
| `--cm-table-row-height` | `28px` | Body row height (both backends) |
| `--cm-table-header-height` | `32px` | Header row height (both backends) |
| `--cm-table-cell-padding-x` | `12px` | Horizontal cell padding (both backends) |
| `--cm-table-cell-padding-y` | `8px` | Vertical cell padding |
| `--cm-table-line-height` | `1.35` | Cell line height |
| `--cm-table-header-font-size`, `--cm-table-header-font-weight` | `var(--cm-table-font-size)`, `600` | Header text |
| `--cm-table-header-text-transform`, `--cm-table-header-letter-spacing` | `uppercase`, `0.05em` | Header text |
| `--cm-table-header-bg` | `var(--cm-table-head-bg)` | Header background |
| `--cm-table-surface-bg` | `var(--cm-surface)` | Table card background |
| `--cm-table-border-color` | `var(--cm-border)` | Table + AG-Grid border color |
| `--cm-table-row-hover-bg` | `var(--cm-hover)` | Row hover background |
| `--cm-table-row-stripe-bg` | `var(--cm-stripe-bg)` | Zebra stripe background |
| `--cm-table-header-divider` | `var(--cm-table-border-color)` | Line under the header |
| `--cm-table-surface-radius` | `12px` | Table card corner radius |
| `--cm-table-icon-active-color` | `var(--cm-accent-green-fg)` | Active sort and filter icons |
| `--cm-table-icon-idle-opacity`, `--cm-table-icon-hover-opacity` | `0.55`, `0.95` | Header icons |
| `--cm-table-filter-panel-width`, `--cm-table-filter-panel-max-height` | `300px`, `380px` | Column filter popover |
| `--cm-page-gap`, `--cm-block-gap` | `8px` | Space between page areas and blocks |
| `--cm-page-padding-y`, `--cm-toolbar-padding-y` | `8px` | Page and toolbar padding |
| `--cm-z-*` | `10` to `1600` | Layer order — [Host extensions](django-host-extensions.md#page-overlays-vs-toolbar-z-index) |
| `--cm-toast-width`, `--cm-toast-radius` | `360px`, `8px` | Notifications |

Values are light / dark. Full list: `frontend/styles/tokens.css` (colour themes, table/page tokens),
`frontend/styles/semantic-tones.css` (tone tokens),
`src/grid_view_spec/static/grid_view_spec/gridviewspec-ag-grid-theme.css` (AG-Grid bridge).

## Related

- [Simple table](../tables/simple-table.md) — `.cm-table-shell` layout
- [AG-Grid](../tables/ag-grid.md) — `.ag-theme-quartz` theming via the bridge
- [Content callout and banner](../blocks/content-callout.md) — `--cm-tone-*` usage
- [Host contract](host-contract.md) — asset loading order