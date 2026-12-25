# LLM context bundle

Single markdown file with the core documentation pages of this package — suitable for pasting into an agent session, RAG indexing, or project rules.

## Download

| Source | Link |
|--------|------|
| **Bundle file (GitHub Pages)** | [grid-view-spec-llm-context.md](https://alpiua.github.io/grid-view-spec/llm/grid-view-spec-llm-context.md) |
| **Path in repository** | `docs/llm/grid-view-spec-llm-context.md` |

Local preview (regenerates bundle + serves docs):

```bash
./scripts/docs_serve.sh
```

Regenerate bundle only:

```bash
uv sync --group dev
uv run python scripts/build_llm_context.py
```

## What is included

The page list is `SOURCES` in `scripts/build_llm_context.py`:

- home, getting started, and the concept pages;
- the spec contract, layout, and validation;
- the block catalog and the page composer;
- tables overview, simple table, and AG Grid;
- filter semantics and the export page pattern;
- Python types, template tags, and the JavaScript API;
- i18n and the changelog.

Other pages, such as charts, forms, facets, and the host contract, are on the documentation site only.

## Regenerate

The bundle is **not** hand-edited. After changing any doc page:

```bash
uv run python scripts/build_llm_context.py
git add docs/llm/grid-view-spec-llm-context.md
```

CI runs the same script before `mkdocs build` and fails when the committed bundle differs.

## For agents

Read [Agent skill](skill.md) for when to load this file and how to use it with coding agents.
