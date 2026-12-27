#!/usr/bin/env bash
# commerce-part.sh OUT test_file : Commerce writes go to a layer that is dropped after the run
. "$(dirname "$0")/env.sh"
project=$ROOT/contextunity-ext-commerce; name=$(basename "$2" .py)
grep "^$2::" "$KIT/commerce-tests.txt" > "$1/$name.ids"
timeout 280 "${BOX[@]}" --overlay-src "$ROOT" --tmp-overlay "$ROOT" --ro-bind "$WORK/bin" "$WORK/bin" \
  --bind "$1" "$1" --chdir "$project" "${BOX_ENV[@]}" \
  --setenv PATH "$NODE_ROOT/bin:$project/.venv/bin:/usr/bin" --setenv CHROMIUM_PATH /usr/bin/chromium \
  --setenv NODE_OPTIONS "--require $KIT/playwright-shim.cjs" \
  python -m pytest -p no:cacheprovider -v -rf --tb=short --basetemp=/tmp/bt "@$1/$name.ids" > "$1/$name.log" 2>&1
