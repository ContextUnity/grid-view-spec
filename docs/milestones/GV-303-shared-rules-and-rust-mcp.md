---
id: GV-303
title: Declarative spec rules and defaults
doc_type: contract
status: planned
owners:
- schema/
- src/grid_view_spec/schema/
- src/grid_view_spec/validate/
- src/grid_view_spec/wire_decode.py
- frontend/src/types/generated/grid-view-spec.ts
- tests/
- docs/
invariants:
- 'INV-RULES-SINGLE-SOURCE: Validation rules, codes, severities, paths, and messages are declared once as data in the package. Python reads that data and keeps no list of its own.'
- 'INV-DEFAULTS-DECLARED: The JSON schema owns the default value of every wire field. A test proves that the Python types and the decoder agree with it.'
- 'INV-RULES-FAIL-CLOSED: An engine that meets a rule kind, named check, or condition it does not know stops with an error at load time. It never skips the rule.'
- 'INV-DECODE-LOSSLESS: Decoding keeps every field that the schema declares.'
acceptance_criteria:
- 'AC-1: GIVEN the existing validation tests, WHEN Python validates through the declared rules, THEN codes, severities, paths, messages, and order do not change, except that unknown layout blocks are reported in document order.'
- 'AC-2: GIVEN a new rule of an existing kind, WHEN it is added to the data file, THEN Python enforces it without a code change.'
- 'AC-3: GIVEN a default value that differs between a Python type, the decoder, and the schema, WHEN the tests run, THEN they fail and name the type and the field.'
- 'AC-4: GIVEN a wire spec with clear_all, reload, drawer_search, hide_sole_section_header, server_only, or a spec title, WHEN it is decoded and encoded again, THEN the values are unchanged.'
depends_on: []
---

# Declarative spec rules and defaults

## Outcome and purpose

Validation is mostly a set of repeated checks: unique values, references to a block of a given type,
exactly one of two fields, a field that requires another one, allowed values, and compatibility tables.
This milestone declares those checks and the default values as data and moves Python to that data, so
that a second engine, such as the one in [GV-304](GV-304-rust-mcp-server.md), needs no copy of them.

An illustrative rule:

```yaml
- code: EDIT_COMMIT_XOR
  at: blocks[type=table].edit
  exactly_one: [commit_endpoint, commit_callback]
  message: table edit must set exactly one of commit_endpoint or commit_callback
```

## Scope boundaries

- Python callers keep `validate_spec`, `normalize_spec`, `spec_from_wire`, and `wire_policy_diagnostics`
  with the same signatures and import paths.
- The rule language has no expressions or user functions. A check that does not fit a rule kind is a
  named check in code; its code, severity, path, and message stay in the data.
- The check for values that JSON cannot hold, such as a function, stays in Python only.
- Decoding stays code. Default values do not change.

## Tasks in this milestone

### task: declared-defaults

The decoder drops six fields today: `GridViewToolbar.clear_all` and `reload`,
`GridViewFilters.drawer_search`, `GridViewTable.hide_sole_section_header`,
`GridViewCounter.server_only`, and `GridViewSpec.title`. A spec with `clear_all: false` comes back with `true`.

Edge cases:

- a default is an empty string, an empty list, false, 0, or null -> declared and compared with its type
- a field exists in only one of the schema and the Python types -> the test names the type and the field
- the decoder and the dataclass disagree about an absent field -> the test names the field
- the six dropped fields in wire input -> kept after a round trip

```yaml
task_ref: declared-defaults
target: |
  Declare every default value of the wire types in the schema, keep every declared field when a wire spec is decoded, and fail the tests when a Python type, the decoder, and the schema disagree. Keep both schema copies and the generated TypeScript types synchronized.
scope:
- schema/grid-view-spec.v2.json
- src/grid_view_spec/schema/grid-view-spec.v2.json
- src/grid_view_spec/wire_decode.py
- frontend/src/types/generated/grid-view-spec.ts
- tests/test_gridviewspec_schema_drift.py
- tests/test_gridviewspec_roundtrip.py
- docs/llm/grid-view-spec-llm-context.md
depends_on: []
```

### task: declared-rules

Edge cases:

- blocks inside a nested overlay spec, nested areas, and nested menu items -> checked as today
- a policy with registered renderers or validators -> the rule uses the policy values
- an unknown rule kind or a malformed rule file -> an error at load time
- several errors in one spec -> all are reported, in the current order
- a layout that names several unknown blocks -> document order, each id once

```yaml
task_ref: declared-rules
target: |
  Declare the validation rules as data in the package, make Python validation read them, and delete the hand-written checks they replace. Publish shared examples with the expected diagnostics.
scope:
- src/grid_view_spec/schema/grid-view-spec.rules.v2.json
- src/grid_view_spec/validate/**
- tests/fixtures/spec_rules_conformance.json
- tests/test_gridviewspec_validate.py
- docs/maintainers/gridviewspec-architecture.md
depends_on:
- declared-defaults
```
