---
id: GV-303
title: Declarative spec rules and defaults
doc_type: contract
status: completed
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
closure:
  status: completed
  closed_at: 2026-12-25T19:09:57.317Z
  target_base: main
  target_base_commit: 4b8d171a51860469374ece2b75c308c27a1d1476
  task_receipts:
    declared-defaults:
      run_id: GV-303-20261225173608-2468028-1
      node_cursor: root:declared-defaults.deliver
      gate_id: deliver
      worker_id: gv303-reviewer-defaults
      claim_revision: 1
      contract_revision: 1
      candidate_tree: 8a947fbad2d2cce559157af1f5e36ca7fc5b3705
      committed_oid: 4f5d8d3908feb0aad63f5aa6973b2d21ebeb38db
      accepted_at: 2026-12-25T18:16:46.027Z
      need_proofs:
        declared-defaults.build:
          check_results:
          - domain: code
            check: seam
            passed: true
            summary: 'code.seam reached src/grid_view_spec/wire_decode.py::src.grid_view_spec.wire_decode.decode_spec in 1 hop(s): tests/test_gridviewspec_roundtrip.py::tests.test_gridviewspec_roundtrip._roundtrip -> src/grid_view_spec/wire_decode.py::src.grid_view_spec.wire_decode.decode_spec'
            diagnostics: []
            execution_digest_salt: index_generation=b392f557f1f77fec870f4f153517b941306c9d76a70622b8e58b4eef29b1e7d0;live_files_digest=e64556ded94369125482395f811cee84d2cb47e40796bda117e6602ecab256a4
          - domain: lint
            check: lint
            passed: true
            summary: lint.lint passed (1 warning(s), 31 rule(s) evaluated)
            diagnostics:
            - '[xray.cochange] untouched sibling ''src/grid_view_spec/mcp/fixtures.py'' relates to ''src/grid_view_spec/wire_decode.py'' (60 shared commits/callees)'
            - '[xray.cochange] untouched sibling ''tests/test_gridviewspec_validate.py'' relates to ''src/grid_view_spec/wire_decode.py'' (33 shared commits/callees)'
            - '[xray.cochange] untouched sibling ''tests/test_gridviewspec_render_html.py'' relates to ''src/grid_view_spec/wire_decode.py'' (31 shared commits/callees)'
            execution_digest_salt: index_generation=b392f557f1f77fec870f4f153517b941306c9d76a70622b8e58b4eef29b1e7d0;live_files_digest=caa32b6135383b5006a92fdcc49d182855d33117f3cbb113c57cf62098e2bfb8
          - domain: lint
            check: lint
            passed: true
            summary: lint.lint passed (0 warning(s), 31 rule(s) evaluated)
            diagnostics:
            - '[xray.cochange] untouched sibling ''src/grid_view_spec/mcp/fixtures.py'' relates to ''src/grid_view_spec/wire_decode.py'' (60 shared commits/callees)'
            - '[xray.cochange] untouched sibling ''tests/test_gridviewspec_validate.py'' relates to ''src/grid_view_spec/wire_decode.py'' (33 shared commits/callees)'
            - '[xray.cochange] untouched sibling ''tests/test_gridviewspec_render_html.py'' relates to ''src/grid_view_spec/wire_decode.py'' (31 shared commits/callees)'
            execution_digest_salt: index_generation=b392f557f1f77fec870f4f153517b941306c9d76a70622b8e58b4eef29b1e7d0;live_files_digest=caa32b6135383b5006a92fdcc49d182855d33117f3cbb113c57cf62098e2bfb8
          - domain: lint
            check: lint
            passed: true
            summary: lint.lint passed (0 warning(s), 31 rule(s) evaluated)
            diagnostics:
            - '[xray.cochange] untouched sibling ''src/grid_view_spec/mcp/fixtures.py'' relates to ''src/grid_view_spec/wire_decode.py'' (60 shared commits/callees)'
            - '[xray.cochange] untouched sibling ''tests/test_gridviewspec_validate.py'' relates to ''src/grid_view_spec/wire_decode.py'' (33 shared commits/callees)'
            - '[xray.cochange] untouched sibling ''tests/test_gridviewspec_render_html.py'' relates to ''src/grid_view_spec/wire_decode.py'' (31 shared commits/callees)'
            execution_digest_salt: index_generation=b392f557f1f77fec870f4f153517b941306c9d76a70622b8e58b4eef29b1e7d0;live_files_digest=caa32b6135383b5006a92fdcc49d182855d33117f3cbb113c57cf62098e2bfb8
      rollup:
        verified_invariants:
          applicable: []
          verified: []
    declared-rules:
      run_id: GV-303-20261225173608-2468028-1
      node_cursor: root:declared-rules.deliver
      gate_id: deliver
      worker_id: gv303-reviewer-rules
      claim_revision: 1
      contract_revision: 1
      candidate_tree: 34361daf4b948dee9c8a430156e18d4d02597aa2
      committed_oid: d2f199847fa090a7edaed650829f39327fd257b4
      accepted_at: 2026-12-25T18:54:50.475Z
      need_proofs:
        declared-rules.build:
          check_results:
          - domain: code
            check: seam
            passed: true
            summary: 'code.seam reached src/grid_view_spec/validate/validate.py::src.grid_view_spec.validate.validate.validate_spec in 1 hop(s): tests/test_gridviewspec_validate.py::tests.test_gridviewspec_validate.test_minimal_valid_spec_ok -> src/grid_view_spec/validate/validate.py::src.grid_view_spec.validate.validate.validate_spec'
            diagnostics: []
            execution_digest_salt: index_generation=ce705609fc7e6373c05a8c8a9034a32babeff15e60f1238571518a4aa0aea447;live_files_digest=1770aad2a08d335ba081367fe0de50a8f968234aeae5d3a5116eebfea7d6e84f
          - domain: lint
            check: lint
            passed: true
            summary: lint.lint passed (6 warning(s), 31 rule(s) evaluated)
            diagnostics:
            - '[edit_pulse.new_file] src/grid_view_spec/schema/grid-view-spec.rules.v2.json:1 — new file absent at the baseline'
            - '[edit_pulse.new_file] src/grid_view_spec/validate/checks.py:1 — new file absent at the baseline'
            - '[edit_pulse.new_public_symbol] src/grid_view_spec/validate/refs.py:67 — new public callable `iter_action_targets`'
            - '[edit_pulse.new_public_symbol] src/grid_view_spec/validate/refs.py:107 — new public callable `iter_bound_searches`'
            - '[edit_pulse.new_public_symbol] src/grid_view_spec/validate/refs.py:123 — new public callable `iter_link_urls`'
            - '[edit_pulse.new_file] src/grid_view_spec/validate/rules.py:1 — new file absent at the baseline'
            - '[xray.cochange] untouched sibling ''src/grid_view_spec/wire_decode.py'' relates to ''tests/test_gridviewspec_validate.py'' (35 shared commits/callees)'
            - '[xray.cochange] untouched sibling ''src/grid_view_spec/mcp/fixtures.py'' relates to ''tests/test_gridviewspec_validate.py'' (32 shared commits/callees)'
            - '[xray.cochange] untouched sibling ''tests/test_gridviewspec_render_html.py'' relates to ''tests/test_gridviewspec_validate.py'' (24 shared commits/callees)'
            execution_digest_salt: index_generation=ce705609fc7e6373c05a8c8a9034a32babeff15e60f1238571518a4aa0aea447;live_files_digest=bc3095bc7600251667a72eb72ef6b83421ab240a75af6b1104050c096ec3f0a7
          - domain: lint
            check: lint
            passed: true
            summary: lint.lint passed (0 warning(s), 31 rule(s) evaluated)
            diagnostics:
            - '[edit_pulse.new_file] src/grid_view_spec/schema/grid-view-spec.rules.v2.json:1 — new file absent at the baseline'
            - '[edit_pulse.new_file] src/grid_view_spec/validate/checks.py:1 — new file absent at the baseline'
            - '[edit_pulse.new_public_symbol] src/grid_view_spec/validate/refs.py:67 — new public callable `iter_action_targets`'
            - '[edit_pulse.new_public_symbol] src/grid_view_spec/validate/refs.py:107 — new public callable `iter_bound_searches`'
            - '[edit_pulse.new_public_symbol] src/grid_view_spec/validate/refs.py:123 — new public callable `iter_link_urls`'
            - '[edit_pulse.new_file] src/grid_view_spec/validate/rules.py:1 — new file absent at the baseline'
            - '[xray.cochange] untouched sibling ''src/grid_view_spec/wire_decode.py'' relates to ''tests/test_gridviewspec_validate.py'' (35 shared commits/callees)'
            - '[xray.cochange] untouched sibling ''src/grid_view_spec/mcp/fixtures.py'' relates to ''tests/test_gridviewspec_validate.py'' (32 shared commits/callees)'
            - '[xray.cochange] untouched sibling ''tests/test_gridviewspec_render_html.py'' relates to ''tests/test_gridviewspec_validate.py'' (24 shared commits/callees)'
            execution_digest_salt: index_generation=ce705609fc7e6373c05a8c8a9034a32babeff15e60f1238571518a4aa0aea447;live_files_digest=bc3095bc7600251667a72eb72ef6b83421ab240a75af6b1104050c096ec3f0a7
          - domain: lint
            check: lint
            passed: true
            summary: lint.lint passed (1 warning(s), 31 rule(s) evaluated)
            diagnostics:
            - '[edit_pulse.new_file] src/grid_view_spec/schema/grid-view-spec.rules.v2.json:1 — new file absent at the baseline'
            - '[edit_pulse.new_file] src/grid_view_spec/validate/checks.py:1 — new file absent at the baseline'
            - '[edit_pulse.new_public_symbol] src/grid_view_spec/validate/refs.py:67 — new public callable `iter_action_targets`'
            - '[edit_pulse.new_public_symbol] src/grid_view_spec/validate/refs.py:107 — new public callable `iter_bound_searches`'
            - '[edit_pulse.new_public_symbol] src/grid_view_spec/validate/refs.py:123 — new public callable `iter_link_urls`'
            - '[edit_pulse.new_file] src/grid_view_spec/validate/rules.py:1 — new file absent at the baseline'
            - '[xray.cochange] untouched sibling ''src/grid_view_spec/wire_decode.py'' relates to ''tests/test_gridviewspec_validate.py'' (35 shared commits/callees)'
            - '[xray.cochange] untouched sibling ''src/grid_view_spec/mcp/fixtures.py'' relates to ''tests/test_gridviewspec_validate.py'' (32 shared commits/callees)'
            - '[xray.cochange] untouched sibling ''tests/test_gridviewspec_render_html.py'' relates to ''tests/test_gridviewspec_validate.py'' (24 shared commits/callees)'
            execution_digest_salt: index_generation=ce705609fc7e6373c05a8c8a9034a32babeff15e60f1238571518a4aa0aea447;live_files_digest=bc3095bc7600251667a72eb72ef6b83421ab240a75af6b1104050c096ec3f0a7
      rollup:
        verified_invariants:
          applicable: []
          verified: []
  rollup:
    verified_invariants:
      applicable: []
      verified: []
    decisions:
    - |-
      GV-303 architecture decisions and open questions (gv303-architect)

      Accepted in the blueprint: one ordered JSON rule document in the package; kinds unique, reference, count, one_of, pattern, type; seven named checks in code (safe_url, same_site_url, form_value, filter_state_value, filter_target_match, table_search, registered_renderer); the non-JSON value check stays Python only. Rust works on JSON values and reads enums and defaults from the embedded schema.

      Need a decision by the owner:
      D1 SIZE. rust-spec-engine is about 1,700 lines of Rust against a 400-500 cap. docs/AGENTS.md allows five tasks per milestone. Recommended: keep the two Python tasks in GV-303 and move the Rust work to a new milestone with wire codec, rule engine, patch, server, and distribution as tasks. The blueprint has four subtasks if the milestone stays whole.
      D2 DECODER BUG. wire_decode.py drops six fields: GridViewToolbar.clear_all and reload, GridViewFilters.drawer_search, GridViewTable.hide_sole_section_header, GridViewCounter.server_only, GridViewSpec.title. Reproduced: clear_all false comes back true. Recommended: fix it in declared-defaults before Rust copies it; add src/grid_view_spec/wire_decode.py to the owners.
      D3 INVARIANT. INV-RULES-SINGLE-SOURCE says Python keeps no list of defaults, but dataclasses and the decoder must have them. Recommended wording: the schema owns defaults, and a test proves that the Python types and decoder equal it. Also state that decoding is code in both engines.
      D4 COMMAND MOVE. Tested with dummy packages: pip upgrade from a core that owns the command to a core whose extra brings it deletes the command; uv pip keeps it. uv tool install of the extra is refused. Recommended: document grid-view-spec-mcp as the tool to install, give it a second command with its own name, and document a forced reinstall for pip upgrades.
      D5 LOCK ORDER. The extra cannot be locked before grid-view-spec-mcp is on PyPI. Recommended: publish the server first, then the owner changes the extra. Removing grid_view_spec.mcp is a breaking change and needs a version decision.
      D6 ORDER. MISSING_LAYOUT_REF order depends on the hash seed today. The blueprint uses document order.
      Scope gaps are listed for each task in the blueprint as scope_additions_needed.
    - 'Supersedes message 36. GV-303 keeps declared-defaults and declared-rules; Rust work is GV-304. One rule file in src/grid_view_spec/schema/. Kinds: unique, reference, count, one_of, pattern, type. Named checks in code: safe_url, same_site_url, form_value, filter_state_value, filter_target_match, table_search, registered_renderer. The non-JSON value check stays Python only. The decoder keeps the six dropped fields. Unknown layout blocks are reported in document order.'
    - 'Supersedes message 39; answers message 41. (1) Accepted: same_site_row_url is a separate named check, and named checks can be conditions. Correction: a form endpoint {id}:save is not accepted; validate_spec gives UNSAFE_LINK_URL (reproduced). (2) Accepted: a bound-searches collection with count and reference rules replaces table_search. (3) Accepted, both consumers added. Correction: nszu shows no visible change, because decoded saved specs feed only PDF and XLSX export (ai/export.py), which reads no counters; chat HTML is rendered from the typed spec before encoding. Same gap found elsewhere: filter_state_value chose between two codes and four messages, so it is now four rules by type plus the named check set_filter_model; config.assets denials need a specs collection for the nested spec id; action targets, state, value and error entries must carry their owner or matching definition; reference splits into exists and of-type rules. Data rule: a message, path or condition reads only the current item, enclosing items, index or key, and policy; anything else is a load error. Named checks: safe_url, same_site_url, same_site_row_url, form_value, set_filter_model, filter_target_match, registered_renderer. Other decisions of message 39 stand.'
    - 'declared-defaults build: finished and verified, NOT submitted. Over budget: acdd verify counts net_loc 810 of 400 (tests excluded); git counts 1082 with tests. Reason: a default on a multi-line property adds a line, and a one-line enum with a default no longer fits the 80 columns of the Prettier format this file follows; each schema copy grows by 401 lines and there are two. Tests are 272, decoder 6, TypeScript 2. No duplicate code to remove. Decisions for the owner: (1) accept the size or split the task. (2) Entity, fact, set presets, filter state, card, tab, nav item and nav level are new $defs, but the open properties (for example GridViewCards.cards) do not reference them: a $ref would make the schema reject wrong scalar types that the decoder accepts today. (3) GridViewLazyResponse.block, .spec and A2UIPatchOp.block now also allow null, which is their Python default. (4) close_on_backdrop and close_on_escape are typed boolean; before, the schema did not check them. (5) An object default is {} (or {"id":"root"} for layout.root), and omitted fields take their own declared defaults.'
    - '{"approved_max_net_loc": 810, "reason": "802 of 810 net lines are schema default annotations in two byte-identical schema copies (401 each); decoder +6, generated TypeScript +2. No code to split."}'
    deferred_findings:
    - 'Review of declared-rules passed. Not blocking; owner: GV-304 rust rule engine. (1) grid-view-spec.rules.v2.json checks.form_value says "the value of an option"; Python uses the direct items of field.options only, never option.children, which the decoder keeps. State it and add a shared example. (2) one_of with both "by" and "also" loads, but rules.py _one_of ignores "also", while the document says "also" applies. No rule uses both; reject the pair at load. (3) count without min and max loads and can never fail; reject it. (4) A field listed under items but absent from the Python type stops with AttributeError when a spec has that item, not at load. It never skips a rule, so INV-RULES-FAIL-CLOSED holds; all fields of the directly typed items were checked and exist. A test that resolves items against the types would move this to test time. (5) A malformed regex, an unclosed placeholder, or a list as severity stops loading, but with PatternError, ValueError or TypeError instead of RuleDocumentError.'
  metrics_summary:
    decisions_count: 5
    deferred_findings_count: 1
    failed_traces: 0
    passed_traces: 3
    task_receipts_count: 2
    tasks_cancelled: 3
    tasks_completed: 2
    tasks_total: 5
    total_claims: 14
    total_review_cycles: 1
    total_traces: 3
