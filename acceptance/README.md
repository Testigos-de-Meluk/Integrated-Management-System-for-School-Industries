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

About 20 minutes (the test of a backup in a temporary database takes the longest).
Arguments after `acceptance` go to pytest, for example one story:
`run --rm acceptance -k "2.27"` or one file: `run --rm acceptance tests/test_access.py`.

Reports in `acceptance/reports/` (not committed): `acceptance-junit.xml` and
`acceptance-cucumber.json` (the Cucumber format, readable by report viewers).

## Scope (December 2026)

**All 70 user stories** of Workshop 1 have their `.feature`: 361 scenarios, one per acceptance
criterion; 317 run automatically and 44 are `@manual`. The first delivery (19 stories: access and
security, the main business flow) was extended with the rest:

| Area | Stories | Test module |
|---|---|---|
| Access, sessions and accounts | US 1.1 to 1.6, 1.15 to 1.23 | `test_access.py`, `test_accounts.py` |
| Backups and restoration | US 1.7 to 1.14, 1.24 | `test_backups_monitoring.py`, `test_catalog_customers_backups.py` |
| Activity log, home, weekly report | US 1.25 to 1.27 | `test_backups_monitoring.py` |
| Catalog | US 2.1 to 2.6 | `test_catalog_customers_backups.py` |
| Portal, quotations and dispatch dates | US 2.7 to 2.13, 2.25 to 2.29 | `test_quotations_work_orders.py` |
| Customers and notes | US 2.14 to 2.24 | `test_customers_notes.py`, `test_catalog_customers_backups.py` |
| Export queue, Odoo file, work orders | US 2.30 to 2.40 | `test_quotations_work_orders.py` |
| AI and WhatsApp price history | US 2.41 to 2.43 | `test_price_history.py` |

What stays `@manual`, and why: what depends on the clock (15 minutes of inactivity, the 18:00 backup
and its retention over months, the Monday 07:00 email, an expired QR or test), on the AI (this
system never calls a real provider: free-text proposals, reading WhatsApp chats), on breaking the
server on purpose (a failed backup, email or restoration), on applying a real restoration (it
replaces the whole database), and the "no records yet" messages, which need an empty system (they
are covered by the frontend tests). People check them in the alpha session.

[`TRACEABILITY.md`](TRACEABILITY.md) is the traceability matrix: for every story, its feature, how
many criteria are automated or manual, and the backend and browser tests that also cover it
(regenerate it with `python acceptance/traceability.py` after changing a `.feature`).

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
  with random names; nothing is shared between scenarios, so they can run in any order. The one
  exception is US 2.43, which reviews the two samples of the chat created by `e2e/seed.py` (there
  is no AI to read a chat) and therefore runs in file order.
- Shared steps (people, data, messages) live in `conftest.py`; the steps of each area in its
  `tests/test_*.py`, which also lists the `.feature` files it runs.
