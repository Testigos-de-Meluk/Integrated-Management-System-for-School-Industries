# Browser tests (phase 4a of the [test plan](../docs/testing/test-plan.md))

Playwright uses the **whole** system as a person would: the built SPA behind nginx, the API, the
Celery worker, PostgreSQL, Redis and Mailpit (to check that the emails arrive).

| File in `tests/` | What it checks |
|---|---|
| `access.spec.ts` | First access linking the authenticator, next access with a code, reload, logout, wrong password, one session per user |
| `business.spec.ts` | Public quotation → review and approval → work order → Odoo file → reconciliation, with three people, the emails and the downloaded files |
| `administration.spec.ts` | What the Operador can see and open; creating an account, a product and a customer; activity log; backup, verification and download |
| `accessibility.spec.ts` | axe, WCAG 2.1 A and AA, in 31 views (public pages, login steps, main screens, dialogs). Critical and serious problems fail |
| `security.spec.ts` | Security headers; the Content-Security-Policy blocks an injected script and no screen breaks it; saved HTML is shown as text |
| `keyboard.spec.ts` | Contrast of the focus border; requesting and approving a quotation with the keyboard only; Esc closes the dialog and returns the focus |
| `layout.spec.ts` | NFR-03-01 in 17 screens with long texts, at 1366 × 768 and 1920 × 1080, plus resizing three of them without reloading. A first test proves that the check finds each kind of problem |

`docker-compose.e2e.yml` is a separate project with the database in memory (backups in a volume that `down -v` removes) and no published ports. **It never
reads `.env` or touches the development database.** The AI is off. Accounts are synthetic with
random passwords, and the login is the real one: the 6-digit codes are computed from the key that
the first access shows.

## Run

The first time it downloads the Playwright image (about 3.7 GB, with the three browsers). Always start
from an empty environment:

```powershell
docker compose -f docker-compose.e2e.yml --profile tests down -v
```

```powershell
docker compose -f docker-compose.e2e.yml --profile tests build
```

Chromium only, as on every push (about 1 minute):

```powershell
docker compose -f docker-compose.e2e.yml run --rm playwright --project=chromium
```

Chromium, Firefox and WebKit, the manual run (about 3 minutes; clean up with the first command before it):

```powershell
docker compose -f docker-compose.e2e.yml run --rm playwright
```

In GitHub: Actions → CI → Run workflow → browsers `all` (the button appears when the workflow is on the
default branch). **WebKit is Safari's engine running on Linux, not Safari on a Mac**: the company uses a
Mac, so a short manual check on it is part of the acceptance phase.

## Reports and secrets

`reports/` (not in git) has the JUnit file, the accessibility results and, for Chromium, screenshots of
the screens at both sizes. The repository is public, so:

- traces, videos and Playwright's HTML report are off: they can store passwords, codes or tokens;
- the tests record every secret they use and `redact.mjs` removes them (and any JWT) from the text reports;
- screenshots are only taken in `layout.spec.ts`, of screens without passwords, codes or keys. **Never
  add one of the login or of a password form**: images are not redacted.

To debug a failure on your computer, add `-e E2E_DEBUG=1` after `run --rm`: it saves a screenshot and a
description of the page in `reports/debug/`. They can show secrets: never publish that folder.

## Adding tests

- Create the data with the helpers of `support.ts` (unique names: all the tests share one database) and
  do not expect a given record on the first page of a list.
- One account per test: IMSI allows a single session per user.
- Pass any new secret through `secret()`.
- Use the same version of `@playwright/test`, `playwright-core` and the image in `Dockerfile`.
