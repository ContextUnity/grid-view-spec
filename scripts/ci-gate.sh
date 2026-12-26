#!/usr/bin/env bash
# Local + pre-commit gate — mirrors CI ``test`` and ``build-js`` conformance steps.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

uv run ruff format --check .
uv run ruff check .
uv run basedpyright --warnings src/grid_view_spec tests
acdd build >/dev/null
acdd lint --severity error
uv run pytest -q
make -C demo build test TESTS=demo.tests
npm run lint --prefix frontend
npm run typecheck --prefix frontend
npm run typecheck:strict --prefix frontend
npm run gen:types:check --prefix frontend
npm run test:conformance --prefix frontend
npm run test:chart-conformance --prefix frontend
