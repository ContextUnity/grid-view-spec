---
title: "ACDD local execution"
doc_type: guide
---

# ACDD local execution

ACDD executes runs inside this repository via flat CLI commands (`acdd start`, `acdd claim`, `acdd verify`, `acdd submit`, `acdd context`, `acdd blackboard`) or the MCP state tools (`acdd_state`, `acdd_claim`, `acdd_verify`, `acdd_submit`, `acdd_blackboard`).
Task gates are `build`, `arch_review`, `impl_review`, `quick_fix`, `rearchitect`, and `deliver`.
Run stages are `blueprint_synthesis.synthesize`, `blueprint_synthesis.review`, `tasks`, `reconcile`, `run_tests`, `polish` / `quick_polish`, `integration_review`, and `handoff`.
Plan taxonomy and gate rules are in [docs/AGENTS.md](../AGENTS.md).

## Validation and inspection

```sh
acdd validate
acdd validate .acdd/workflows/default.yaml
acdd validate .acdd/workflows/hotfix.yaml
acdd validate .acdd/workflows/audit.yaml
acdd status
acdd next
acdd show <node-cursor>
acdd context [<node-cursor>] [--run <run-name>] [--worker <worker-id>]
```

## Start a run

```sh
acdd start docs/milestones/<GV-NNN-slug>.md --worktree
acdd start --goal "<summary>" --workflow hotfix --scope <path>
acdd start --goal "<summary>" --workflow audit --worktree
```

> [!NOTE]
> When running `acdd lint` or `acdd verify` concurrently across multiple worktrees, pass relative `-C .worktrees/<name>` and an isolated `--db /tmp/acdd-<worktree>.sqlite` consistently across `claim`, `verify`, `lint`, and `submit`.

## Claim, verify, and submit

Task gate cursors have the form `<task-ref>.<gate>` (for example, `facet-routing-and-parallel-refresh.build`). Use relative `--worktree .worktrees/<run-name>-<task-ref>` paths.

For the `build` gate (runs scoped `build_check` plus `lint.lint` across `arch, syntax, docs, duplicates, dead_tails, cycles`):

```sh
acdd claim <task-ref>.build --worker <builder-id> --worktree .worktrees/<run-name>-<task-ref>
acdd verify <task-ref>.build --worker <builder-id> --worktree .worktrees/<run-name>-<task-ref> --test <pytest-target>
acdd submit <task-ref>.build --action pass --worker <builder-id> --worktree .worktrees/<run-name>-<task-ref>
```

Review gates (`<task-ref>.arch_review` then `<task-ref>.impl_review`) and delivery (`<task-ref>.deliver`) use workers distinct from the accepted builder (`independent_from: [build]`).
On rejection, post structured `findings` via `acdd blackboard --action post --topic findings` first and reference `blackboard_message_id` in `--findings` (`kind: "minor_defect"`, `"defect"`, or `"architectural_drift"`).
Land delivered task branches onto the run branch via linear `rebase-ff`.

## Reconcile, run verification, integration review, and handoff

After all non-cancelled tasks are delivered and rebased onto the run branch:

```sh
# 1. Reconcile docs, lint rules, LLM context bundle, and website
acdd claim reconcile --worker <worker-id> --worktree .worktrees/<run-name>
acdd verify reconcile --worker <worker-id> --worktree .worktrees/<run-name>
acdd submit reconcile --action pass --worker <worker-id> --worktree .worktrees/<run-name>

# 2. Run full CI gate (./scripts/ci-gate.sh)
acdd claim run_tests --worker <verifier-id> --worktree .worktrees/<run-name>
acdd verify run_tests --worker <verifier-id> --worktree .worktrees/<run-name>
acdd submit run_tests --action pass --worker <verifier-id> --worktree .worktrees/<run-name>

# 3. Complete integration_review with an independent reviewer, write and validate
#    docs/memories/.retro/<workflow>/<spec_id_or_run_name>.md, then submit handoff:
acdd claim handoff --worker <coordinator-id> --worktree .worktrees/<run-name>
acdd submit handoff --action pass --worker <coordinator-id> --worktree .worktrees/<run-name>
```

Handoff flips closed `docs/specs/audit/AUD-*.md` findings, archives completed specs to `archive/`, records closure metadata, and prunes the active run into `run_tombstones`.
