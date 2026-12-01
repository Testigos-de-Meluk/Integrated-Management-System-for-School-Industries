#!/bin/sh
# Python code (Bandit: medium or high severity fails) and backend dependencies (pip-audit: any known
# vulnerability fails). An accepted Bandit finding is marked "# nosec <rule>" next to its reason.
cd /repo || exit 1
pip install -q --root-user-action=ignore --disable-pip-version-check -r security/requirements.txt || exit 1

bandit -q -ll -r backend/modules backend/config backend/manage.py backend/gunicorn.conf.py \
  .github/scripts api-tests/seed.py api-tests/schemathesis e2e/seed.py load security
bandit_code=$?

# The same versions that the backend image installs today (runtime and test tools).
pip-audit -r backend/requirements/dev.txt --progress-spinner off
audit_code=$?

mark() { [ "$1" -eq 0 ] && echo "✅ no findings" || echo "❌ FAILED, see the job log"; }
{
  printf -- '- **Python code (Bandit, medium or high):** %s.\n' "$(mark $bandit_code)"
  printf -- '- **Backend dependencies (pip-audit, any):** %s.\n' "$(mark $audit_code)"
} > /reports/2-python.md
[ $bandit_code -eq 0 ] && [ $audit_code -eq 0 ]
