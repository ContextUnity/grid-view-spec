---
title: "Documentation and planning governance"
doc_type: guide
---

# Documentation and planning governance

Read [`AGENTS.md`](../AGENTS.md) at the repository root.
Verify runtime claims against live Python source, configuration, and tests.
Write documentation in English. Use Ukrainian for illustrative narrative examples.
Describe inputs, effects, results, and failure conditions in present tense.
Express instructions as affirmative imperatives (`Use`, `Write`, `Keep`, `Verify`, `Preserve`).

## Documentation layers

Every indexed directory uses these roles:

| Path | Contains |
| --- | --- |
| `docs/AGENTS.md` | Authoring rules and indexing governance for this tree |
| `docs/README.md` | Documentation navigation and catalog |
| `docs/architecture/` | Django host architecture, boundaries, and system topology |
| `docs/runbooks/` | Operational procedures and development commands |
| `docs/testing/` | Verification gates, test domains, and browser test setup |
| `docs/plans/` | Design proposals, UI audit plans, and detector summaries |

## ACDD MCP indexing rules

ACDD MCP parses documentation into searchable sections and links them to code symbols in `.acdd/code-map.sqlite`.

1. **YAML frontmatter**:
   Begin every Markdown file at byte 0 with valid YAML:
   ```yaml
   ---
   title: "Descriptive Document Title"
   doc_type: architecture # architecture | adr | api | guide | contract | plan
   ---
   ```
2. **Heading chunking**:
   Use clear second-level (`##`) and third-level (`###`) headings. ACDD splits documents at headings into indexed sections (`DocSection`). Each section forms an independent BM25 full-text search unit.
3. **Symbol linkage**:
   Enclose code symbols in backticks matching `[a-zA-Z_][a-zA-Z0-9_.:]*`:
   - Examples: `GridViewSpec`, `demo.views.formatters`, `demo.showcases.ag_grid.build_ag_grid_spec`.
   - ACDD automatically extracts backticked symbols and creates bidirectional graph edges between documentation sections and code entities.
4. **Architectural invariants**:
   Declare architectural invariants within GitHub alert callouts containing `Invariant:`:
   ```markdown
   > [!IMPORTANT]
   > Invariant: The Django host retains 100% ownership of database queries, data slicing, and security boundaries; GridViewSpec validates and renders the structural UI contract.
   ```
   Supported alert tags: `[!IMPORTANT]`, `[!WARNING]`, `[!NOTE]`.
   ACDD marks matching sections with `is_invariant: true`, indexing them for prioritized display during impact analysis and symbol inspection.
5. **Relative links**:
   Resolve cross-document links using relative repository paths.

## Verification

Rebuild the index and verify documentation retrieval:

```bash
acdd build .
acdd docs search "overview"
```
