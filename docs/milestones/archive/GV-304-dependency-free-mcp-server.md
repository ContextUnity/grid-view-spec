---
id: GV-304
title: MCP server without third-party packages
doc_type: contract
status: completed
owners:
- src/grid_view_spec/mcp/
- src/grid_view_spec/validate/
- src/grid_view_spec/render/a2ui.py
- tests/
- docs/
- scripts/install-mcp-cli.sh
- README.md
- .agents/skills/grid-view-spec-mcp/SKILL.md
invariants:
- 'INV-MCP-STDLIB: The MCP server uses only the standard library and the package itself.'
- 'INV-MCP-WIRE-STABLE: Tool names, arguments, descriptions, and answers stay the same.'
- 'INV-CODES-ONE-SOURCE: Each diagnostic code is declared once: in the rule file, or next to the Python code that raises it.'
acceptance_criteria:
- 'AC-1: GIVEN an environment with only grid-view-spec, WHEN gridviewspec-mcp starts, THEN an independent MCP client lists and calls all seven tools, also through python -m grid_view_spec.mcp and with each --policy option.'
- 'AC-2: GIVEN malformed input, an unknown tool, or wrong arguments, WHEN the server reads it, THEN it answers an error and continues.'
- 'AC-3: GIVEN the catalog, WHEN a client reads diagnostic_codes, THEN it lists every code that the package can raise and no other.'
depends_on:
- GV-303
---

# MCP server without third-party packages

## Outcome and purpose

The server exposes seven synchronous functions, but `fastmcp` brings at least 74 of its 77 installed
packages. The tools alone load in 0.2 s with 28 MB; the running server takes 1.3 s and about 90 MB.
A small loop over standard input and output replaces the library.

A Rust binary was planned under this number and rejected: it needs about 2,400 lines and a second
implementation of the decoder, and its only further benefit is a machine without Python.

## Scope boundaries

- stdio is the only transport.
- `fastmcp` stays a development dependency, as an independent client for the tests.
- The module `grid_view_spec.validate.codes` goes away; the changelog names it.
- The `mcp` extra goes away, because an empty extra is a second name for the plain package. The repository
  owner approves that change: `pyproject.toml` and `uv.lock` are protected paths.

## Tasks in this milestone

### task: stdio-server

Edge cases:

- a line that is not JSON, or a request that is nested very deeply -> an error, and the process continues
- the client closes the input -> the process ends
- non-ASCII text under any locale -> unchanged
- a tool writes to standard output -> the protocol stream stays valid

```yaml
task_ref: stdio-server
target: |
  Serve the seven tools over stdio with the standard library, with the same answers as before, and give every diagnostic code one source.
scope:
- src/grid_view_spec/mcp/**
- src/grid_view_spec/validate/**
- src/grid_view_spec/render/a2ui.py
- tests/test_gridviewspec_mcp.py
- tests/test_gridviewspec_validate.py
- tests/test_gridviewspec_column_settings.py
- tests/test_gridviewspec_edit.py
- docs/tools/mcp-server.md
- docs/grid-view-spec.mcp
- docs/maintainers/gridviewspec-architecture.md
- docs/llm/grid-view-spec-llm-context.md
- scripts/install-mcp-cli.sh
- README.md
- .agents/skills/grid-view-spec-mcp/SKILL.md
depends_on: []
```
