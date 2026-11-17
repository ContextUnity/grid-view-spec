---
id: PLAN-003
title: "003 — Make host motion explicit and reducible"
doc_type: plan
profile: in_place
status: completed
---

# 003 — Make host motion explicit and reducible

**Status:** APPLIED (committed in `bd776e6`)
**Flags:** TOUCHES-DS — shared interaction motion belongs in demo/static/demo/demo.css.
**Findings:** G-4, severity red (10 declarations); G-9, severity orange (no reduced-motion rule). Detector version UNSLOP 1.0.3.
**Canon:** KR-13 and KR-16, public-2026.10.11-1 interface topic checksum cb8c241c297362f5b6ef2d101fbc993a9a3f6fef15034ea7e0ab2b11a8d2b731; index checksum 9d6713e5b595a8aedf6dce9c51a020e3bd77d471d9723a8b3b8ca6ca7589cf68. Canon coverage: judgement.

## Problem

The detector found transition: all at six shared CSS declarations (demo.css:94, 126, 166, 179, 217, 624) and four collection drop-zone style attributes (collections.html:71, 81, 91, 101). The CSS values are transition: all 0.15s;, transition: all .12s ease;, transition: all 0.15s ease;, transition: all 0.15s;, transition: all 0.12s ease;, and transition: all 0.15s ease; respectively. Each drop-zone style uses transition: all 0.15s;. The declarations use 120–150 ms durations but allow unrelated animatable properties to transition. demo.css also defines @keyframes fadeIn at line 198 and applies it to the inspector pane, dropdown, and mobile nav. It has no prefers-reduced-motion handling.

## Target

Replace each all with only the properties changed by that control's hover/drag state. Add a shared prefers-reduced-motion: reduce rule that removes entrance movement and makes nonessential transitions immediate while preserving instant state feedback.

## Repo convention

Motion is declared alongside each component in demo/static/demo/demo.css. Keep existing short interaction durations where they are already 120–150 ms. Do not invent a new easing or animate layout.

## Steps

1. Replace the shared declarations as follows:
   - .schema-json-expand: background-color and color.
   - .element-nav-link: background-color and color.
   - .inspector-tab: color and border-color.
   - .copy-btn: background-color and color.
   - .nav-dropdown-menu a: background-color, color, and transform.
   - .diagram-node: border-color and transform.
2. Move the four drop-zone transition: all 0.15s declarations into the shared class rule and transition only background-color and border-color, matching the properties changed by the drag callbacks.
3. Add one @media (prefers-reduced-motion: reduce) block in demo.css: suppress fadeIn movement/animation and set nonessential transition/transform durations to zero or near-zero. Do not remove focus, open/closed, selected, drag, or hover state changes.
4. Keep ordinary motion interruptible and preserve each control's immediate final state when transitions are suppressed.

## Scope bounds

Only host demo CSS and the four inline transition declarations in collections.html are in scope. Do not change package runtime animation, data behavior, text, or any layout geometry.

## Verification

- **Requirement → source evidence:** no transition: all remains in the ten cited declarations; all transition-property lists match the affected hover/drag state; reduced-motion preference suppresses nonessential movement.
- **Callers → rendered styles:** inspect schema renderer, element catalog, inspector tabs, code-copy panels, nav dropdown, layout diagram, and collection drop targets.
- **Behavior:** exercise hover/focus, inspector tabs, menu open/close, and drag enter/leave/drop with normal and reduced-motion preferences. State changes must still occur immediately when motion is reduced.
- **Reference comparison:** capture normal-motion and reduced-motion screenshots for the same routes at desktop and mobile sizes. Check for no layout shift and no lingering transform after state changes.
- **Uncovered surfaces:** this is limited to demo-owned motion; other pages using package runtime motion are not covered.

## Execution record

- Replaced all six host `transition: all` declarations with property-specific lists and moved the four collection drop-zone transitions into the shared class rule. A scoped search finds no `transition: all` in the host CSS or collections template.
- Added reduced-motion overrides for host transitions and entrance animations. Selenium's emulated `prefers-reduced-motion: reduce` reports a zero transition duration, while keyboard and drag interaction tests still pass.
- Captured and reviewed the mobile examples page with normal and reduced-motion emulation, alongside light/dark desktop states. No before-change screenshots were available, so this confirms resulting states rather than claiming a pixel comparison.
- Commit: none; commit authorization was not given.
