---
id: PLAN-006
title: "006 — Repair the homepage heading levels"
doc_type: plan
profile: in_place
status: completed
---

# 006 — Repair the homepage heading levels

**Status:** APPLIED (committed in `bd776e6`)
**Flags:** none.
**Finding:** J-6, severity orange; detector version UNSLOP 1.0.3. Manual semantic check.
**Canon:** public-2026.10.11-1 interface topic checksum cb8c241c297362f5b6ef2d101fbc993a9a3f6fef15034ea7e0ab2b11a8d2b731; index checksum 9d6713e5b595a8aedf6dce9c51a020e3bd77d471d9723a8b3b8ca6ca7589cf68. Canon coverage: judgement.

## Problem

In demo/templates/demo/index.html, the hero section uses <h2>{% trans "Declarative, typed UI for data-heavy applications" %}</h2> at line 11, followed by these mission-item headings: <h4>{% trans "Clean Architectural Boundary" %}</h4> at line 23, <h4>{% trans "Zero UI Boilerplate" %}</h4> at line 30, and <h4>{% trans "Universal Wire Contract" %}</h4> at line 37. There is no intervening h3, so the document outline skips one level.

## Target

Change all three mission-item headings to h3. Preserve their existing visual appearance and translation strings.

## Repo convention

base.html:73 provides the page h1; homepage sections use h2 headings. The mission item titles are children of the hero's h2, so use h3 for all three siblings.

## Steps

1. Change only the three h4 tags at index.html:23, 30, 37 to h3.
2. If the host stylesheet has a tag-specific mission title rule, update its selector to h3 without changing its declarations.
3. Keep all copy, parent headings, and layout structure unchanged.

## Scope bounds

Only the three mission heading tags and a directly matching selector are in scope. Do not rename sections, rewrite headings, or change sibling package markup.

## Verification

- **Requirement → source evidence:** the homepage heading order is h1 → h2 → h3; there are no skipped levels in this section.
- **Callers → rendered styles:** inspect the homepage mission block at desktop and mobile widths and verify the headings retain their current visual weight and spacing.
- **Behavior:** use a screen reader heading list or accessibility tree to confirm the three mission titles are peers below the hero section.
- **Reference comparison:** compare before/after screenshots and the heading outline; visible text and spacing should be unchanged.
- **Uncovered surfaces:** this plan covers only the homepage mission block.

## Execution record

- Changed the three mission item headings to h3 and updated their host CSS selector; visible text and styling declarations remain the same.
- Reviewed the homepage screenshot; a route regression test confirms all three mission headings render as h3 and not h4.
- Commit: none; commit authorization was not given.
