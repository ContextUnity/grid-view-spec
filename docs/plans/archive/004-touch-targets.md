---
id: PLAN-004
title: "004 — Give compact actions 44 px hit areas"
doc_type: plan
profile: in_place
status: completed
---

# 004 — Give compact actions 44 px hit areas

**Status:** APPLIED (committed in `bd776e6`)
**Flags:** TOUCHES-DS — shared control sizes are in demo/static/demo/demo.css.
**Finding:** KR-3, hard canon judgement (not machine-checked); corroborating detector signals do not measure target size.
**Canon:** KR-3/KR-3d, public-2026.10.11-1 interface topic checksum cb8c241c297362f5b6ef2d101fbc993a9a3f6fef15034ea7e0ab2b11a8d2b731; index checksum 9d6713e5b595a8aedf6dce9c51a020e3bd77d471d9723a8b3b8ca6ca7589cf68. Coverage: judgement.

## Problem

Three host controls have hit areas below 44 × 44 px:

- .theme-toggle in demo.css:45 is explicitly 2.25 rem square (36 × 36 px), and remains visible in the mobile header.
- .schema-json-expand in demo.css:94 is 1.85 rem square (about 30 × 30 px).
- .copy-btn in demo.css:179 uses 12 px text and 4 px vertical padding, leaving its button height well below 44 px. The class is used by the homepage install panel and schema renderer copy actions.

## Target

Set a minimum 44 px block and inline hit area for all three controls without enlarging their icon/text artwork. Center the existing icon or label in the enlarged target. KR-3's 44 × 44 px minimum is the requirement; KR-3d's desktop key-action guidance is an additional check.

## Repo convention

Controls already use explicit class styles in demo/static/demo/demo.css, and base.html:56-67 uses semantic buttons with visible keyboard focus. Keep the visible icon sizes, existing colors, border radius, and focus outline.

## Steps

1. Set .theme-toggle to min-width: 44px; min-height: 44px, replacing the 2.25 rem hit dimensions.
2. Set .schema-json-expand to a minimum 44 × 44 px hit area; keep its SVG at 0.95 rem and centered.
3. Set .copy-btn to at least 44 px high, with sufficient inline hit area around its text; keep its current type size and state colors.
4. Check surrounding flex headers at narrow viewports. Allow existing header/action groups to wrap or grow rather than clipping or overlapping.

## Scope bounds

Only these three demo host control classes and the immediate containers needed to avoid clipping are in scope. Do not resize icons, package controls, table row/menu targets, or unrelated navigation links.

## Verification

- **Requirement → source evidence:** measure rendered bounding boxes; each target is at least 44 × 44 CSS px.
- **Callers → rendered styles:** inspect global header/theme switch, homepage install copy button, and both JSON disclosure copy/expand action groups at mobile and desktop sizes.
- **Behavior:** tap each action with touch emulation; verify theme toggles, copy feedback remains visible, and expand/fullscreen still works. Tab to each control and verify focus remains visible.
- **Reference comparison:** compare screenshots at the same narrow viewport before/after; no overlap, clipping, or unintentionally oversized artwork.
- **Uncovered surfaces:** no package-owned runtime control is covered.

## Execution record

- Theme toggle, JSON expand, and copy actions now have 44 px minimum dimensions with their original icon and type sizes.
- Selenium measured all three controls at a 390 px viewport; each width and height is at least 44 px. The mobile homepage and schema screenshots show no new overlap around the controls.
- Commit: none; commit authorization was not given.
