#!/usr/bin/env bash
# Fast scoped check for ACDD tasks.build (`build_check`).
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

mode=""
targets=()
test_args=()
for arg in "$@"; do
  case "$arg" in
    --targets) mode="targets" ;;
    --test) mode="test" ;;
    *)
      if [[ "$mode" == "targets" ]]; then
        targets+=("$arg")
      elif [[ "$mode" == "test" ]]; then
        test_args+=("$arg")
      fi
      ;;
  esac
done

ruff_targets=()
pyright_targets=()
run_fe=0
run_demo=0

for t in "${targets[@]}"; do
  case "$t" in
    frontend) run_fe=1 ;;
    demo)
      ruff_targets+=("demo")
      run_demo=1
      ;;
    src/grid_view_spec|tests)
      ruff_targets+=("$t")
      pyright_targets+=("$t")
      ;;
    *) ruff_targets+=("$t") ;;
  esac
done

if (( ${#ruff_targets[@]} > 0 )); then
  uv run ruff check "${ruff_targets[@]}"
fi
if (( ${#pyright_targets[@]} > 0 )); then
  uv run basedpyright --warnings "${pyright_targets[@]}"
fi
if (( run_fe == 1 )); then
  npm run lint --prefix frontend
  npm run typecheck --prefix frontend
  npm run typecheck:strict --prefix frontend
fi
if (( run_demo == 1 )); then
  make -C demo build test TESTS=demo.tests
fi
if (( ${#test_args[@]} > 0 )); then
  uv run pytest "${test_args[@]}" -q -rA --tb=line
fi
