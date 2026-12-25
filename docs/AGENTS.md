---
title: "Documentation and planning governance"
doc_type: guide
---

# Documentation and planning governance

Read `AGENTS.md` at the repository root.
Verify runtime claims against live source, configuration, and tests.
Write documentation in English.
Describe inputs, effects, results, and failure conditions in present tense.
Add a new published page to `NAV` in `website/sync-docs.py`, then run `./website/build.sh check`.
Change shared templates and styles in `themes/contextunity/` of the `contextunity-website` repository; keep only the landing page here.

## Plans and milestones

GridViewSpec owns its proposals and admitted work in this repository.

| Path | Holds |
| --- | --- |
| `docs/plans/` | Open proposals (`spec_planning` workflow via `acdd.yaml`). |
| `docs/plans/archive/` | Finished proposals. |
| `docs/milestones/` | Admitted contracts synced by ACDD. |

Give every plan frontmatter with a descriptive slug `id` (matching the plan filename stem, no `PLAN-NNN` prefix), `title`, `doc_type: plan`, and `status` (`planned`, `active`, `completed`, or `cancelled`). Do not add unknown frontmatter keys (`repository`, `project`, `area`) or legacy statuses (`queued`, `deferred`, `idea`); ACDD 0.9.4 validates spec/plan frontmatter fail-closed.
A finished proposal moves to `docs/plans/archive/` with `status: completed`.
There is no `active` directory.

Name a milestone `GV-NNN-slug.md`. Set frontmatter `id` to the same prefix and number, for example `GV-001`.
The number has the form `x0x`. The hundreds digit is the layer. The tens digit stays `0`. The units digit is the next slice: `GV-001`, then `GV-101` for the next layer.

| Band | Layer |
| --- | --- |
| `GV-00x` | Spec types, wire format, and column formatters |
| `GV-10x` | Form declarations and host editor hooks |
| `GV-20x` | Renderers and AG Grid runtime |
| `GV-30x` | Host backends, onboarding, and the MCP server |

Set `status: planned` until the first accepted claim.
Keep one to five tasks. Each task lists real files in `scope`.
Record `depends_on` on the milestone and on each task that cannot start yet.

Run GridViewSpec runs directly inside this repository with `acdd start <spec>`, which writes `<primary_worktree>/.acdd/state.sqlite`.

## Gates

The workflow in `.acdd/workflows/default.yaml` (`version: 2`, `inherit: code`, using `gates_patch:`) binds `test`, `build_check`, and `verify_all` commands (`./scripts/ci-gate.sh`) alongside roles, UI/typing guidance, and `lint.lint` checks. For localized bugfixes without a milestone spec, use `--workflow hotfix` (`.acdd/workflows/hotfix.yaml`).
ACDD 0.9.4 defines task gates (`build`, `review`, `deliver`, plus `rearchitect` on drift) and run stages (`blueprint_synthesis.synthesize`, `blueprint_synthesis.review`, `tasks`, `run_tests`, `polish`, `integration_review`, `handoff`).

| Gate | Role | Proof |
| --- | --- | --- |
| `blueprint_synthesis` | `architect` / `independent_reviewer` | Architectural blueprint synthesis (`proof: blueprint`) and independent review |
| `build` | `builder` | Passing `build_check` (`./scripts/ci-gate.sh`) with compiling, passing seam tests (`code.seam`, `exit_code == 0`) and clean `lint.lint` |
| `review` | `independent_reviewer` | Review findings/decision across `paths`, `claims`, `architecture`, `concurrency`, `project_isolation`, `administration` (`fail: build`, `fail_drift: rearchitect`) |
| `deliver` | `independent_reviewer` | Scoped delivery commit and receipt (`save.immutable: true`, `save.post: commit`) |
| `rearchitect` | `architect` | Architectural recovery after `architectural_drift`, routed back to `build` |

Review and deliver use a `--worker` id distinct from the accepted builder (`independent_from: [build]`).
Follow `ClaimResp.contract` and `ClaimResp.guidance`. Commands are in [docs/runbooks/acdd.md](runbooks/acdd.md).
Frontend conformance runs inside `./scripts/ci-gate.sh` (`npm run typecheck` and `npm run test:conformance` in `frontend/`).

## Documentation indexing

ACDD MCP splits Markdown into searchable sections and links those sections to code symbols.

1. Give new Markdown documents YAML frontmatter with `title` and `doc_type` (`architecture`, `adr`, `api`, `guide`, `contract`, or `plan`). Add frontmatter to existing pages when they are deliberately migrated into the ACDD documentation index; routine edits do not require retrofitting legacy pages.
2. Use `##` and `###` headings. Each heading is one search section.
3. Put code symbols in backticks. The identifier matches `[a-zA-Z_][a-zA-Z0-9_.:]*`.
4. Declare an architectural invariant in a `[!IMPORTANT]`, `[!WARNING]`, or `[!NOTE]` callout whose text contains `Invariant:`.
5. Link other documents with repository-relative paths.
6. Check commands, paths, and public claims against live source and tests.

Validate the workspace and rebuild the index from this repository with `acdd validate` and `acdd build`.
