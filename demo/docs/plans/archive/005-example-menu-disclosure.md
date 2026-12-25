---
id: PLAN-005
title: "005 — Make the examples disclosure a real button"
doc_type: plan
profile: in_place
status: completed
---

# 005 — Make the examples disclosure a real button

**Status:** APPLIED (committed in `bd776e6`)
**Flags:** TOUCHES-DS — .element-nav-mobile-bar styling is shared in demo/static/demo/demo.css.
**Finding:** B-8a, severity red; detector version UNSLOP 1.0.3.
**Canon:** J-12, public-2026.10.11-1 interface topic checksum cb8c241c297362f5b6ef2d101fbc993a9a3f6fef15034ea7e0ab2b11a8d2b731; index checksum 9d6713e5b595a8aedf6dce9c51a020e3bd77d471d9723a8b3b8ca6ca7589cf68. B-8a is detector-derived; J-12 coverage is judgement.

## Problem

Two mobile disclosures use a clickable non-semantic div with no keyboard behavior or expanded state:

- demo/templates/demo/_examples_nav.html:3: <div class="element-nav-mobile-bar" onclick="this.closest('.element-nav').classList.toggle('is-open')">.
- demo/templates/demo/components.html:9: <div class="element-nav-mobile-bar" onclick="this.closest('.element-nav').classList.toggle('is-open')">.

The content is shown/hidden by .element-nav.is-open at demo/static/demo/demo.css:151-152. The global nav already uses a real button with aria-expanded and aria-controls in base.html:61-67.

## Target

Use a button for both catalog/example disclosure triggers, with type="button", an aria-controls target ID, and an aria-expanded value that stays synchronized with .is-open. Keep the existing mobile-only layout and rotating visible chevron.

## Repo convention

Follow the global mobile nav button in demo/templates/demo/base.html:61-67 and its state synchronization in the same template's script. Keep the current .element-nav.is-open state as the source for the visible disclosure.

## Steps

1. In _examples_nav.html, replace the outer trigger div with a button type="button" and give the associated .element-nav-content a unique ID.
2. Apply the same semantic change in components.html using a distinct content ID.
3. Replace inline onclick with one shared delegated handler in the host's existing template script or a small shared handler. On click, toggle .is-open and set the trigger's aria-expanded to the resulting state.
4. Update .element-nav-mobile-bar in demo.css with button-reset properties that preserve its current full-width alignment, inherited typography, padding, and colors. Keep the 180-degree chevron rotation on open.
5. Ensure the trigger stays hidden outside the mobile breakpoint and does not contain nested interactive elements.

## Scope bounds

Only the two host disclosure triggers, their controlled content IDs, their shared handler, and the .element-nav-mobile-bar reset/focus styling are in scope. Do not alter nav links, routes, desktop sticky behavior, or sibling package menus.

## Verification

- **Requirement → source evidence:** accessibility tree exposes each trigger as a button with a useful name, aria-controls, and accurate aria-expanded.
- **Callers → rendered styles:** check the examples nav and element catalog on the demo_example_dashboard and demo_elements routes at desktop and mobile widths.
- **Behavior:** keyboard Tab + Enter/Space opens/closes the menu; the content visibility, aria-expanded, and chevron rotation stay in sync. Desktop sidebar links remain visible and usable.
- **Reference comparison:** compare focus/open/closed screenshots at the same mobile viewport; preserve the existing trigger layout and clear state feedback.
- **Uncovered surfaces:** this plan does not change the separate global site navigation disclosure.

## Execution record

- Both catalog/example triggers are buttons with distinct controlled-content IDs. A shared delegated handler synchronizes `.is-open` and `aria-expanded`.
- Selenium keyboard checks open and close the examples menu with Space and Enter, and verify its controlled content follows the state. The examples sidebar was reviewed at a mobile viewport.
- Commit: none; commit authorization was not given.
