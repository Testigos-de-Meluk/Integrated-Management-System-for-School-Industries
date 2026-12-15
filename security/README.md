# Security checks (phase 4b of the [test plan](../docs/testing/test-plan.md))

| Check | Tool | It fails with |
|---|---|---|
| Secrets in the whole history: every branch, **merges included** (`secrets.sh`) | gitleaks 8.30.1 | Any real key, or an incomplete history |
| Python code: backend, CI scripts and test tools (`python.sh`) | Bandit 1.9.4 | Medium or high severity |
| Backend dependencies, runtime and test (`python.sh`) | pip-audit 2.10.1 | Any known vulnerability |
| npm dependencies of `frontend/` and `e2e/` (`npm.sh`) | npm audit | High or critical, or npm does not answer |
| The running system, signed in (`zap/scan.py`) | OWASP ZAP 2.17.0 | See below |

**If gitleaks finds a real key, rotate it at once.** The repository is public: deleting the commit is not
enough. gitleaks always hides the values.

## Run

Everything uses two Compose files: the disposable system of the browser tests and this one.

```powershell
docker compose -f docker-compose.e2e.yml -f docker-compose.security.yml run --rm --no-deps secrets
```

```powershell
docker compose -f docker-compose.e2e.yml -f docker-compose.security.yml run --rm --no-deps python
```

```powershell
docker compose -f docker-compose.e2e.yml -f docker-compose.security.yml run --rm --no-deps npm
```

ZAP needs an empty system each time. The first time it downloads its image (about 3.8 GB):

```powershell
docker compose -f docker-compose.e2e.yml -f docker-compose.security.yml --profile tests down -v
```

```powershell
docker compose -f docker-compose.e2e.yml -f docker-compose.security.yml build seed web
```

```powershell
docker compose -f docker-compose.e2e.yml -f docker-compose.security.yml run --rm zap passive
```

Use `zap active` instead of `zap passive` for the active scan (8 to 11 minutes on the team's computer),
for example before a delivery. Run it alone: it uses the whole computer. In GitHub: Actions → CI → Run workflow
→ zap `active` (the button appears when the workflow is on the default branch).

## OWASP ZAP

- **Passive** (every push): looks at the answers of one valid request per operation, some pages and what its
  spider finds. **Active** (by hand): also simulates attacks.
- **NEVER point it at another system**, not even IMSI in production. Attacking a system without
  permission is a crime, and the active scan creates and changes data. `scan.py` only knows
  `http://localhost:8080` inside its own disposable environment, which never reads `.env`.
- It signs in with the real two-step login of a synthetic account.
- **It fails** with a high-risk alert that is not in `zap/exceptions.json`, any 5xx answer, a closed session,
  fewer than 55 protected operations answering correctly, or an active scan that does not finish. The last
  four exist because such a scan looks green without having tested much (all of them but the last really
  happened, or nearly did, while preparing this phase or phase 3).
- **Excluded:** logout (it would close the session), backups and restore (they create or replace databases),
  the AI proposal and the WhatsApp upload (they need the AI, off here). pytest covers them.
- `SITE`, the data and the valid examples are in `scan.py`. When the API changes, it fails if an
  example no longer matches the schema. The summary lists the operations that were not reached. Use
  only ASCII text in the examples: ZAP sends other characters with the wrong encoding (400).
- Only summaries are published, without requests, answers or evidence.

## Exceptions

Every exception needs its reason, and covers as little as possible.

| Where | Finding | Reason |
|---|---|---|
| `zap/exceptions.json` | SQL injection (40018), only in the seven filters of `GET /api/audit-log/export/` | False positive: ZAP compares two answers, and that Excel file changes every time because each export is recorded in the log (the reported filter changes from one scan to another). The filters use parameterized queries; `backend/tests/test_sql_injection.py` attacks all seven and fails if a new one is not tested |
| `.gitleaksignore` (repository root), by fingerprint | gitleaks `generic-api-key` in commit `9506c31`, `backend/tests/authentication/test_api.py` | False positive: a random synthetic TOTP secret written literally in a test, never a real account. The test now generates its keys at run time; the fingerprint covers only that public commit |
| `# nosec` next to the code | Bandit B310 and B314 in the test tools | Constant addresses of the disposable environments; XML reports written by our own tools. IMSI's own code has none |
| `npm.sh` (report only) | Newman: 12 high and 1 critical on 2026-11-30, without a fixed version (npm only offers going back to Newman 4) | It is not installed with IMSI. It only runs our own collection, against a disposable system with synthetic data. Review it when Newman publishes a new version |

## Known findings below the failing level

- **`/api/docs/`** (medium and low: no CSP, scripts from another server). It is a development tool;
  `config.settings.prod` removes it (and Caddy answers 404), checked on the server in December 2026.
- **HTTP Only Site** (medium): there is no certificate here. HTTPS and HSTS (NFR-01-01) were checked on the
  deployed system (December 2026): valid Let's Encrypt certificate, HTTP → HTTPS 308 and
  `Strict-Transport-Security` on every answer (`docs/deployment-oracle.md`). ZAP is never pointed at it.
- **"XSS weakness" in JSON answers** (low): the API returns the text as it was saved. React shows it as text;
  `e2e/tests/security.spec.ts` proves it, and the CSP would block it anyway.
- **Filters in the URL** (informational): the administrators' filters (for example, the user) travel in the URL.

gitleaks reads text, not binary files such as PDF, Excel or images. No tool replaces a manual review.
