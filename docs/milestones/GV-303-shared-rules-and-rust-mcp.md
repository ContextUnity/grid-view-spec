---
id: GV-303
title: Declarative spec rules and a single-binary Rust MCP server
doc_type: contract
status: planned
owners:
- schema/
- src/grid_view_spec/schema/
- src/grid_view_spec/validate/
- frontend/src/types/generated/grid-view-spec.ts
- src/grid_view_spec/mcp/
- mcp-server/
- scripts/
- tests/
- demo/
- docs/
- .github/workflows/
- .agents/skills/grid-view-spec-mcp/SKILL.md
- .mcp.json.example
- README.md
invariants:
- 'INV-RULES-SINGLE-SOURCE: Validation rules and default values are declared once as data beside the JSON schema. Python and Rust read that data; neither keeps its own list of rules, messages, or defaults.'
- 'INV-RULES-FAIL-CLOSED: An engine that meets a rule kind it does not know stops with an error. It never skips the rule.'
- 'INV-ENGINE-PARITY: Python and Rust return the same result, codes, paths, messages, and normalized spec for every shared example.'
- 'INV-MCP-WIRE-STABLE: Tool names, arguments, and response envelopes of the MCP server stay the same.'
- 'INV-CORE-PURE-PYTHON: The grid-view-spec package keeps one platform-independent wheel. Only the server package contains a binary.'
- 'INV-MCP-LOCAL: The server speaks stdio only. It opens no network connection and reads no project files.'
acceptance_criteria:
- 'AC-1: GIVEN the existing validation tests, WHEN Python validates through the declared rules, THEN codes, severities, paths, and messages do not change.'
- 'AC-2: GIVEN a new rule of an existing kind, WHEN it is added to the data file, THEN both engines enforce it without a code change.'
- 'AC-3: GIVEN a default value that differs between a Python type and the declared data, WHEN the tests run, THEN they fail and name the field.'
- 'AC-4: GIVEN the shared examples of valid, invalid, and malformed specs and patches, WHEN both engines process them, THEN the answers match.'
- 'AC-5: GIVEN Linux, macOS, or Windows without a Rust toolchain, WHEN a user installs grid-view-spec[mcp] or grid-view-spec-mcp from PyPI, THEN gridviewspec-mcp starts and answers a validate call.'
- 'AC-6: GIVEN a machine without Python, WHEN the user follows the terminal install steps, THEN the release binary is checked against its checksum and starts.'
depends_on: []
---

# Declarative spec rules and a single-binary Rust MCP server

## Outcome and purpose

The MCP server needs Python and 77 installed packages, and it starts slowly. A second implementation
is safe only when it does not copy the rules. Validation is mostly a set of repeated checks: unique
values, references to a block of a given type, exactly one of two fields, a field that requires
another one, allowed values, and compatibility tables. This milestone declares those checks and the
default values as data, moves Python to that data, and then replaces the Python MCP server with one
Rust binary that embeds the same data.

An illustrative rule:

```yaml
- code: EDIT_COMMIT_XOR
  at: blocks[type=table].edit
  exactly_one: [commit_endpoint, commit_callback]
  message: table edit must set exactly one of commit_endpoint or commit_callback
```

## Distribution

- `grid-view-spec-mcp` is a separate PyPI project with one wheel for each platform and no Python
  dependencies. The `mcp` extra of `grid-view-spec` installs the same version of it.
- Platforms: Linux, macOS, and Windows on x86-64; Linux and macOS on ARM64.
- Each GitHub release carries the same binaries with checksums and terminal install steps.

## Scope boundaries

- Rendering, export, and search stay in Python and TypeScript.
- Python callers keep `validate_spec` and `normalize_spec` as they are; they do not call Rust.
- The check for values that JSON cannot hold, such as a function, stays in Python only.
- Link-URL safety and patch application are code in both engines, covered by the shared examples.
- Code signing for macOS and Windows is outside this milestone.

## Prerequisites

The repository owner makes these changes, because `pyproject.toml` and `uv.lock` are protected paths
and PyPI access belongs to the owner:

- register the trusted publisher for `grid-view-spec-mcp` before the first release;
- in the release that ships the binary, point the `mcp` extra to `grid-view-spec-mcp`, and remove
  `fastmcp` and the `gridviewspec-mcp` script from `grid-view-spec`. Two packages must not install
  the same command.

## Current consumers

