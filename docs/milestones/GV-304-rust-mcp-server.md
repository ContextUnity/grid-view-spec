---
id: GV-304
title: Single-binary Rust MCP server
doc_type: contract
status: planned
owners:
- mcp-server/
- src/grid_view_spec/mcp/
- src/grid_view_spec/schema/
- src/grid_view_spec/validate/
- scripts/
- tests/
- demo/
- docs/
- .github/workflows/
- .agents/skills/grid-view-spec-mcp/SKILL.md
- .mcp.json.example
- README.md
invariants:
- 'INV-RUST-NO-COPY: Rust embeds the schema and rule files that the Python package ships. It keeps no list of rules, messages, enum values, or defaults of its own.'
- 'INV-ENGINE-PARITY: Python and Rust return the same result, codes, paths, messages, and normalized spec for every shared example.'
- 'INV-MCP-WIRE-STABLE: Tool names, arguments, and response envelopes of the MCP server stay the same.'
- 'INV-CORE-PURE-PYTHON: The grid-view-spec package keeps one platform-independent wheel. Only the server package contains a binary.'
- 'INV-MCP-LOCAL: The server speaks stdio only. It opens no network connection and reads no project files.'
acceptance_criteria:
- 'AC-1: GIVEN the shared examples of valid, invalid, and malformed specs and patches, WHEN both engines process them, THEN the answers match.'
- 'AC-2: GIVEN a new rule of an existing kind in the packaged data, WHEN the server is built, THEN it enforces the rule without a code change.'
- 'AC-3: GIVEN Linux, macOS, or Windows without a Rust toolchain, WHEN a user installs grid-view-spec-mcp from PyPI, THEN the server starts and answers a validate call.'
- 'AC-4: GIVEN a machine without Python, WHEN the user follows the terminal install steps, THEN the release binary is checked against its checksum and starts.'
depends_on:
- GV-303
---

# Single-binary Rust MCP server

## Outcome and purpose

The MCP server needs Python and 77 installed packages, and it starts slowly. After
[GV-303](archive/GV-303-shared-rules-and-rust-mcp.md) the rules and defaults are data, so one Rust binary can
answer the same calls without a second copy of them. The binary replaces the Python server.

## Distribution

- `grid-view-spec-mcp` is a separate PyPI project with one wheel for each platform and no Python
  dependencies. It is the documented way to install the server. The `mcp` extra of `grid-view-spec`
  installs the same version of it.
- The package installs the server as `grid-view-spec-mcp`, so `uvx grid-view-spec-mcp` works, and as
  `gridviewspec-mcp`, so existing agent settings keep working.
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
- publish `grid-view-spec-mcp` first, because the lock file cannot name a package that PyPI does not
  have. Then point the `mcp` extra to it, and remove `fastmcp` and the `gridviewspec-mcp` script from
  `grid-view-spec`. Two packages must not install the same command;
- choose the version for the removal of the `grid_view_spec.mcp` modules, which is a breaking change.

## Current consumers

| Surface | Consumers |
|---|---|
| `gridviewspec-mcp` command | `.mcp.json`, `.mcp.json.example`, `scripts/install-mcp-cli.sh`, `docs/tools/mcp-server.md`, `docs/grid-view-spec.mcp`, the demo MCP page, nszu `.mcp.json` |
| `grid_view_spec.mcp` modules | `demo/demo/views.py`, repository tests, `contextunity-ext-commerce/tests/test_grid_specs.py` |
| `validate_spec`, `normalize_spec` | hosts, renderers, tests |

Removing the Python modules affects Commerce, so its test moves to a public import first.

## Tasks in this milestone

### task: rust-wire-codec

Edge cases:

- malformed JSON, a wrong type, or an unknown field -> the same answer as the Python decoder
- a deeply nested spec -> a diagnostic, not a crash
- non-ASCII text and large integers -> unchanged after normalization

```yaml
task_ref: rust-wire-codec
target: |
  Add a Rust crate that embeds the packaged schema, decodes a wire spec with the declared types and defaults, and encodes it again with the same result as Python for every shared example.
scope:
- mcp-server/**
- .github/workflows/ci.yml
depends_on: []
```

### task: rust-rule-engine

Edge cases:

- a rule kind or named check that the engine does not know -> the build or the start fails
- a patch that fails halfway -> the same diagnostics as Python and no partial result
- a form value that names a grouped option (`children`) -> rejected as today; the rule file states it and an
  example covers it
- a `one_of` rule with both `by` and `also`, a `count` rule without limits, or any malformed rule file -> both
  engines refuse the file with their own load error
- quotes, backslashes, line breaks, and non-ASCII text in a value -> the same message as Python

```yaml
task_ref: rust-rule-engine
target: |
  Validate, normalize, and patch a wire spec in Rust from the packaged rules. Prove parity with Python through the shared examples.
scope:
- mcp-server/**
- src/grid_view_spec/schema/grid-view-spec.rules.v2.json
- src/grid_view_spec/validate/rules.py
- tests/test_gridviewspec_validate.py
- tests/fixtures/spec_rules_conformance.json
- tests/fixtures/spec_patch_conformance.json
- tests/test_gridviewspec_a2ui.py
depends_on:
- rust-wire-codec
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
- rust-rule-engine
```

### task: binary-distribution

Edge cases:

- an older Linux distribution or Alpine -> the binary has no dependency on the system C library
- a platform without a wheel -> the install fails with a clear message
- `uvx`, `pip`, and `uv tool install` -> each documented command is run in CI on Linux, macOS, and Windows
- one platform fails to build -> nothing is published
- `pip install --upgrade` from a version that owned the command -> the documented steps leave a working command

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
