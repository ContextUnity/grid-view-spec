# GridViewSpec Demo

Planning and portfolio-state requests load global `planner`, then
[`.agents/skills/planner/ADDON.md`](.agents/skills/planner/ADDON.md).

Run commands from this repository. The demo owns Django host behavior; the
`grid-view-spec` package owns validated structure, renderers, and browser runtime.

## Routes

- Documentation and catalog: [docs/README.md](docs/README.md).
- Documentation governance: [docs/AGENTS.md](docs/AGENTS.md).
- Host boundary and architecture: [docs/architecture/README.md](docs/architecture/README.md).
- Testing and verification: [docs/testing/README.md](docs/testing/README.md).
- Runbooks and operations: [docs/runbooks/README.md](docs/runbooks/README.md).
- Code discovery and lifecycle: load `acdd` skill (`0.6.1`); prefer ACDD MCP tools (`code_map_*`, `acdd_read`, `search_docs`, `acdd_state`, `acdd_claim`, `acdd_verify`, `acdd_submit`, `acdd_blackboard`) or flat `acdd` CLI (`acdd start`, `acdd claim`, `acdd verify`, `acdd submit`, `acdd blackboard`).
- Defect or review closure: load `close-review-findings` first.
- Commit work: load `commit-workflow` only after explicit authorization.
- Agent guidance: load `agent-instructions`.

Use a repository add-on only at `.agents/skills/<skill>/ADDON.md`; it extends a
global skill and must not shadow it with a local `SKILL.md` of the same name.

## Gates

```bash
make build
make test
uv run python manage.py test demo.test_browser
```

Do not modify the sibling `grid-view-spec` repository unless the task explicitly
owns that cross-repository change.
