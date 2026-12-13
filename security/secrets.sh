#!/bin/sh
# gitleaks over the whole history of every branch. Any real key fails. The values are always hidden.
#
# --diff-merges=first-parent: by default gitleaks skips merge commits, and a key added while solving
# a merge conflict was not found (checked with a throwaway repository).
cd /repo || exit 1
if [ "$(git rev-parse --is-shallow-repository)" != "false" ]; then
  echo "The history is incomplete (shallow clone): the scan would prove nothing."
  exit 1
fi
gitleaks git . --log-opts="--all --diff-merges=first-parent" --redact=100 --verbose \
  --no-banner --no-color > /tmp/gitleaks.log 2>&1
code=$?
cat /tmp/gitleaks.log
scanned=$(grep -oE '[0-9]+ commits scanned' /tmp/gitleaks.log)
if [ -z "$scanned" ] || [ "$scanned" = "0 commits scanned" ]; then
  echo "gitleaks did not scan any commit."
  code=1
fi
[ $code -eq 0 ] && result="✅ no keys found" || result="❌ FAILED, see the job log (a real key must be rotated at once)"
printf -- '- **Secrets (gitleaks, all branches and merges):** %s; %s.\n' \
  "$result" "${scanned:-no commits scanned}" > /reports/1-secrets.md
exit $code