---

# Declarative spec rules and defaults

## Outcome and purpose

Validation is mostly a set of repeated checks: unique values, references to a block of a given type,
exactly one of two fields, a field that requires another one, allowed values, and compatibility tables.
This milestone declares those checks and the default values as data and moves Python to that data, so
that a second engine, such as the one in GV-304, needs no copy of them.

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
tags:
- default
contract_revision: 1
status: completed
receipt:
  run_id: GV-303-20261225173608-2468028-1
  node_cursor: root:declared-defaults.deliver
  gate_id: deliver
  worker_id: gv303-reviewer-defaults
  claim_revision: 1
  contract_revision: 1
  candidate_tree: 8a947fbad2d2cce559157af1f5e36ca7fc5b3705
  committed_oid: 4f5d8d3908feb0aad63f5aa6973b2d21ebeb38db
  accepted_at: 2026-12-25T18:16:46.027Z
  need_proofs:
    declared-defaults.build:
      check_results:
      - domain: code
        check: seam
        passed: true
        summary: 'code.seam reached src/grid_view_spec/wire_decode.py::src.grid_view_spec.wire_decode.decode_spec in 1 hop(s): tests/test_gridviewspec_roundtrip.py::tests.test_gridviewspec_roundtrip._roundtrip -> src/grid_view_spec/wire_decode.py::src.grid_view_spec.wire_decode.decode_spec'
        diagnostics: []
        execution_digest_salt: index_generation=b392f557f1f77fec870f4f153517b941306c9d76a70622b8e58b4eef29b1e7d0;live_files_digest=e64556ded94369125482395f811cee84d2cb47e40796bda117e6602ecab256a4
      - domain: lint
        check: lint
        passed: true
        summary: lint.lint passed (1 warning(s), 31 rule(s) evaluated)
        diagnostics:
        - '[xray.cochange] untouched sibling ''src/grid_view_spec/mcp/fixtures.py'' relates to ''src/grid_view_spec/wire_decode.py'' (60 shared commits/callees)'
        - '[xray.cochange] untouched sibling ''tests/test_gridviewspec_validate.py'' relates to ''src/grid_view_spec/wire_decode.py'' (33 shared commits/callees)'
        - '[xray.cochange] untouched sibling ''tests/test_gridviewspec_render_html.py'' relates to ''src/grid_view_spec/wire_decode.py'' (31 shared commits/callees)'
        execution_digest_salt: index_generation=b392f557f1f77fec870f4f153517b941306c9d76a70622b8e58b4eef29b1e7d0;live_files_digest=caa32b6135383b5006a92fdcc49d182855d33117f3cbb113c57cf62098e2bfb8
      - domain: lint
        check: lint
        passed: true
        summary: lint.lint passed (0 warning(s), 31 rule(s) evaluated)
        diagnostics:
        - '[xray.cochange] untouched sibling ''src/grid_view_spec/mcp/fixtures.py'' relates to ''src/grid_view_spec/wire_decode.py'' (60 shared commits/callees)'
        - '[xray.cochange] untouched sibling ''tests/test_gridviewspec_validate.py'' relates to ''src/grid_view_spec/wire_decode.py'' (33 shared commits/callees)'
        - '[xray.cochange] untouched sibling ''tests/test_gridviewspec_render_html.py'' relates to ''src/grid_view_spec/wire_decode.py'' (31 shared commits/callees)'
        execution_digest_salt: index_generation=b392f557f1f77fec870f4f153517b941306c9d76a70622b8e58b4eef29b1e7d0;live_files_digest=caa32b6135383b5006a92fdcc49d182855d33117f3cbb113c57cf62098e2bfb8
      - domain: lint
        check: lint
        passed: true
        summary: lint.lint passed (0 warning(s), 31 rule(s) evaluated)
        diagnostics:
        - '[xray.cochange] untouched sibling ''src/grid_view_spec/mcp/fixtures.py'' relates to ''src/grid_view_spec/wire_decode.py'' (60 shared commits/callees)'
        - '[xray.cochange] untouched sibling ''tests/test_gridviewspec_validate.py'' relates to ''src/grid_view_spec/wire_decode.py'' (33 shared commits/callees)'
        - '[xray.cochange] untouched sibling ''tests/test_gridviewspec_render_html.py'' relates to ''src/grid_view_spec/wire_decode.py'' (31 shared commits/callees)'
        execution_digest_salt: index_generation=b392f557f1f77fec870f4f153517b941306c9d76a70622b8e58b4eef29b1e7d0;live_files_digest=caa32b6135383b5006a92fdcc49d182855d33117f3cbb113c57cf62098e2bfb8
  rollup:
    verified_invariants:
      applicable: []
      verified: []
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
tags:
- default
contract_revision: 1
status: completed
receipt:
  run_id: GV-303-20261225173608-2468028-1
  node_cursor: root:declared-rules.deliver
  gate_id: deliver
  worker_id: gv303-reviewer-rules
  claim_revision: 1
  contract_revision: 1
  candidate_tree: 34361daf4b948dee9c8a430156e18d4d02597aa2
  committed_oid: d2f199847fa090a7edaed650829f39327fd257b4
  accepted_at: 2026-12-25T18:54:50.475Z
  need_proofs:
    declared-rules.build:
      check_results:
      - domain: code
        check: seam
        passed: true
        summary: 'code.seam reached src/grid_view_spec/validate/validate.py::src.grid_view_spec.validate.validate.validate_spec in 1 hop(s): tests/test_gridviewspec_validate.py::tests.test_gridviewspec_validate.test_minimal_valid_spec_ok -> src/grid_view_spec/validate/validate.py::src.grid_view_spec.validate.validate.validate_spec'
        diagnostics: []
        execution_digest_salt: index_generation=ce705609fc7e6373c05a8c8a9034a32babeff15e60f1238571518a4aa0aea447;live_files_digest=1770aad2a08d335ba081367fe0de50a8f968234aeae5d3a5116eebfea7d6e84f
      - domain: lint
        check: lint
        passed: true
        summary: lint.lint passed (6 warning(s), 31 rule(s) evaluated)
        diagnostics:
        - '[edit_pulse.new_file] src/grid_view_spec/schema/grid-view-spec.rules.v2.json:1 — new file absent at the baseline'
        - '[edit_pulse.new_file] src/grid_view_spec/validate/checks.py:1 — new file absent at the baseline'
        - '[edit_pulse.new_public_symbol] src/grid_view_spec/validate/refs.py:67 — new public callable `iter_action_targets`'
        - '[edit_pulse.new_public_symbol] src/grid_view_spec/validate/refs.py:107 — new public callable `iter_bound_searches`'
        - '[edit_pulse.new_public_symbol] src/grid_view_spec/validate/refs.py:123 — new public callable `iter_link_urls`'
        - '[edit_pulse.new_file] src/grid_view_spec/validate/rules.py:1 — new file absent at the baseline'
        - '[xray.cochange] untouched sibling ''src/grid_view_spec/wire_decode.py'' relates to ''tests/test_gridviewspec_validate.py'' (35 shared commits/callees)'
        - '[xray.cochange] untouched sibling ''src/grid_view_spec/mcp/fixtures.py'' relates to ''tests/test_gridviewspec_validate.py'' (32 shared commits/callees)'
        - '[xray.cochange] untouched sibling ''tests/test_gridviewspec_render_html.py'' relates to ''tests/test_gridviewspec_validate.py'' (24 shared commits/callees)'
        execution_digest_salt: index_generation=ce705609fc7e6373c05a8c8a9034a32babeff15e60f1238571518a4aa0aea447;live_files_digest=bc3095bc7600251667a72eb72ef6b83421ab240a75af6b1104050c096ec3f0a7
      - domain: lint
        check: lint
        passed: true
        summary: lint.lint passed (0 warning(s), 31 rule(s) evaluated)
        diagnostics:
        - '[edit_pulse.new_file] src/grid_view_spec/schema/grid-view-spec.rules.v2.json:1 — new file absent at the baseline'
        - '[edit_pulse.new_file] src/grid_view_spec/validate/checks.py:1 — new file absent at the baseline'
        - '[edit_pulse.new_public_symbol] src/grid_view_spec/validate/refs.py:67 — new public callable `iter_action_targets`'
        - '[edit_pulse.new_public_symbol] src/grid_view_spec/validate/refs.py:107 — new public callable `iter_bound_searches`'
        - '[edit_pulse.new_public_symbol] src/grid_view_spec/validate/refs.py:123 — new public callable `iter_link_urls`'
        - '[edit_pulse.new_file] src/grid_view_spec/validate/rules.py:1 — new file absent at the baseline'
        - '[xray.cochange] untouched sibling ''src/grid_view_spec/wire_decode.py'' relates to ''tests/test_gridviewspec_validate.py'' (35 shared commits/callees)'
        - '[xray.cochange] untouched sibling ''src/grid_view_spec/mcp/fixtures.py'' relates to ''tests/test_gridviewspec_validate.py'' (32 shared commits/callees)'
        - '[xray.cochange] untouched sibling ''tests/test_gridviewspec_render_html.py'' relates to ''tests/test_gridviewspec_validate.py'' (24 shared commits/callees)'
        execution_digest_salt: index_generation=ce705609fc7e6373c05a8c8a9034a32babeff15e60f1238571518a4aa0aea447;live_files_digest=bc3095bc7600251667a72eb72ef6b83421ab240a75af6b1104050c096ec3f0a7
      - domain: lint
        check: lint
        passed: true
        summary: lint.lint passed (1 warning(s), 31 rule(s) evaluated)
        diagnostics:
        - '[edit_pulse.new_file] src/grid_view_spec/schema/grid-view-spec.rules.v2.json:1 — new file absent at the baseline'
        - '[edit_pulse.new_file] src/grid_view_spec/validate/checks.py:1 — new file absent at the baseline'
        - '[edit_pulse.new_public_symbol] src/grid_view_spec/validate/refs.py:67 — new public callable `iter_action_targets`'
        - '[edit_pulse.new_public_symbol] src/grid_view_spec/validate/refs.py:107 — new public callable `iter_bound_searches`'
        - '[edit_pulse.new_public_symbol] src/grid_view_spec/validate/refs.py:123 — new public callable `iter_link_urls`'
        - '[edit_pulse.new_file] src/grid_view_spec/validate/rules.py:1 — new file absent at the baseline'
        - '[xray.cochange] untouched sibling ''src/grid_view_spec/wire_decode.py'' relates to ''tests/test_gridviewspec_validate.py'' (35 shared commits/callees)'
        - '[xray.cochange] untouched sibling ''src/grid_view_spec/mcp/fixtures.py'' relates to ''tests/test_gridviewspec_validate.py'' (32 shared commits/callees)'
        - '[xray.cochange] untouched sibling ''tests/test_gridviewspec_render_html.py'' relates to ''tests/test_gridviewspec_validate.py'' (24 shared commits/callees)'
        execution_digest_salt: index_generation=ce705609fc7e6373c05a8c8a9034a32babeff15e60f1238571518a4aa0aea447;live_files_digest=bc3095bc7600251667a72eb72ef6b83421ab240a75af6b1104050c096ec3f0a7
  rollup:
    verified_invariants:
      applicable: []
      verified: []
```
