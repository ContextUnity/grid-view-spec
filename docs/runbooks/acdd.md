---
title: "ACDD local execution"
doc_type: guide
---

# ACDD local execution

ACDD 0.9.4 executes runs directly inside this repository using flat CLI commands (`acdd start`, `acdd claim`, `acdd verify`, `acdd submit`, `acdd context`, `acdd blackboard`) or the five MCP state tools (`acdd_state`, `acdd_claim`, `acdd_verify`, `acdd_submit`, `acdd_blackboard`).
Task gates are `build`, `review`, `deliver` (plus `rearchitect` on drift), and run stages are `blueprint_synthesis.synthesize`, `blueprint_synthesis.review`, `tasks`, `run_tests`, `polish`, `integration_review`, and `handoff`.
Plan taxonomy and gate rules are in [docs/AGENTS.md](../AGENTS.md).

## Validation and inspection

```sh
acdd validate
acdd validate .acdd/workflows/hotfix.yaml
acdd status
acdd next
acdd show <node-cursor>
acdd context [<node-cursor>] [--run <run-name>] [--worker <worker-id>]
```

## Start a run

```sh
acdd start docs/milestones/<GV-NNN-slug>.md --worktree
acdd start --goal "<summary>" --workflow hotfix --scope <path>
```

> [!NOTE]
> When running `acdd lint` or `acdd verify` concurrently across multiple worktrees, pass relative `--root .worktrees/<name>` and an isolated `--db /tmp/acdd-<worktree>.sqlite` consistently across `claim`, `verify`, `lint`, and `submit`.

## Claim, verify, and submit

Task gate cursors have the form `<task-ref>.<gate>` (for example, `facet-routing-and-parallel-refresh.build`). Use relative `--worktree .worktrees/<run-name>-<task-ref>` paths.

For the `build` gate (runs `./scripts/ci-gate.sh`, `code.seam`, and scoped `lint.lint`):

```sh
acdd claim <task-ref>.build --worker <builder-id> --worktree .worktrees/<run-name>-<task-ref>
acdd verify <task-ref>.build --worker <builder-id> --worktree .worktrees/<run-name>-<task-ref>
acdd submit <task-ref>.build --action pass --worker <builder-id> --worktree .worktrees/<run-name>-<task-ref>
```

Review (`<task-ref>.review`) and delivery (`<task-ref>.deliver`) must use a `--worker` distinct from the accepted builder (`independent_from: [build]`).
Pass structured review JSON via `--evidence` across `paths`, `claims`, `architecture`, `concurrency`, `project_isolation`, and `administration`. On rejection, post structured `findings` via `acdd blackboard --action post --topic findings` first and reference `blackboard_message_id` in `--findings` (`kind: "defect"` or `"architectural_drift"`).
Land delivered task branches onto the run branch strictly via linear `rebase-ff`.

## Run verification, integration review, and handoff

After all non-cancelled tasks are delivered and rebased onto the run branch:

```sh
acdd claim run_tests --worker <verifier-id> --worktree .worktrees/<run-name>
acdd verify run_tests --worker <verifier-id> --worktree .worktrees/<run-name>
acdd submit run_tests --action pass --worker <verifier-id> --worktree .worktrees/<run-name>
# Complete integration_review with an independent reviewer, write docs/memories/<spec.name>.md, then:
acdd claim handoff --worker <coordinator-id> --worktree .worktrees/<run-name>
acdd submit handoff --action pass --worker <coordinator-id> --worktree .worktrees/<run-name>
```

Handoff archives the completed specification to `docs/milestones/archive/` (or `docs/plans/archive/`), records closure metadata, and prunes the active run into `run_tombstones`.
