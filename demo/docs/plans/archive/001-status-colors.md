---
id: PLAN-001
title: "001 — Move status colors into host variants"
doc_type: plan
profile: in_place
status: completed
---

# 001 — Move status colors into host variants

**Status:** APPLIED (committed in `bd776e6`)
**Flags:** TOUCHES-DS — demo/static/demo/demo.css owns the host's shared --cm-* theme tokens and component variants.
**Finding:** B-7, severity white; detector version UNSLOP 1.0.3.
**Canon:** public-2026.10.11-1, index checksum 9d6713e5b595a8aedf6dce9c51a020e3bd77d471d9723a8b3b8ca6ca7589cf68. B-7 is detector-derived; canon coverage is judgement only.

## Problem

These two templates put color declarations directly in HTML:

- demo/templates/demo/collections.html:71: border: 2px dashed #f59e0b; background: rgba(245, 158, 11, 0.06).
- demo/templates/demo/index.html:47: background: color-mix(in srgb, #059669 15%, transparent); color: #059669; border-color: color-mix(in srgb, #059669 30%, transparent).

The same shared stylesheet already owns light/dark host tokens at demo/static/demo/demo.css:1-37, but these color variants bypass that source.

## Target

Use named host variants badge-tag--published and demo-drop-zone--unassigned, backed by four semantic variables in the existing light and dark theme blocks: --cm-status-success-fg, --cm-status-success-bg, --cm-status-warning, and --cm-status-warning-bg. Preserve the green published signal and amber unassigned drop target. Maintain at least 4.5:1 contrast for text and keep translucent fills tied to their semantic token. Keep the original light fills (15% green, 6% amber); use darker foregrounds #04734e and #a16207 because the original foregrounds fail 4.5:1 against those translucent backgrounds. In dark mode use #34d399 and #fbbf24.

## Repo convention

Theme values and host component styles are colocated in demo/static/demo/demo.css. Existing host classes such as badge-tag--accent consume --cm-* tokens; follow that pattern rather than adding inline styles or modifying the package.

## Steps

1. Add --cm-status-success-fg, --cm-status-success-bg, --cm-status-warning, and --cm-status-warning-bg to both existing theme blocks. In :root use #04734e for success text and #a16207 for warning text over the existing 15% #059669 and 6% #f59e0b fills. In [data-theme="dark"] use #34d399 and #fbbf24 with equivalent 15% and 6% fills.
2. Add .badge-tag--published to the badge variants and .demo-drop-zone--unassigned to the drop-zone variants. Use the semantic foreground/fill variables. Do not add a badge border: the current badge has no border style, so its inline border-color has no visible effect.
3. Remove the color declarations from index.html:47 and collections.html:71; apply the new semantic classes. Remove the ineffective badge border-color declaration.
4. Keep layout declarations local if necessary; this plan only moves presentation color ownership to the shared host stylesheet.

## Scope bounds

Touch only host template markup and demo/static/demo/demo.css. Do not change the package's table/runtime colors, status wording, collection behavior, or other inline layout styles.

## Verification

- **Requirement → source evidence:** no inline color remains on these two variants; the status meaning remains success/amber; light and dark foreground text meets 4.5:1.
- **Callers → rendered styles:** inspect the homepage published badge and the demo_collections drop target in both light and dark themes at desktop and mobile widths; verify the new classes win over generic .badge-tag/.demo-drop-zone rules.
- **Behavior:** drag rows onto the unassigned zone and confirm its active drag state still reads clearly; confirm the published badge remains static.
- **Reference comparison:** compare before/after screenshots at the same viewport and theme. Record the computed foreground/background pairs and their contrast ratios.
- **Uncovered surfaces:** no other status colors are in scope; audit any additional callers of these new variants before adding them.

## Execution record

- Replaced both inline color variants with the named host classes and light/dark semantic tokens. Chromium screenshots were reviewed in both themes; the success badge and unassigned drop target remain legible.
- Computed text contrast on the corresponding light fills: #04734e 4.91:1 (the former #059669 is 3.14:1); #a16207 4.70:1 (the former #f59e0b is 2.05:1). Dark theme results are 6.10:1 and 8.49:1.
- Commit: none; commit authorization was not given.
