---
id: GV-305
title: Pages without inline scripts
doc_type: contract
status: completed
owners:
- src/grid_view_spec/templates/
- src/grid_view_spec/static/
- src/grid_view_spec/backends/django/assets.py
- src/grid_view_spec/backends/django/templatetags.py
- src/grid_view_spec/render/
- frontend/
- tests/
- demo/
- docs/integration/
- docs/maintainers/gridviewspec-architecture.md
- docs/llm/grid-view-spec-llm-context.md
- docs/reference/javascript.md
- docs/guides/i18n.md
- docs/concepts/overview.md
- src/grid_view_spec/hosts/assets.py
- src/grid_view_spec/i18n.py
- src/grid_view_spec/backends/django/i18n.py
- src/grid_view_spec/backends/starlette/grid_view.py
invariants:
- 'INV-NO-INLINE-JS: The package emits no inline script, inline event handler, or javascript URL, and its runtime does not use eval.'
- 'INV-PAGE-CONFIG-ONCE: The server gives the runtime its configuration in one JSON element, and one runtime module reads it.'
acceptance_criteria:
- 'AC-1: GIVEN a policy with script-src self and the CDN URLs of the page, WHEN a page with filters, column settings, AG Grid, a chart, inline editing, period pills, image cells, and a lazy block is used in a browser on a Django and an ASGI host, THEN everything works and the browser reports no violation.'
- 'AC-2: GIVEN a translation or URL that contains markup, WHEN the page is rendered, THEN the configuration element stays valid JSON and cannot end early.'
depends_on:
- GV-301
---

# Pages without inline scripts

## Outcome and purpose

The asset partial starts the page with two inline scripts, and editable cells, period pills, and images
have inline event handlers. A strict Content Security Policy blocks them all, so each host needs a nonce and still loses
inline editing. Without inline scripts, no host needs a nonce.

## Scope boundaries

- Inline styles stay. The documentation says that a policy needs `style-src 'unsafe-inline'`.
- `GridView.bootScope` stays the one way to start content that a host inserts itself.
- The former globals `GridViewI18n`, `__GridViewAssets`, and the inline `GridView.preferencesUrl` go away.

## Tasks in this milestone

### task: external-scripts-only

Edge cases:

- the AG Grid or chart bundle loads later, after an HTMX swap -> it finds the same configuration
- two sets of asset tags on one page -> one configuration, one boot
- a click in an editable cell inside a clickable row -> the row action does not run

```yaml
task_ref: external-scripts-only
target: |
  Give the runtime its configuration as JSON data, boot inside the bundle, handle events in the runtime, and prove the result in a browser under a strict policy.
scope:
- src/grid_view_spec/templates/**
- src/grid_view_spec/static/**
- src/grid_view_spec/backends/django/assets.py
- src/grid_view_spec/backends/django/templatetags.py
- src/grid_view_spec/render/**
- frontend/src/**
- frontend/scripts/**
- tests/**
- demo/demo/**
- docs/integration/**
- docs/maintainers/gridviewspec-architecture.md
- docs/llm/grid-view-spec-llm-context.md
- docs/reference/javascript.md
- docs/guides/i18n.md
- docs/concepts/overview.md
- src/grid_view_spec/hosts/assets.py
- src/grid_view_spec/i18n.py
- src/grid_view_spec/backends/django/i18n.py
- src/grid_view_spec/backends/starlette/grid_view.py
depends_on: []
```
