# grid-view-spec — Agent Router

Plan, milestone, and documentation rules are in [docs/AGENTS.md](docs/AGENTS.md).

No `git commit`, `git push`, `git checkout <file>`, or `git restore` without explicit user approval (outside ACDD automated `deliver`/`handoff` commits).

Load `close-review-findings` before fixing a defect or closing a review, `test-suite-rules` before authoring or refactoring tests, `commit-workflow` only after explicit commit authorization, and `agent-instructions` before changing agent guidance.
Repository-specific additions belong in `.agents/skills/<skill>/ADDON.md`; they must extend, not shadow, the global base skill.

Claim and submit commands are in [docs/runbooks/acdd.md](docs/runbooks/acdd.md).
Load `acdd` before code discovery or task operations, then follow `ClaimResp.contract` and `ClaimResp.guidance`.

## Routes

- Architecture: [gridviewspec-architecture.md](docs/maintainers/gridviewspec-architecture.md).
- Documentation authoring: [docs/AGENTS.md](docs/AGENTS.md).
- Demo application (own commands and deploy): [demo/AGENTS.md](demo/AGENTS.md).
- Package use: [.agents/skills/grid-view-spec-docs/SKILL.md](.agents/skills/grid-view-spec-docs/SKILL.md).
- Behavior & tests: global `close-review-findings` and `test-suite-rules`.
- Quality: [code-quality.md](../contextunity/docs/architecture/code-quality.md).

## ACDD 0.9.4 Workflow & Tool Routing

- Workflows: `.acdd/workflows/default.yaml` (inheriting `code` for `blueprint_synthesis -> build -> review -> deliver` with `rearchitect`, then `run_tests -> integration_review -> handoff` and `polish`), `.acdd/workflows/hotfix.yaml` (`--workflow hotfix`) for localized bugfixes, and `spec_planning` for `docs/plans/`.
- Release: run `acdd start --goal "Release vX.Y.Z" --workflow release --worktree` (`.acdd/workflows/release.yaml`) for documentation review, version bump, changelog, full verification, and demo alignment. Push, tag, and deploy only with explicit user approval.
- Mandatory ACDD navigation: use ACDD MCP (`code_map_*`, `ast_grep_search`, `acdd_read`, `acdd_search`/`get_doc`) or—when MCP is unavailable in a worker harness (e.g. `swarm` workers)—`acdd` CLI equivalents (`acdd read`, `acdd query ...`, `acdd ast grep`, `acdd docs ...`, `acdd lint`), never falling back to `read_file`/`cat`/`sed`/`rg` on indexed code/docs.
- Worker self-claim & worktrees: develop concurrent tasks in dedicated worktrees (`.worktrees/<run_name>-<task_ref>`), pass relative `--root .worktrees/<name>` / `--worktree .worktrees/<name>` to `acdd` on `$PATH`, and pass an isolated `--db /tmp/acdd-<worktree>.sqlite` when running concurrent `lint`/`verify` across worktrees. Reload gate authority read-only after compaction via `acdd context`.
- Hygiene & rejections: run `acdd lint` and `acdd query run duplicates|dead_tails` before submitting `build` or passing `review` / `integration_review`. Before rejecting a review, post structured `findings` to `acdd_blackboard` and reference `blackboard_message_id` (`kind: "defect"` or `"architectural_drift"`). Land delivered task branches via linear `rebase-ff` and write pre-handoff retrospectives to gitignored `docs/memories/<spec.name>.md`.

## Guards

For architecture design, refactors, or component changes, read the [maintainer architecture reference](docs/maintainers/gridviewspec-architecture.md) and the relevant [specification](docs/spec/index.md) or [host contract](docs/integration/host-contract.md) before choosing an approach or making the first edit. Record their concrete constraints in the task plan, recheck them when scope or ownership changes, and verify the change against them during review.

```bash
./scripts/ci-gate.sh
```

- Always ensure `./scripts/ci-gate.sh` passes cleanly (including `ruff format --check`, `ruff check`, `basedpyright`, pytest, and frontend typecheck/conformance) on the `build` gate.
- Strict ACDD snapshot immutability: do not edit or reformat files during `deliver` or after `review` (`save.immutable: true`). A worktree change relative to the accepted candidate snapshot triggers `TASK_CANDIDATE_MISMATCH`. If delivery fails, rebind via `acdd reopen`, renew verification, and obtain independent review before resubmitting.
- Boundaries: no `Any`, `cast`, pyright ignore; use narrowing/`TypeGuard`/`Protocol`/`TypedDict`/`JsonValue`.
- Keep `schema/grid-view-spec.v2.json`, `src/grid_view_spec/schema/grid-view-spec.v2.json`, and `frontend/src/types/generated/grid-view-spec.ts` synchronized.
- Use English-only gettext msgids and JavaScript i18n keys; keep translated text exclusively in locale catalogs.
- Tests: observable HTTP/output/wire behavior; no source-text assertions. Bad page/block input: explicit rejection.
- Core/MCP: no runtime `django.db` import (`tests/test_gridviewspec_mcp.py::test_mcp_modules_have_no_django_imports`). Export pipeline seam: `tests/test_gridviewspec_export.py::test_pipeline_module_has_no_runtime_xlsx_report_binding`.
- No discarded host/protocol parameter, circular-import workaround, generic `helpers.py`, or command module over 400 lines.
- For a local UI repair, change the smallest existing path. Do not introduce a lifecycle or adapter subsystem, or mix it into a grid dispatcher, unless two current consumers require the same owner boundary.
- For non-trivial changes, load global `code-quality` and apply its bug-fix admission and delegation gate.

## Skill routing

| Trigger | Route |
|---|---|
| Behavior/regression | `close-review-findings` before repair; `test-suite-rules` for seam coverage |
| Typing/payload boundary | ContextUnity contract-boundary guidance → named verification lane |
| Export/render/host | Architecture doc + export/render tests |
| MCP migration | `grid-view-spec-mcp` + [MCP guide](docs/tools/mcp-server.md) |
| Django/HTMX | `tests/test_gridviewspec_django_views.py` |
| Public Python | [python-types.md](docs/reference/python-types.md) |

## Lint configuration

- `.acdd/lint/`: `zones.yaml`, `rules.yaml` (layer and typing boundaries), `owners.yaml` (the one owner of each data rule), `settings.yaml` (built-in rule settings), `allow.yaml` (baseline; regenerate only with `acdd lint --categories all --write-allow` after owner approval).
- `.acdd/frameworks/grid-view-spec.yaml`: host and backend protocols whose implementers are entry points. Bundle entry points are the `exports` of `frontend/package.json`; keep them equal to `frontend/asset-manifest.json` bundles.
