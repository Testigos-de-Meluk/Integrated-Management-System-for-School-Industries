#!/bin/sh
# npm dependencies. High or critical fails in the frontend and in the browser tests. Newman (API tests)
# is only reported: see the written reason in security/README.md.
count() {
  # "high critical" of a folder, from its package-lock.json. Empty when npm could not answer.
  (cd "/repo/$1" && npm audit --package-lock-only --json 2>/dev/null) | node -e '
    const report = JSON.parse(require("fs").readFileSync(0, "utf8"));
    const found = report.metadata.vulnerabilities;
    console.log(`${found.high} high, ${found.critical} critical`);' 2>/dev/null
}

code=0
: > /reports/3-npm.md
for folder in frontend e2e; do
  found=$(count "$folder")
  if [ "$found" = "0 high, 0 critical" ]; then
    result="✅ $found"
  else
    # Also when npm did not answer: without an answer nothing was checked.
    result="❌ FAILED: ${found:-npm audit did not answer}"
    code=1
    (cd "/repo/$folder" && npm audit --package-lock-only --audit-level=high)
  fi
  echo "$folder: $result"
  printf -- '- **npm dependencies, `%s` (npm audit):** %s.\n' "$folder" "$result" >> /reports/3-npm.md
done
found=$(count api-tests/postman)
echo "api-tests/postman (report only): ${found:-npm audit did not answer}"
printf -- '- **npm dependencies, Newman (report only, written exception):** %s.\n' \
  "${found:-npm audit did not answer}" >> /reports/3-npm.md
exit $code
