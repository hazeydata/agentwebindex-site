#!/bin/bash
set -e
cd "$(dirname "$0")"
nice -n 19 python3 build.py
nice -n 19 node tests/app_smoke.js
nice -n 19 python3 -m tests.run_dist
nice -n 19 python3 -m tests.test_dist
# AWI-SITE-PROVIDER-PAGES-001: provider and week pages (recomputed from data; two-build determinism, R3 mutant, base-commit diff)
nice -n 19 python3 -m tests.test_pages
# AWI-W50-BASE-RUN-001: held-provider strip (exact name, print always, others untouched)
nice -n 19 python3 -m tests.test_sync_data
# deploy smoke logic (scripts/deploy/smoke.py): SPA-fallback false positive, worker never served as JS, API routes not HTML
nice -n 19 python3 -m unittest -q tests.test_deploy_smoke tests.test_refresh_dist_guards
# AWI-W45-PUBLISH-001: every week-45 cell on / traced back to content/w45-tables-regrade.json (exit 1 on any untraced or wrong cell)
nice -n 19 python3 tools/trace_w45.py
# AWI-W49-PUBLISH-001: every number in the built #latest-week matches the staged regrade; no 69/120, Tavily 87 or Exa 59 in dist
nice -n 19 python3 tools/check_w49_numbers.py
# signup (AWI-SIGNUP-FORM-001): endpoint/retry/export on mocks, SQL vs SQLite, secret scan, mutants on save-order + fallback
nice -n 19 node --test 'tests/signup/*.test.mjs'
nice -n 19 python3 tests/signup/sql_check.py
nice -n 19 bash tests/signup/secret_scan.sh
nice -n 19 python3 tests/signup/mutants.py
# headless Chrome: chart variants, stacking, 390px readability (prints SKIP when Chrome is missing)
if command -v google-chrome >/dev/null 2>&1; then
  nice -n 19 python3 -m tests.browser_check
else
  echo "browser_check: SKIP (google-chrome not found)"
fi
# SHIP gates (tests/test_ship.py) are run separately: python3 -m tests.test_ship