| Surface | Consumers |
|---|---|
| `gridviewspec-mcp` command | `.mcp.json`, `.mcp.json.example`, `scripts/install-mcp-cli.sh`, `docs/tools/mcp-server.md`, `docs/grid-view-spec.mcp`, the demo MCP page, nszu `.mcp.json` |
| `grid_view_spec.mcp` modules | `demo/demo/views.py`, repository tests, `contextunity-ext-commerce/tests/test_grid_specs.py` |
| `validate_spec`, `normalize_spec` | hosts, renderers, tests |

Removing the Python modules affects Commerce, so its test moves to a public import first.

## Tasks in this milestone

### task: declared-defaults

At planning time 52 non-empty defaults are in the schema and 33 exist only in the Python types.

Edge cases:

- a default is an empty string, an empty list, or null -> the data states it like any other value
- a field has a default in only one place -> the test names the type and the field

```yaml
task_ref: declared-defaults
target: |
  Declare every default value of the wire types in the schema and fail the tests when a Python type and the schema disagree. Keep both schema copies and the generated TypeScript types synchronized.
scope:
- schema/grid-view-spec.v2.json
- src/grid_view_spec/schema/grid-view-spec.v2.json
- frontend/src/types/generated/grid-view-spec.ts
- tests/test_gridviewspec_schema_drift.py
depends_on: []
```

### task: declared-rules

Edge cases:

- blocks inside a nested overlay spec, nested areas, and nested menu items -> checked as today
- a policy with registered renderers or validators -> the rule uses the policy values
- an unknown rule kind or a malformed rule file -> an error at load time
- several errors in one spec -> all are reported, in the current order

```yaml
task_ref: declared-rules
target: |
  Declare the validation rules as data beside the schema, make Python validation read them, and delete the hand-written checks they replace. Publish the shared examples with expected diagnostics.
scope:
- schema/grid-view-spec.rules.v2.json
- src/grid_view_spec/schema/grid-view-spec.rules.v2.json
- src/grid_view_spec/validate/**
- tests/fixtures/spec_rules_conformance.json
- tests/test_gridviewspec_validate.py
- docs/maintainers/gridviewspec-architecture.md
depends_on:
- declared-defaults
```

### task: rust-spec-engine

Edge cases:

- malformed JSON, a wrong type, or an unknown field -> the same answer as the Python decoder
- a deeply nested spec -> a diagnostic, not a crash
- non-ASCII text and large integers -> unchanged after normalization
- a patch that fails halfway -> the same diagnostics and no partial result

```yaml
task_ref: rust-spec-engine
target: |
  Add a Rust crate that embeds the schema, rules, and defaults and decodes, validates, normalizes, and patches a wire spec. Prove parity with Python through the shared examples.
scope:
- mcp-server/**
- tests/fixtures/spec_rules_conformance.json
- tests/fixtures/spec_patch_conformance.json
- tests/test_gridviewspec_a2ui.py
- .github/workflows/ci.yml
depends_on:
- declared-rules
```

### task: rust-mcp-server

Edge cases:

- the client closes the input -> the process ends
- the catalog or an example changes in the package -> CI fails until the embedded copy is refreshed
- the current command-line policy options -> accepted with the same meaning

```yaml
task_ref: rust-mcp-server
target: |
  Serve the existing seven tools over stdio from the Rust binary, with the catalog, schema, and examples embedded at build time and compared with the package in CI.
scope:
- mcp-server/**
- scripts/export_mcp_data.py
- tests/test_gridviewspec_mcp.py
- .github/workflows/ci.yml
depends_on:
- rust-spec-engine
```

### task: binary-distribution

Edge cases:

- an older Linux distribution or Alpine -> the binary has no dependency on the system C library
- a platform without a wheel -> the install fails with a clear message
- `uvx`, `pip`, and `uv tool install` -> each documented command is run in CI on Linux, macOS, and Windows
- one platform fails to build -> nothing is published

```yaml
task_ref: binary-distribution
target: |
  Build and test the binary for each supported platform, publish platform wheels to PyPI and checked binaries to the GitHub release, and remove the Python server. Update every place that starts the server.
scope:
- .github/workflows/**
- mcp-server/**
- src/grid_view_spec/mcp/**
- scripts/install-mcp-cli.sh
- tests/**
- demo/demo/**
- docs/tools/mcp-server.md
- docs/grid-view-spec.mcp
- docs/index.md
- docs/changelog.md
- docs/integration/host-contract.md
- docs/concepts/backends.md
- docs/guides/host-dependency-policy.md
- .mcp.json.example
- .agents/skills/grid-view-spec-mcp/SKILL.md
- README.md
depends_on:
- rust-mcp-server
```
