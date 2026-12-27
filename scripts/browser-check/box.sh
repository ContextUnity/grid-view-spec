#!/usr/bin/env bash
# box.sh OUT command... : GridViewSpec read-only, with browser_testing.py replaced by the one here
. "$(dirname "$0")/env.sh"
out=$1; shift; mkdir -p "$out"
exec "${BOX[@]}" --ro-bind "$REPO" "$REPO" --ro-bind "$KIT/browser_testing.py" "$REPO/tests/browser_testing.py" \
  --ro-bind "$WORK/bin" "$WORK/bin" --bind "$out" "$out" --chdir "$REPO" \
  "${BOX_ENV[@]}" --setenv PATH "$NODE_ROOT/bin:$REPO/.venv/bin:/usr/bin" "$@"
