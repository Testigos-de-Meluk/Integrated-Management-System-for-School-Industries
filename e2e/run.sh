#!/bin/sh
# Type check + Playwright (the arguments go to Playwright, e.g. --project=chromium). The secrets of
# the run are then removed from the reports, also when a test fails.
npx tsc --noEmit || exit 1
npx playwright test "$@"
code=$?
node redact.mjs || exit 1
exit $code
