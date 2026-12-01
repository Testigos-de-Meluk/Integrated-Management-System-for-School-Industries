#!/bin/sh
# Schemathesis against the disposable backend. MAX_EXAMPLES = generated cases per operation:
# 10 on every push (short), 100 by hand before a delivery (long).
#
# Left out on purpose:
# - backups and restore: they create and replace whole databases;
# - logout: it would close the session of the run;
# - the two endpoints that need the AI provider, which is off here (they answer 503).
exec schemathesis run http://backend:8000/api/schema/?format=json \
  --url http://backend:8000 \
  --exclude-path-regex '^/api/backups/' \
  --exclude-path /api/auth/logout/ \
  --exclude-path /api/chatbot/proposal/ \
  --exclude-operation-id price_imports_upload \
  --checks not_a_server_error,status_code_conformance,content_type_conformance,response_schema_conformance,ignored_auth,session_stays_open \
  --max-examples "${MAX_EXAMPLES:-10}" \
  --workers 1 \
  --continue-on-failure \
  --generation-database none \
  --output-sanitize true \
  --report junit --report-junit-path /reports/schemathesis-junit.xml \
  --no-color
