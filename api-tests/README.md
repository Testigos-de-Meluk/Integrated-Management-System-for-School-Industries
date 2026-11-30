# API tests (phase 3 of the [test plan](../docs/testing/test-plan.md))

Two complementary tools test the **real** backend (API + PostgreSQL + Redis):

| Tool | What it does |
|---|---|
| **Postman / Newman** (`postman/`) | 57 requests by business flow: login with a real authenticator code, roles, products, customers, public quotation, review, work order, Odoo export, reconciliation; plus 400, 401, 403, 404 and 409 cases |
| **Schemathesis** (`schemathesis/`) | Generates thousands of valid and invalid requests from `/api/schema/` and checks: no server error, documented status, content type and body, protected endpoints reject requests without a valid token, and the run's own session stays open |

They run in `docker-compose.api-tests.yml`: a separate project with its own in-memory database, no
published ports, no AI provider and no emails. **It never reads `.env` or touches the development
database.** Accounts are synthetic, with random passwords created on every run
(`seed.py`); the 6-digit codes are computed from the secret the API returns when the
authenticator is linked, so nothing secret is stored here.

## Run

Always start from an empty environment (each account links its authenticator only once):

```powershell
docker compose -f docker-compose.api-tests.yml down -v
```

```powershell
docker compose -f docker-compose.api-tests.yml run --build --rm newman
```

```powershell
docker compose -f docker-compose.api-tests.yml run --build --rm schemathesis
```

The long Schemathesis run (before a delivery) uses `$env:MAX_EXAMPLES = "100"` first, or in GitHub:
Actions → CI → Run workflow → 100. Reports: `api-tests/reports/*.xml` (not in git). Clean up
with the first command.

## Not covered by Schemathesis, on purpose

Backups and restore (they create and replace whole databases), logout (it would close the run's
session) and the two endpoints that need the AI (off here). It also never changes its own account.
All of them are tested by pytest.

## Edit the collection

In Postman: Import → `postman/IMSI.postman_collection.json`, edit, and export it again (Collection
v2.1) over the same file. The folders depend on each other: run them in order and on an empty
database. Newman (here and in CI) is the official way to run it, because the disposable environment
publishes no port. To explore every endpoint of the development API, import
`http://localhost:8000/api/schema/` as a separate collection.
