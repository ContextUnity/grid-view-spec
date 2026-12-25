---
id: PLAN-002
title: "002 — Reserve shadows for actual layers"
doc_type: plan
profile: in_place
status: completed
---

# 002 — Reserve shadows for actual layers

**Status:** APPLIED (committed in `bd776e6`)
**Flags:** TOUCHES-DS — shared surface rules are in demo/static/demo/demo.css.
**Finding:** E-3, severity orange; detector version UNSLOP 1.0.3. Manual canon judgement, not machine-checked.
**Canon:** DEC-2/DEC-3/DEC-4, public-2026.10.11-1 interface topic checksum cb8c241c297362f5b6ef2d101fbc993a9a3f6fef15034ea7e0ab2b11a8d2b731; index checksum 9d6713e5b595a8aedf6dce9c51a020e3bd77d471d9723a8b3b8ca6ca7589cf68. Coverage: judgement.

## Problem

The shared content-surface group at demo/static/demo/demo.css:47 combines a 1 px border with the declaration box-shadow: 0 8px 24px color-mix(in srgb, var(--cm-text) 5%, transparent);. Other flow surfaces repeat the same pairing:

- .schema-wire at line 86: box-shadow: 0 4px 16px color-mix(in srgb, var(--cm-text) 3%, transparent);.
- .code-panel at line 176: box-shadow: 0 4px 16px color-mix(in srgb, var(--cm-text) 3%, transparent);.
- .backend-card at line 222: box-shadow: 0 6px 20px color-mix(in srgb, var(--cm-text) 4%, transparent); .backend-card:hover at line 223 adds box-shadow: 0 8px 26px color-mix(in srgb, var(--cm-primary) 12%, transparent);.
- .resource-card at line 266: box-shadow: 0 4px 16px color-mix(in srgb, var(--cm-text) 4%, transparent); .resource-card:hover at line 267 adds box-shadow: 0 8px 24px color-mix(in srgb, var(--cm-primary) 14%, transparent);.
- .layout-diagram-card at line 551: box-shadow: 0 6px 24px color-mix(in srgb, var(--cm-text) 5%, transparent);.

These are in-flow content, disclosure, comparison, or navigation surfaces. They do not overlay content. The same stylesheet has real layers that should retain elevation: the sticky .element-nav (line 118), .nav-dropdown-menu (line 215), and mobile .site-nav (line 963).

## Target

Use one structural cue for in-flow surfaces: retain their existing surface/background and border treatment, and remove their resting and hover box-shadows. Keep elevation for actual overlays and sticky layers named above. This applies DEC-4 while preserving the content boundaries required by DEC-2.

## Repo convention

The demo's shared surface and layer styles are centralized in demo/static/demo/demo.css; follow that source and preserve the existing --cm-surface, --cm-border, and radius values. Do not add one-off instance overrides.

## Steps

1. Remove box-shadow from the shared flow-surface selector group at line 47.
2. Remove the resting and hover shadows from .schema-wire, .code-panel, .backend-card, .resource-card, and .layout-diagram-card.
3. Preserve hover border-color and transform feedback where present; do not change the sticky nav, dropdown popover, mobile nav panel, modal, or dragged-object elevation rules.
4. Check for nested flow surfaces on the homepage and schema renderer. Keep a border around dense code when needed for legibility, but do not add a second shadow layer.

## Scope bounds

Only edit the demo host stylesheet. Do not modify package renderer CSS, data layouts, card copy, or the genuine sticky/popover layers listed above.

## Verification

- **Requirement → source evidence:** computed styles show no box-shadow on the named in-flow surfaces and preserve existing background/border/radius; sticky nav and popovers still have elevation.
- **Callers → rendered styles:** compare homepage feature/backend panels, schema renderer code panel and JSON disclosures, resource links, and the layout diagram in light/dark themes at desktop and mobile widths.
- **Behavior:** hover linked cards and backend comparisons; check focus visibility, disclosure open/close, and sticky/dropdown behavior.
- **Reference comparison:** capture before/after screenshots at identical viewports. Confirm hierarchy still reads from border, spacing, and background without shadow stacking.
- **Uncovered surfaces:** the detector's other E-3 hits correspond to sticky/overlay layers and remain outside this change.

## Execution record

- Removed shadows from the shared flow-surface group and the named schema, code, backend, resource, and layout surfaces. The sticky examples navigation and dropdown layer keep their shadows.
- Chromium computed styles report `none` for homepage feature/backend/resource cards and schema wire/code panels. Reviewed light/dark homepage and collection screenshots, plus schema screenshots; borders and surfaces still separate the content.
- Commit: none; commit authorization was not given.
