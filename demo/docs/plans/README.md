---
title: "UNSLOP Audit Plans and Proposals"
doc_type: plan
---

# UNSLOP audit — GridViewSpec Demo

**Status:** six scoped plans are applied, verified, and committed in `bd776e6`.

## Scope and evidence

- Audited the demo-owned Django host UI and stylesheet. Read-only comparison of the sibling package confirmed local HEAD and upstream `main` both point to `d0422b14a8a1744bf5643e0761c8e119966f38bf` (2.1.1); the sibling was not changed.
- Stack: Django templates, vanilla CSS, and scripts embedded in host templates. The host's shared theme and component styles live in demo/static/demo/demo.css; light and dark theme tokens are the --cm-* values at its top.
- Repo boundary evidence: README.md; shared menu and theme behavior in demo/templates/demo/base.html.
- Deterministic detector: the initial report in `archive/detector-summary.json` had 171 raw signals; after execution, 157 remain (DS-2a 102, J-5 23, J-3a 22, J-4 4, E-3 3, C-4 1, C-6 1, J-10 1), recorded in `archive/detector-summary-final.json`. The 22 planned detector signals were removed; 8 raw DS-2a signals were added for the semantic token declarations. This is a detector report, not a canon pass. The remaining three E-3 signals are the sticky navigation and overlay layers retained by plan scope; other raw signals were not promoted as verified findings.
- Canon: public-2026.10.11-1, index checksum 9d6713e5b595a8aedf6dce9c51a020e3bd77d471d9723a8b3b8ca6ca7589cf68; remote endpoint https://oleg.design/unslop/mcp. Routed receipt is preserved verbatim in `archive/canon-route.json`: requested topics copy, interface, process; not requested topics none; 49,415 bytes received of 49,415 total. Each canon rule has judgement coverage, with no detector bindings; no canon rule is described as machine-checked.
- Execution used a temporary isolated clone, then applied the verified diff to the user's working tree. Chromium screenshots for light/dark home, collections, and mobile examples/schema are in `/tmp/unslop-visual-check/`. No before-change screenshots were available, so no pixel-difference claim is made.
- Verification passed: `make build`; final `make test` (69 tests); `uv run python manage.py test demo.test_browser` (40 tests); `uv lock --check`; and `git diff --check`.
- Demo coverage added for 2.1.1 `DateTimeFormatter` in Simple Table and AG Grid, locale/timezone/time-only/ISO output, an escaped invalid-date fallback, per-row currency, `PageStateHooks` preset restore, and server-accepted tree dragging. Existing live `CurrencyFormatter`, `GridViewGallery`, and `PageState` examples were confirmed in the element catalog and data-grid page.

## Findings by severity and disposition

- **Red, applied:** B-8a (2 mobile disclosures now use buttons); G-4 (10 unrestricted transitions replaced with property-specific transitions).
- **Hard canon judgement, applied:** KR-3 (theme, expand, and copy actions measured at 44 × 44 px minimum).
- **Orange, applied:** E-3 (six in-flow shadows removed; three sticky/overlay shadows retained by scope); G-9 (reduced-motion support added); J-6 (homepage mission heading hierarchy corrected).
- **White, applied:** B-7 (both inline status colors moved to semantic variants with contrast checked).
- Other detector signals were not promoted without confirming the canon criterion. In particular, token definitions, distinct eyebrow labels, metadata sizing, and icon line-height signals are not treated as findings here.

## Plans and execution order

Design-system plans came first. All six are **APPLIED (uncommitted)**; no execution commit exists because the user did not authorize a commit.

1. [001 — Move status colors into host variants](archive/001-status-colors.md) — APPLIED · TOUCHES-DS · B-7, white.
2. [002 — Reserve shadows for actual layers](archive/002-flow-surface-elevation.md) — APPLIED · TOUCHES-DS · E-3, orange; manual canon judgement DEC-4.
3. [003 — Make host motion explicit and reducible](archive/003-demo-motion-system.md) — APPLIED · TOUCHES-DS · G-4, red; G-9, orange; canon judgement KR-13/KR-16.
4. [004 — Give compact actions 44 px hit areas](archive/004-touch-targets.md) — APPLIED · TOUCHES-DS · canon judgement KR-3, hard.
5. [005 — Make the examples disclosure a real button](archive/005-example-menu-disclosure.md) — APPLIED · TOUCHES-DS · B-8a, red; preserve J-12's visible chevron feedback.
6. [006 — Repair the homepage heading levels](archive/006-heading-levels.md) — APPLIED · J-6, orange.

No plan is marked REQUIRES-APPROVAL. The working tree still needs owner review before any commit.
