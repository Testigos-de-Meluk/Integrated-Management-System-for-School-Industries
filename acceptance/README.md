# Acceptance tests (phase 6)

The acceptance criteria of the user stories (Workshop 1, Analysis, with the corrections) written as
**Gherkin scenarios** and run by **pytest-bdd** in a **real browser** (Playwright for Python), on the
same disposable system as the browser tests (`docker-compose.e2e.yml`). They check the system the way
the company will use it: through the screens, with the real two-step login.

The `.feature` files are the living documentation of what IMSI must do: one file per user story, one
scenario per criterion, numbered like the criterion (`Scenario: 2.27.3 …`).

## Run

Always start from a clean system (the preparation account links its authenticator only once):

```bash
docker compose -f docker-compose.e2e.yml -f docker-compose.acceptance.yml --profile acceptance --profile tests down -v
docker compose -f docker-compose.e2e.yml -f docker-compose.acceptance.yml --profile acceptance build
docker compose -f docker-compose.e2e.yml -f docker-compose.acceptance.yml run --rm acceptance
```

About 3 minutes. Arguments after `acceptance` go to pytest, for example one story:
`run --rm acceptance -k "2.27"` or one file: `run --rm acceptance tests/test_access.py`.

Reports in `acceptance/reports/` (not committed): `acceptance-junit.xml` and
`acceptance-cucumber.json` (the Cucumber format, readable by report viewers).

## Scope (first delivery, December 2026)

19 user stories and 117 scenarios (115 automated, 2 `@manual`), the main business flow and the
security controls, chosen with the team:

| Area | Stories |
|---|---|
| Access and security | US 1.1, 1.3, 1.4, 1.22, 1.23 |
| Backups | US 1.24 |
| Catalog and customers | US 2.3, 2.5, 2.16, 2.18 |
| Quotations | US 2.7, 2.27, 2.28, 2.29 |
| Work orders and Odoo | US 2.30, 2.34, 2.37, 2.39, 2.40 |

The other stories are covered today by the backend, API and browser tests; they are added here in
later deliveries (one `.feature` per story).

## Writing guide

- **One feature per user story**, named `US_<id>_<short name>.feature`, starting with the story
  ("As a … I want … so that …"). **One scenario per criterion**, starting with its number.
- **Business language only:** who does what and what they see ("the Operador is signed in", "they
  annul it with the reason …"). No selectors, URLs of the API or technical steps in the `.feature`.
- **English** for the scenarios (team decision); the texts the person sees stay in Spanish, between
  quotes, exactly as on screen ("No tiene permisos para realizar esta acción").
- **The browser decides.** The API (`support.py`) is used only to prepare data, to sign in a second
  person, or for what the screen cannot show: an operation refused to a role (the button is not even
  shown, so the server's answer is checked) and the entries of the activity log.
- **@manual** marks a criterion that cannot be automated (waiting 15 real minutes, checking Odoo):
  it stays in the file, is skipped here, and is checked by people in the alpha/beta sessions.
- **Synthetic data only** (NFR-05-02): every person, product and customer is created by the test
  with random names; nothing is shared between scenarios, so they can run in any order.
- Shared steps (people, data, messages) live in `conftest.py`; the steps of each area in its
  `tests/test_*.py`, which also lists the `.feature` files it runs.
