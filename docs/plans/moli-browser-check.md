---
id: moli-browser-check
title: "Recheck Moli as the browser of the browser tests"
doc_type: plan
workflow: spec_planning
status: planned
---

# Recheck Moli as the browser of the browser tests

**Area:** `gridviewspec`

The browser tests of GridViewSpec and Commerce run on Chromium. Moli is a headless browser with real layout that uses about a third of the memory of Chromium.
It fails some of the tests, so Chromium stays. This plan states when to test Moli again, how, and what result permits a change.

## When to run

Run the check when a Moli release states that both defects are fixed:

- `Enter` in a changed text field fires `change`. Moli 1.1.36 fires it only when the field loses focus.
- A date field accepts typed digits and applies `min` and `max`.

The releases are at `https://github.com/lexmount/moli/releases`.

## Result of 2026-12-27

All browsers run through the same kit. The kit itself fails three tests on Chromium that pass in the normal test run.

| Measure | Chromium | Blood Browser 0.1.12 | Moli 1.1.36 `--realtime` | Lightpanda 1.0.11 | Obscura 0.2.9 |
| --- | --- | --- | --- | --- | --- |
| GridViewSpec tests, of 158 | 156 | 144 *(72 s)* | 124 | 141 | 119 |
| Commerce tests, of 19 | 18 | 16 *(76 s)* | 17 | 12 | 2 |
| Memory with 1 and 5 tabs, MB | 422 / 569 | ~200 / ~462 (`raw`), ~260 / ~533 (`pw`) | 141 / 275 | 89 / 167 | 127 / 269 |
| AG Grid page ready with 1 and 5 tabs, s | 0.5 / 1.2 | 0.42 / 0.92 (`raw`), 0.61 / 1.23 (`pw`) | 0.5 / 2.2 | 0.25 / 0.5 | 0.65 / 2.7 |

Moli with `--lazy` passes 1 of the 19 Commerce tests. Use `--realtime`.

### Blood Browser 0.1.12 (tested 2026-12-29)

- `Enter` in a changed text field fires `change` (`keys.py`: `i:keydown=Enter`, `i:change`), so all 21 `Enter` tests pass.
- Standalone 27 MB binary; idle CDP server uses 8.7 MB RSS; `pw.chromium.connect_over_cdp` works out of the box.
- **16 GridViewSpec failures** (2 also fail on Chromium in the kit: `test_currency_cells_render_in_browser_with_raw_values`, `test_simple_table_sort_in_browser`):
  - 9 date-field tests in `test_table_edit_commits_settle_once` (`cell-date-*` and `simple-date-*`)
  - 3 in `tests/test_search_parity_browser.py` (`de`, `en`, `uk`)
  - `test_initial_selected_client_filter_narrows_rows_and_survives_reload`
  - `test_lifecycle_hardening_history_clear_all_search_and_polling`
- **3 Commerce failures** (of 19):
  - `tests/pim/test_sync_workspace_browser.py::test_sync_workspace_browser_tabs_launch_run_drawer_and_conflict_diff`
  - `tests/test_products_drawer_browser.py::test_pim_ui_dark_and_light_themes_browser`
  - `tests/test_product_statuses_browser.py::test_product_statuses_page_lists_and_creates_statuses_in_browser`
- Re-run command (`$WORK/bin/blood-browser` staged from `@context-dot-dev/blood-browser`):

  ```bash
  export BROWSER_CMD="$WORK/bin/blood-browser serve --cdp --host=127.0.0.1 --port={port} --no-first-page"
  bash scripts/browser-check/run.sh blood features
  bash scripts/browser-check/run.sh blood gvs
  bash scripts/browser-check/run.sh blood commerce
  bash scripts/browser-check/run.sh blood resources
  ```

- Note: Blood Browser 0.1.12 is pre-alpha and its TLS stack is not security-audited; keep real credentials out of it. On 5 heavy AG Grid tabs each tab spawns an isolated worker process (~80–135 MB), so total RAM approaches Chromium.

