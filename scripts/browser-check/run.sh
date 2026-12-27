#!/usr/bin/env bash
# run.sh NAME gvs|commerce|features|resources : BROWSER_CMD is the server command with {port} in it
: "${BROWSER_CMD:?set BROWSER_CMD}"
export BROWSER_CMD
. "$(dirname "$0")/env.sh"
out=$WORK/out/$1/$2; rm -rf "$out"; mkdir -p "$out"; start=$(date +%s)
case $2 in
  gvs)
    {
      for i in 0 1 2 3 4 5; do echo "test_ag_grid_tooltip_browser $i/6"; done
      for i in 0 1 2; do echo "test_gridviewspec_browser_contracts $i/3"; done
      (cd "$REPO" && grep -l browser_testing tests/test_*.py) | xargs -n1 basename -s .py |
        grep -v -x -e test_ag_grid_tooltip_browser -e test_gridviewspec_browser_contracts | sed 's#$# 0/1#'
    } > "$out/parts"
    xargs -P 5 -L 1 "$KIT/gvs-part.sh" "$out" < "$out/parts" ;;
  commerce)
    cut -d: -f1 "$KIT/commerce-tests.txt" | sort -u | xargs -P 5 -L 1 "$KIT/commerce-part.sh" "$out" ;;
  features)
    timeout 60 "$KIT/box.sh" "$out" env PYTHONPATH="$REPO" python "$KIT/features.py" "$out"
    timeout 60 "$KIT/box.sh" "$out" env PYTHONPATH="$REPO" python "$KIT/keys.py" "$out"
    exit ;;
  resources)
    # The page of an AG Grid test; run gvs first.
    page=$(grep -rl 'BACKEND = "ag_grid"' "$WORK/out" --include=table-edit.html | sort | head -1)
    cp "$page" "$WORK/bin/grid.html" || exit 1
    for round in 1 2; do for tabs in 1 5; do for driver in raw pw; do
      timeout 60 "$KIT/box.sh" "$out/$driver-$tabs-$round" env PYTHONPATH="$REPO" python "$KIT/measure.py" "$driver" \
        "file://$WORK/bin/grid.html" "$tabs" "$out/$driver-$tabs-$round"
    done; done; done
    exit ;;
esac
cat "$out"/*.log | grep -E '^tests/.* (PASSED|FAILED|ERROR)' | sed -E 's/ +\[ *[0-9]+%\]$//' | sort -u > "$out/results.txt"
echo "$1 $2: passed $(grep -c ' PASSED' "$out/results.txt"), failed $(grep -c -E ' (FAILED|ERROR)' "$out/results.txt"), $(($(date +%s) - start)) s"
for log in "$out"/*.log; do tail -1 "$log" | grep -q -E 'passed|failed|error' || echo "UNFINISHED $log"; done
grep -E ' (FAILED|ERROR)' "$out/results.txt"