Of the 34 GridViewSpec failures of Moli, 30 are in `test_table_edit_commits_settle_once`: 9 with a date field, 21 that press `Enter` in another field.
The other four are `test_initial_selected_client_filter_narrows_rows_and_survives_reload` (does not end), `test_in_place_facets_keep_workspace_and_refresh_latest_table_state`,
`test_currency_cells_render_in_browser_with_raw_values`, and `test_simple_table_sort_in_browser`. The last two also fail on Chromium in the kit.

## The kit

The kit is in `scripts/browser-check/` and works for any browser with a DevTools server. It changes no project file.

| File | Purpose |
| --- | --- |
| `run.sh` | Runs one part: `features`, `gvs`, `commerce`, or `resources` |
| `browser_testing.py` | Replaces `tests/browser_testing.py` inside the box and serves the test pages over HTTP |
| `playwright-shim.cjs` | Makes `chromium.launch()` of Playwright start the tested browser |
| `commerce-tests.txt` | The Commerce tests that open a browser and pass on Chromium without network |
| `features.py`, `keys.py` | Print single browser features and the events of a typed value |
| `measure.py`, `measure.cjs` | Measure memory, processor time, and time to an AG Grid page |

Each run is in a `bwrap` box without network and without the home directory. Writes of the Commerce tests go to a layer that is dropped.
It reads the working copy of Commerce, uncommitted changes included. Run Chromium and the tested browser on the same state.
The kit needs `bwrap`, `node`, `/usr/bin/chromium`, the `.venv` of both projects, and Commerce at `../contextunity-ext-commerce`.

## Steps

1. Put the browser and Playwright in a work directory. Compare the checksum with the `digest` that the GitHub API gives for the release file.

   ```bash
   export WORK=/tmp/browser-check
   mkdir -p $WORK/bin
   curl -sS https://api.github.com/repos/lexmount/moli/releases/latest | jq -r '.assets[] | select(.name == "moli-x86_64-unknown-linux-gnu.tar.gz") | .browser_download_url, .digest'
   curl -sSL -o $WORK/moli.tar.gz <address>
   sha256sum $WORK/moli.tar.gz
   tar -xzf $WORK/moli.tar.gz -C $WORK
   cp $WORK/moli-*/moli $WORK/bin/moli
   npm install --prefix $WORK playwright@1.66.1
   mv $WORK/node_modules $WORK/bin/pw
   ```

2. Run the four parts on Moli.

   ```bash
   export BROWSER_CMD="$WORK/bin/moli serve --host 127.0.0.1 --port {port} --realtime --resource -t 120"
   bash scripts/browser-check/run.sh moli features
   bash scripts/browser-check/run.sh moli gvs
   bash scripts/browser-check/run.sh moli commerce
   bash scripts/browser-check/run.sh moli resources
   ```

   `keys.py` must print `i:change` directly after `i:keydown=Enter`. When it does not, stop: the result cannot improve.

3. Run the same parts on Chromium as the control, because the tests change with time.

   ```bash
   export BROWSER_CMD="/usr/bin/chromium --headless --no-sandbox --disable-gpu --disable-dev-shm-usage --no-first-run --user-data-dir=/tmp/profile{port} --remote-debugging-port={port} about:blank"
   ```

4. Compare the `results.txt` files in `$WORK/out/<name>/<part>/`. Look for lines that start with `UNFINISHED`: tests of that log are missing from the counts.

5. Add new Commerce browser tests to `commerce-tests.txt` when they pass on Chromium without network.

## Acceptance

Propose Moli for the tests only when all of these are true:

- Every GridViewSpec and Commerce test that passes on Chromium in the kit passes on Moli, in two runs.
- The whole suite does not take longer than on Chromium.
- `--realtime` is no longer marked experimental.

Even then, keep a Chromium run before a release: visitors use Chromium, not Moli.

When only the memory matters and the pages are simple, compare with Lightpanda first.
Its server command is `lightpanda serve --host 127.0.0.1 --port {port} --load-resources iframe --load-resources image --load-resources stylesheet --load-resources worker --load-resources media --http-timeout 0 --watchdog-ms 0`.

## Non-goals

- No second browser in the normal test run.
- No change of a test to suit another browser.
