# IMSI test plan

How IMSI is tested, level by level, and where the results of each level are recorded. The levels
follow the course material *Testing Engineering* (Software Engineering II, UNAL): base code quality,
static analysis, unit, integration, API, system (functional, non-functional, regression), stress and
acceptance testing. Keep this file up to date: when a level gets new tests or a new tool, update its
section, the status table and the results log in the same commit.

## 1. Scope and quality goals

| Quality attribute | Requirement | Measured by |
|---|---|---|
| Functionality | Functional requirements and user stories (Workshop 1) | Unit, integration, API, system and acceptance tests |
| Reliability | NFR-05-02: 100 % of the tests pass on every integration | CI (GitHub Actions) on every push |
| Maintainability | NFR-05-01 (patterns), hexagonal architecture | Static analysis, import-linter contracts, coverage gate |
| Performance and scalability | NFR-02-01 (95 % ≤ 2 s with 20 users), NFR-02-02 (50 assistant users), NFR-07-01 (1,000 sessions) and NFR-07-02 (millions of rows) | Load, stress and volume tests (phase 5) |
| Usability | NFR-03-01 (from 1366 × 768), NFR-03-02 (2 users per role, < 5 min) | System tests (phase 4) and acceptance (phase 6) |
| Security | Security audit 2026-11-26 (ISO 27001 spirit: risk assessment, controls) | Static security analysis and DAST (phase 4) |

Test data is always synthetic (NFR-05-02). Tests never call a real AI provider (`LLM_API_KEY=""`)
and never use the company's real chats or workset.

## 2. Levels, techniques and tools

| Level (course material) | What it checks in IMSI | Tool | Status |
|---|---|---|---|
| Base code quality & good practices | Conventional commits, one branch per release, code reviews, documentation (CLAUDE.md, READMEs) | Git/GitHub, security audit review | In place |
| Static analysis | Python lint + format, hexagonal architecture rules, migrations in sync; TypeScript lint + type check | ruff, import-linter, `makemigrations --check`, ESLint, `tsc` | **Phase 1 — done (CI)** |
| Unit | Backend: domain rules without a database, use cases with in-memory fakes. Frontend: HTTP client, session, formats, validation rules | pytest; Vitest | **Done** (frontend: phase 2) |
| Component (frontend) | Screens and shared components as the user uses them (labels, roles, messages), with the API mocked by MSW | Vitest + React Testing Library + MSW | **Phase 2 — done** |
| Integration (bottom-up) | Adapters with the real PostgreSQL, Redis, pg_dump, xdelta3; modules through their inbound ports | pytest + pytest-django | Backend done |
| API | Every endpoint with real sessions: status codes, permissions, error body, pagination | pytest (DRF client); Postman/Newman; Schemathesis | **Phase 3 — done** (functional, regression; response time only as a warning) |
| System — functional | Whole flows in the browser (access, quote → review → O.T. → export → reconcile, permissions, administration, backups) | Playwright | **Phase 4a — done** |
| System — accessibility and screens | WCAG 2.1 AA, keyboard, 1366 × 768 and 1920 × 1080 (NFR-03-01) | axe, Playwright | **Phase 4a — done** |
| System — security | SAST, dependencies, secrets, DAST; HTTPS and HSTS on the deployed system | Bandit, pip-audit, npm audit, gitleaks, OWASP ZAP; curl on the server | **Phase 4b — done**; HTTPS/HSTS checked on the deployment (December 2026) |
| System — regression | The whole automated suite on every change | GitHub Actions | **Phase 1 — done** |
| Stress (load, performance, scalability, volume) | NFR-02-01, NFR-02-02, NFR-07-01 and NFR-07-02; the breaking point, the recovery and that no data is lost | Locust, Playwright | **Phase 5 — done** (on a laptop, as an estimate; repeated on the real server) |
| Acceptance (user, alpha, beta) | User story criteria from the user's point of view; usability with the company | pytest-bdd (Gherkin) + Playwright, then sessions with the company | Phase 6 — **in progress**, see section 7 |

### Integration strategy: bottom-up

The hexagonal architecture makes bottom-up integration natural: each module is tested from the inside
out, and each layer is integrated only after the layer below passed.

1. **Domain** (pure Python, no database): `tests/<module>/test_domain.py`.
2. **Use cases** with in-memory fakes of the outbound ports: `test_service.py`, `fakes.py`,
   `tests/shared_fakes.py`.
3. **Adapters** with the real infrastructure: repositories on PostgreSQL, backup tools, Celery tasks
   (eager), emails to the test outbox.
4. **REST API** with real sessions (`logged_in_client(RoleType.X)` in `tests/conftest.py`), which
   also exercises the modules talking to each other through their inbound ports.

### Backend suite today (15 December 2026)

| Kind | Tests | Files |
|---|---:|---|
| Unit — domain (no database) | 115 | `test_domain.py`, `test_review_domain.py`, `test_chat.py`, `test_dispatch_estimator.py`, `test_business_days.py`, `test_document_numbers.py`, … |
| Unit — use cases with fakes | 102 | `test_service.py`, `test_review_service.py`, `test_ai.py`, `test_design_patterns.py` (Singleton with 32 threads, Observer and Factory Method; one of its 24 tests uses the database) |
| Integration and API (PostgreSQL, real tools) | 287 | `test_sql_injection.py` (92, every filter), `test_api.py` of each module, `test_api_contract.py`, `test_llm_security.py`, `test_restore.py`, `test_volume.py`, `test_export.py`, `test_queue.py`, `test_spreadsheet_security.py`, `test_audit_log.py`, `test_connection_pool.py`, `test_refused_requests.py`, `test_seed_demo.py`, … |
| **Total** | **504** | Coverage **95 %** (line + branch: 9,993 statements, 1,138 branches) |

### Frontend suite (phase 2, 29 November 2026; Carlos Cuervo; numbers of 16 December 2026)

Vitest 5 + React Testing Library + MSW 3 (`frontend/src/**/*.test.ts(x)`, helpers in
`frontend/src/test/`: `renderPage`, `signIn` with synthetic users, `page()` envelope; any request
without an MSW handler fails the test, so nothing reaches a real server).

| Area | Tests | What they check |
|---|---:|---|
| HTTP client and session (`http.ts`, `session.ts`) | 19 | Bearer token, one shared refresh on 401, `REFRESH_CONFLICT` retry, a 429 is never a logout, page-load countdown and give-up, error bodies, file downloads, token only in memory |
| Guards, shortcuts and shared components | 37 | `RequireAuth`, `RequirePermission`, `SessionBootstrap`, dialogs, feedback (`Alert`, `Badge`, toasts), `Menu` ⋮, `SuggestInput`, `ProductPicker`/`SearchPicker`, keyboard shortcuts, business-day warning |
| Formats and validation rules | 27 | COP, ranges, dates in Bogotá, "Atrasada N días", password policy (same as the backend), server field errors, activity log texts |
| Screens | 50 | Login with TOTP (auto-send at the sixth digit, enrollment, expired QR, lockout); `/cotizar`; home per role and weekly report; quotation review (approve only with every price, modify, reject, choose a customer while typing, read-only); work orders (generate, edit, annul, reconcile); Odoo export; customers; users and products |
| **Total** | **133** | Coverage **87.1 % of lines** of the gated scope (gate 70 %); branches 85.2 % |

Coverage scope (team decision, option A): `src/shared/**`, `src/app/guards.tsx`,
`src/features/**/api.ts`, `src/features/**/format.ts` and the password rules. Screens are measured
by their component tests and, end to end, by Playwright (phase 4). Not covered yet by component
tests: backups, WhatsApp price history and activity log screens (their `api.ts` are at 0 %).

### API suite (phase 3, 29 November 2026; Andrés Franco)

Files and instructions: [`api-tests/README.md`](../../api-tests/README.md). Both tools call the **real**
backend in the disposable environment of `docker-compose.api-tests.yml` (own in-memory database, no
`.env`, no published ports, no AI, no emails; synthetic accounts with random passwords per run).

| Tool | Scope | What it checks |
|---|---|---|
| Postman / Newman | 57 requests, 176 checks, 8 folders in order | Login with a real authenticator code (first access, logout, second login), roles, products, customers, public quotation, review, work order, Odoo export, reconciliation, traceability; 400, 401, 403, 404 and 409 cases; standard error body and no 5xx on every request |
| Schemathesis | 72 of the 84 operations of `/api/schema/`, reads and writes; about 4,200 cases in the short run | No server error; documented status, content type and body; protected operations reject requests without a valid token |

- **Short run on every push** (10 cases per operation) and **long run by hand** before a delivery (100:
  Actions → CI → Run workflow).
- **Left out of Schemathesis:** backups and restore (they create and replace whole databases), logout (it
  would close the session of the run) and the two operations that need the AI provider (off here).
  pytest covers them.
- **A green result must mean something.** In one run Schemathesis changed the password of its own account;
  IMSI correctly closed its session and the rest of the run only got 401, yet everything looked
  green. Now the tool never changes its own account, and the `session_stays_open` check fails
  the run if its session is closed.
- **Known limit:** Schemathesis warns that some operations mostly get 404 or 400, because generated ids
  and data rarely match existing records. It is strong on invalid input; Newman and pytest
  cover the successful paths.
- **Response time:** a Newman request over 2 s is listed as a warning and never fails CI (the speed of
  the runners varies). This does not prove NFR-02-01 (20 concurrent users): that is phase 5.
- Rate limits and the 5-minute access token are relaxed only in this environment; pytest tests the real ones.

### Browser suite (phase 4a, 29 November 2026; Juan Sebastián Gil)

Files and instructions: [`e2e/README.md`](../../e2e/README.md). 21 tests (17 in phase 4a, 4 more in phase 4b) use the **whole** system (built SPA,
nginx, API, worker, database and email) in the disposable environment of `docker-compose.e2e.yml`,
with the real login and synthetic data.

| Area | Tests | What they check |
|---|---:|---|
| Functional flows | 7 | Access (first and second login, reload, logout, wrong password, one session per user); the whole business flow with three people, its emails and files; the Operador's permissions; accounts, product, customer and activity log; backup, verification and download |
| Accessibility | 2 | axe with WCAG 2.1 A and AA in 31 views. Critical and serious problems fail; the others are only reported (today there are none of any level) |
| Keyboard | 3 | Requesting and approving a quotation with the keyboard only; contrast of the focus border (at least 3:1, also with an error); Esc and the return of the focus. In the approval, the date is set directly after reaching its field, because typing it depends on the browser |
| Screens (NFR-03-01) | 6 | 17 screens with long texts at both sizes: no horizontal scrolling, nothing cut off, controls inside the screen and their box. Public pages, resizing without reloading (3 screens), long dialogs, and one test that proves the check finds each kind of problem |
| Security (phase 4b) | 3 | Security headers; the Content-Security-Policy blocks an injected script and no screen breaks it; saved HTML is shown as text |

- **Browsers:** Chromium (Chrome and Edge) on every push; also Firefox and WebKit by hand. The company uses
  a Mac, so WebKit (Safari's engine) is included. **It runs on Linux and is not Safari itself:** a
  short check on the real Mac is part of phase 6.
- **Real sizes:** a 1366 × 768 screen leaves the page 1349 × 633 px (scroll bar, taskbar and browser
  bars), so that is the tested size. The same is done for 1920 × 1080.
- **No retries:** a test that only passes the second time hides a problem.
- **Public reports:** no traces, videos or HTML report; `redact.mjs` removes the secrets of the run from the
  text reports. Checked with a test that failed on purpose showing a password, an authenticator key, a code and
  two tokens: none was left.
- **Left out:** restore (it replaces the database; tested by hand in step 6b), the AI (off) and the HTTPS and
  HSTS checks (NFR-01-01), which need the deployment. axe finds only part of the accessibility problems.
- **Focus border:** it was light gray, below the 3:1 of WCAG 1.4.11 (axe does not measure it). The team
  decided to make it darker (30 November 2026), and `keyboard.spec.ts` measures it.
- **One unexplained failure:** a download in WebKit did not start once, while the ZAP active scan was using the
  computer. It passed every time afterwards (10 of 10 in the same test, 5 of them with the processor
  overloaded on purpose, and 36 more in other trials), so its cause is unknown. Downloads must be tried
  in Safari on the company's Mac (phase 6).

### Security (phase 4b, 30 November 2026; Cristofer Ordoñez)

Files, instructions, limits and every exception: [`security/README.md`](../../security/README.md).

| Check | Tool | Result on 30 November 2026 |
|---|---|---|
| Secrets in the whole history, all branches and merges | gitleaks | No keys. Of 112 commits, the 92 that add text are covered (gitleaks counts 93); the others only have binary files, deletions or renames |
| Python code | Bandit | Nothing of medium or high severity; IMSI's own code has no exceptions |
| Backend dependencies | pip-audit | No known vulnerabilities, without exceptions |
| npm dependencies | npm audit | Frontend and browser tests: none. Newman (not installed with IMSI): 12 high and 1 critical without a fixed version; only reported, with its written reason |
| Running system, passive (every push) | OWASP ZAP | No high alerts; 59 of 59 protected operations reached |
| Running system, active (by hand) | OWASP ZAP | 44,301 requests, no 5xx, 59 of 59 operations. One high alert: a tested false positive |

- **A green result must mean something.** These checks were green, or could have been, without proving it:
  - gitleaks skips merges by default: a made-up key added only in a merge was **not** found until
    `--diff-merges=first-parent` was added. A shallow clone also fails now.
  - The first ZAP scan only reached 37 of 59 protected operations: it sent invalid data and got 400. Now it has
    real ids and valid examples (59 of 59) and fails below 55.
  - In the first active scan, 8,398 of 42,630 answers were 500 (no database connections left). That hid the
    result and caused 89 of its 90 SQL injection alerts. Now any 5xx fails.
- **Every check was seen failing:** incomplete history, unsafe code, old Django, old lodash, npm without an
  answer, and ZAP with a page that was vulnerable on purpose (it found its XSS and nothing in the safe one).
- **Not covered:** HTTPS and HSTS (deployment), binary files (gitleaks), and what ZAP excludes: logout, backups
  and restore, and the two operations that need the AI. No tool replaces a manual review: the formulas
  and the invisible characters in the Excel files were found by hand.

### Load, stress and volume (phase 5, 30 November 2026; Cristofer Ordoñez)

Files, instructions, **every result**, decisions and limits: [`load/README.md`](../../load/README.md).
Locust simulates employees and requesters with the real login, against IMSI with Gunicorn limited to the size of
two servers (2 CPU and 4 GB; 1 CPU and 1 GB). At the same time, Playwright measures the screens until their
data is visible.

| Requirement | Result (estimate: team laptop, simulated AI of 2 s) |
|---|---|
| NFR-02-01, 20 users | Met on both sizes. Also with **millions of rows** on the reference one (97.81 % of all the actions), but three slow actions alone are below 95 % just after starting |
| NFR-02-02, 50 assistant users | PDFs: met. AI: IMSI adds about 20 ms, but the real provider is **not measured yet** |
| NFR-07-01, 1,000 sessions | 1,020 people without errors, at a rate of 533,000 quotations a day, on the reference server (with few rows) |
| NFR-07-02, millions of rows | Every query: 95 % under 1.4 s for one person. With 20 people, see the first row. The quotation searches are the slowest |
| NFR-04-02, no lost data | Nothing lost or duplicated, also after the stress. A transaction error was found and fixed (see section 5) |
| NFR-05-01, Singleton | Connection pool: 600 people within 2 s in the stress test, and 150 without it |

- **On every push:** 1 minute with 25 people. It fails with errors, lost data or too little activity. Times are only
  reported, because the runner is shared. The long runs are done by hand before a delivery.
- **A green result must mean something.** These were wrong in the tests themselves and were fixed:
  - the recovery after the stress counted the AI answers, which always take 2 s, so a good run failed;
  - an expected 409 (another employee was first) counted as an error;
  - the first generated data was too regular (some customers never had orders), so some searches found nothing;
  - Compose ran the data preparation again during the measurement.
- **Checks seen failing:** the screens with a slower API, the connection pool with Django's own backend, the text
  index on another column, and the two refused requests before the fix.

## 3. Entry and exit criteria

- **Entry:** the change builds, migrations are created, the developer ran the module's tests.
- **Exit (gate of every push, enforced by CI):**
  - ruff lint and format, import-linter (4 contracts), no missing migrations;
  - 100 % of the backend tests pass (NFR-05-02);
  - backend **coverage ≥ 90 %, line + branch** (`fail_under` in `backend/pyproject.toml`). This is
    a team decision (November 2026): NFR-05-02 asks for 70 %; the higher gate keeps today's level
    (95 %) from eroding. It is not a correction to the documents, since the requirement is met;
  - frontend: ESLint with zero warnings, 100 % of the Vitest tests pass, **coverage ≥ 70 % of lines**
    of the gated scope (`thresholds` in `frontend/vitest.config.ts`; team decision, phase 2),
    TypeScript type check and production build;
  - API: every Newman check and every Schemathesis check passes (short run);
  - security: the limits of each tool in `security/README.md`; every exception has a written reason.
  - load: 25 people for 1 minute without errors or lost data (times are only reported);
  - browser: the 21 tests pass in Chromium, without retries, and axe finds no critical or serious problem.

## 4. Continuous integration

Workflow `.github/workflows/ci.yml`, on every push to any branch, on pull requests and by hand:

| Job | Steps |
|---|---|
| Backend | PostgreSQL 16 + Redis services → pg_dump 16 and xdelta3 → ruff lint → ruff format → import-linter → migrations check → pytest with coverage → summary → artifact |
| Frontend | Node 22 → `npm ci` → ESLint → Vitest with coverage → type check + build → summary → artifact |
| API | Build the images → disposable backend → Newman → Schemathesis → summary (with slow requests) → artifact. A separate job because it needs the whole backend running |
| Browser | Build the images → disposable whole system → Playwright (Chromium) → remove secrets from the reports → summary → artifact |
| Load | Build the images → disposable system with Gunicorn → Locust for 1 minute → check of the saved data → summary → artifact. A separate job so the others do not use its CPU |
| Security | Whole Git history → gitleaks → Bandit and pip-audit → npm audit → disposable whole system → ZAP (passive) → summary → artifact. Every check runs although another one fails |

Run the same checks locally before pushing:

```powershell
docker compose exec backend sh -c "ruff check . && ruff format --check . && lint-imports && pytest --cov"
```

```powershell
cd frontend; npm run lint; npm run test:coverage; npm run build
```

## 5. How results are recorded

| Level | Evidence | Where |
|---|---|---|
| Static analysis | Annotations on the changed lines, job log | GitHub Actions run |
| Unit / integration / API (backend) | Totals, failed tests, coverage table | Job summary of each run |
| Same | `junit.xml`, `coverage.xml`, HTML coverage report | Artifact `backend-test-results` (30 days) |
| Unit / component (frontend) | Totals, failed tests, coverage table | Job summary; artifact `frontend-test-results` (`junit.xml`, HTML and Cobertura coverage) |
| API | Totals, failed checks, requests over 2 s | Job summary; artifact `api-test-results` (JUnit XML of both tools; the only report kept, because others could include tokens) |
| Browser, accessibility and screens | Totals, failed tests, axe findings | Job summary; artifact `e2e-test-results` (JUnit, accessibility JSON, 34 screenshots of both sizes) |
| Security | Result of each tool; ZAP alerts and operations reached | Job summary; artifact `security-results` (summaries only, without requests, answers or evidence) |
| Load, stress and volume | Times, errors, CPU, memory and check of the saved data | Job summary; artifact `load-results` (1-minute run, without passwords). Long runs: `load/README.md` |
| Acceptance | Gherkin report + signed acceptance record | Section 7 and `docs/testing/` |

Results log of milestone runs (add a row for each delivery or presentation):

| Date | Commit / run | Scope | Result | Evidence |
|---|---|---|---|---|
| 2026-11-29 | Local run before the first CI push | Backend + frontend checks | 317 passed, 0 failed; coverage 94.03 %; ESLint 0 problems; build OK | This plan (section 2) |
| 2026-11-29 | Phase 2, local (Windows) and Linux container (`npm ci`, Node 22) | Frontend unit + component | 105 passed, 0 failed; coverage 82.63 % of lines (gate 70 %) | Section 2 |
| 2026-11-29 | Phase 3, local (Docker) | Backend after the fixes | 340 passed, 0 failed; coverage 94.11 % | Section 2 |
| 2026-11-29 | Phase 3, local (Docker) | Newman | 57 requests, 176 of 176 checks passed; none over 2 s | Section 2 |
| 2026-11-29 | Phase 3, local (Docker) | Schemathesis, first complete run | 4,180 cases, **64 failures** (fixed, see below) | Section 2 |
| 2026-11-29 | Phase 3, local (Docker) | Schemathesis, short run after the fixes | 4,188 of 4,188 cases passed; session active to the end | Section 2 |
| 2026-11-29 | Phase 3, local (Docker) | Schemathesis, long run (`MAX_EXAMPLES=100`) | 10,460 of 10,460 cases passed in about 12 minutes | Section 2 |
| 2026-11-29 | Phase 4a, local (Docker) | Browser tests in Chromium, Firefox and WebKit | 51 of 51 passed (17 per browser) in 3.1 minutes; 31 views per browser without axe findings | Section 2 |
| 2026-11-29 | Phase 4a, local (Windows) | Frontend unit + component | 106 passed; coverage 82.63 % of lines | Section 2 |
| 2026-11-30 | Phase 4b, local (Docker) | Security tools | All pass; see section 2. ZAP: passive with 196 requests, active with 44,301 in 10.3 minutes |
| 2026-11-30 | Phase 4b, local (Docker) | Backend (cryptography 50, pytest 9) | 457 passed; coverage 94.21 % |
| 2026-11-30 | Phase 4b, local (Docker) | Browser tests | 63 of 63 passed (21 per browser) in 3.6 minutes |
| 2026-11-30 | Phase 4b, local | Other suites again | Frontend 106 passed (82.45 %); Newman 176 of 176; Schemathesis 4,204 of 4,204 |
| 2026-11-30 | Phase 5, local (Docker) | Load, stress and volume | See `load/README.md` |
| 2026-11-30 | Phase 5, local (Docker) | Real restore with the connection pool, twice in a row | Passed, also with a pool in the Celery worker |
| 2026-11-30 | Phase 5, local (Docker) | Backend | 471 passed; coverage 94.30 % |
| 2026-11-30 | Phase 5, local (Docker) | Other suites again | Browser tests 63 of 63 (21 per browser); Newman 176 of 176; Schemathesis 4,212 of 4,212; security: gitleaks, Bandit, pip-audit and passive ZAP pass |
| 2026-12-01 | Design patterns, local (Docker) | Backend | 497 passed; coverage 94.44 %. Each pattern was broken on purpose (5 cases) and the tests noticed all of them |
| 2026-12-01 | Design patterns, local (Docker) | Real Celery worker and test mailbox | Rejection: one email, and none if it is rolled back. Failed scheduled backup: 3 attempts and only one alert |
| 2026-12-01 | Design patterns, local (Docker) | Other suites again | Browser 21 of 21 (Chromium); Newman 176 of 176; Schemathesis 4,205 of 4,205; 1-minute load test and real restore passed; Bandit and pip-audit without findings |
| 2026-12-11 | Phase 6, local (Docker) | Acceptance, all 70 stories | 317 passed, 44 manual (skipped) | Section 7, `acceptance/TRACEABILITY.md` |
| 2026-12-13 | Usability round, local (Docker) | All suites | Backend 501; frontend 132 (87.3 %); browser 21 of 21; acceptance 317 + 44 manual | This plan |
| 2026-12-13 | Deployment (Oracle, `82f0411`) | HTTPS, headers, settings, client IP | Valid certificate, HTTP → HTTPS 308, HSTS and CSP, no API docs (404), `DEBUG False`, real client IP in the activity log, 72-byte password cap (400) | `docs/deployment-oracle.md` |
| 2026-12-13 | Deployment (Oracle), Carlos | Load `smoke`, `normal`, `assistant` with the `small` preset | All passed; `normal` p95 46 ms | `docs/deployment-oracle.md`, section 5 |
| 2026-12-14 | Search pickers, local (Docker) | Browser + acceptance of the affected screens | 21 of 21; 171 passed (first run: 10 failed because the result list repeated the field's name; fixed) | Section 2 |
| 2026-12-15 | Before the second pull request, local (Docker) | Backend + frontend | Backend 504 passed, 95 %; frontend 132 passed, 87.1 % of lines | This plan |
| 2026-12-16 | Deployment (Oracle, `c919965`, PR #8) | Frontend, CI, deployed system | Frontend 133 passed; CI 12 of 12 jobs; `/api/health/` 200, HTTP → HTTPS 308, HSTS and CSP, API docs 404 | `docs/deployment-oracle.md` |

Defects found by the tests (fixed in the same phase, each with a regression test):

| Date | Phase | Defect | Fix | Regression test |
|---|---|---|---|---|
| 2026-11-29 | 2 | Export queue said "2 ordenes seleccionadas" / "2 ordenes de trabajo" (missing accent: "órdenes") | Plural written in full in `ExportQueuePage.tsx` | `exportQueue.test.tsx` |
| 2026-11-29 | 2 | `ProductPicker` listed the catalog on every review/O.T. screen before the user typed 2 letters (needless request) | `useProducts(…, enabled)`; the picker queries only from 2 letters | `ProductPicker.test.tsx` |
| 2026-11-29 | 3 | A huge page number (`?page=10^18`) overflowed the database offset: **500** in 11 listings, including the public catalog | Page limited to 1,000,000 (API and domain): 400 with a field error | `test_api_contract.py` |
| 2026-11-29 | 3 | Invalid ids in the URL, unknown URLs and unexpected errors answered Django's **HTML** page instead of the standard JSON error | `handler400`, `handler404` and `handler500` in JSON (with `DEBUG=False`) | `test_api_contract.py` |
| 2026-11-29 | 3 | The public health check answered 401 when it received the token of a closed session | It no longer reads the token (`authentication_classes([])`) | `test_api_contract.py` |
| 2026-11-29 | 3 | Schema: almost no operation documented its errors, protected operations showed the token as optional, and the health check was not marked public | drf-spectacular hook `document_shared_behaviour`; the health check is public | `test_api_contract.py` |
| 2026-11-29 | 3 | Schema: `price_source` did not allow `WHATSAPP`, which the API returns since step 6c (found by reviewing the schema) | Added to the two serializers | `test_api_contract.py` |
| 2026-11-29 | 3 | Schema: `.xlsx`, PDF and backup downloads documented as JSON | Real content type in each view | `test_api_contract.py` |
| 2026-11-29 | 3 | Schema: the 404 of `POST /api/work-orders/` (unknown quotation or customer) was missing | Documented in the view | `test_api_contract.py` |
| 2026-11-29 | 4a | The product form reset itself just after opening and erased what was typed at once (lost in 11 of 16 attempts without a pause). The password form had the same pattern | Both forms are created with their values when the dialog opens, without a later reset (0 of 16 lost in the product form) | `administration.spec.ts` (types at once), `usersAndProducts.test.tsx` |
| 2026-11-29 | 4a | Home: the steps the Operador cannot use looked disabled, but the keyboard could still open them | They are plain text | `HomePage.test.tsx`, `accessibility.spec.ts` |
| 2026-11-29 | 4a | Accessibility (critical): the quantity and price fields of the WhatsApp price history had no name for screen readers | `aria-label` with the product text | `accessibility.spec.ts` |
| 2026-11-29 | 4a | Accessibility (serious): the character counter of the notes had too little contrast; the same gray was in four more texts | One shade darker (`slate-500`) | `accessibility.spec.ts` |
| 2026-11-29 | 4a | Backups at 1366 × 768: the "Limpiar" button stuck out of the filter box (8 px) | Filters in 4 columns (7 only from 1536 px) | `layout.spec.ts` |
| 2026-11-30 | 4b | **Public:** somebody without an account could write an invisible character in the login email, and every activity log export that included that entry answered 500 (the log cannot be changed). The Odoo file had the same problem | `append_row` replaces the characters Excel does not support | `test_spreadsheet_security.py` |
| 2026-11-30 | 4b | A text starting with `=` (e.g. a rejection reason) was saved as a formula in the Excel files: it would run on the computer of whoever opened them | `append_row` always saves text as text, without changing it | `test_spreadsheet_security.py` |
| 2026-11-30 | 4b | If the AI provider answered with a redirect, its API key was sent to the other server (reproduced with local servers); with an `http://` address it traveled unencrypted | No redirects; HTTPS required (except a model on the same computer) | `test_llm_security.py` |
| 2026-11-30 | 4b | With `runserver`, database connections stayed open (36 after 60 requests) until PostgreSQL had none left | `CONN_MAX_AGE` 0 by default (`DB_CONN_MAX_AGE`): 0 stay open | ZAP fails with any 5xx |
| 2026-11-30 | 4b | Known vulnerabilities in cryptography 46 and pytest 8 (IMSI does not use the affected functions directly) | cryptography 50 and pytest 9. Data encrypted with version 46 can be read with 50, and the other way round | pip-audit |
| 2026-11-30 | 4b | The web pages had no Content-Security-Policy, clickjacking protection or `nosniff`, and showed nginx's version. With the policy, Zod reported an `eval` violation on every page | `frontend/nginx-security-headers.conf`, `XFrameOptionsMiddleware`; `zodConfig.ts` | `security.spec.ts`, `test_api_contract.py` |
| 2026-11-30 | 4b | The focus border of the fields had too little contrast (WCAG 1.4.11) | Darker border | `keyboard.spec.ts` |
| 2026-11-30 | 5 | **A refused request kept what it had already written**, because the business errors became a normal answer without undoing the transaction (NFR-04-02). Reproduced in two cases: two people generating the same O.T. used up a number (seen in the load test), and a refused Odoo export left its O.T.s as "Registrada en Odoo" without a file | `set_rollback()` in the error handler; the O.T. is saved before linking its customer, so the right error is shown | `test_refused_requests.py` |
| 2026-11-30 | 5 | Pool (new): after a restore, or if PostgreSQL restarts, a person alone waited 10 s and got an error 500, several times | Own database backend: checks the whole pool at once | `test_connection_pool.py`, `load/run.py restore` |
| 2026-11-30 | 5 | Gunicorn (new): renewing the processes (`max_requests`) stopped IMSI while they started (300 people: p95 of 6.2 s, and 0.16 s without it) | They are not renewed | `load/run.py stress` (by hand) |
| 2026-11-30 | 5 | Pool (new): the temporary connection of the restore copied the pool options, which could keep it open and block the database swap (found by reading the code, not reproduced) | That connection has no pool | `load/run.py restore` with `WORKER_POOL_MAX_SIZE=4` (by hand) |
| 2026-11-30 | 5 | With 1 million quotations, Home and the list of available quotations took 14 s: 512,811 ids were sent from one module to another | `has_active_work_order` in the quotation, kept up to date through the port | `test_volume.py`, `test_api.py` (work orders) |
| 2026-11-30 | 5 | With millions of rows, text searches and lists read whole tables (up to 2.5 s), and the dispatch median loaded thousands of complete O.T.s (up to 2.6 s when requesting a quotation) | Indexes (`pg_trgm` for text); only the needed data is read | `test_volume.py` (indexes), `load/run.py queries` |
| 2026-11-30 | 5 | The quotation counter stayed locked while the dispatch date was calculated, so the other requests waited | The number is taken last | `test_volume.py` |
| 2026-11-30 | 5 | Quotation number 10,000,000 did not fit in its column (200 days at 50,000 a day) | Columns of 30 characters; same visible format | `test_api.py` (work orders) |
| 2026-11-30 | 5 | The first version of the migration had not finished after 9 minutes with 1 million quotations (found before releasing it) | The new column is filled before creating the indexes (6.6 minutes in total) | Comment in the migration (measured by hand) |
| 2026-11-30 | 5 | Test, not IMSI: an access test failed once in Firefox, because the person's name is also in the recent activity of Home | It looks for the exact text | `access.spec.ts` |
| 2026-12-11 | 6 | Two first pairings of the same account at the same time answered **500** | Savepoint in `DjangoEnrollmentRepository.save`; the last pairing wins | `tests/authentication/test_api.py` |
| 2026-12-13 | Deployment | Behind Caddy + nginx every user shared nginx's IP: one login rate limit for everybody and the same IP in the activity log | `NUM_PROXIES=2` for the API in `docker-compose.prod.yml` | Checked on the server (activity log) |
| 2026-12-13 | Deployment | A login password over 72 bytes reached bcrypt (recent versions refuse it: 500) | Refused with 400 before hashing | `tests/authentication/test_api.py` |
| 2026-12-13 | Deployment | `.env.prod` was not ignored by git: on the server it could be committed with every secret | `.gitignore` ignores `.env.*` except the examples | — |
| 2026-12-14 | 6 | Choosing a customer required the exact NIT, and the floating lists of customers and products were cut inside dialogs and tables | `SearchPicker`: results from the first character, keyboard, list in the page flow | `ProductPicker.test.tsx`, `quotations.test.tsx`, acceptance steps |
| 2026-12-16 | Deployment (Oracle) | Home: the "Aprobadas" bar of the week card went past the card (4 approved of 3 received: approvals include older requests) | The bars are scaled against the largest number of the card, never over 100 % | `HomePage.test.tsx` |

## 6. Phases

| # | Phase | Responsible | Status |
|---|---|---|---|
| 1 | Base: CI on GitHub Actions, coverage gate, ESLint, this plan | Cristofer | Done |
| 2 | Frontend unit and component tests (Vitest + React Testing Library + MSW), coverage gate 70 % | Carlos Cuervo | Done |
| 3 | API: Postman collection by business flow run with Newman, and Schemathesis, both in CI | Andrés Franco | Done |
| 4a | System: Playwright in the browser, accessibility (axe, keyboard) and screen sizes | Juan Sebastián Gil | Done |
| 4b | System: security (gitleaks, Bandit, pip-audit, npm audit, OWASP ZAP) | Cristofer Ordoñez | Done |
| 5 | Load, stress and volume: Locust and Playwright (NFR-02-01, 02-02, 07-01 and 07-02) | Cristofer Ordoñez | Done (repeat on the real server; real AI pending) |
| 6 | Acceptance (section 7): Gherkin with pytest-bdd + Playwright, then alpha/beta with the company | Cristofer Ordoñez | In progress: automated part done for all 70 stories; sessions with the company pending |

The responsible person of each phase is chosen when the phase starts.

## 7. Acceptance testing (phase 6, in progress; Cristofer Ordoñez)

1. **Automated acceptance (Gherkin) — first delivery done (11 December 2026).** `acceptance/` (see its
   README) + `docker-compose.acceptance.yml` on top of the disposable system of `docker-compose.e2e.yml`.
   The criteria of each user story are `.feature` files (one per story, one scenario per criterion,
   numbered like the criterion), written in **English** (team decision) with the screen texts in
   Spanish, and run by **pytest-bdd 9 + Playwright for Python 1.65** in a real browser (Chromium at
   1349 × 633, the real two-step login). The API is only used to prepare data and for what the screen
   cannot show (an operation refused to a role, the activity log). Scope of the first delivery, chosen
   with the team: **19 stories, 117 scenarios** — US 1.1, 1.3, 1.4, 1.22, 1.23, 1.24, 2.3, 2.5, 2.7,
   2.16, 2.18, 2.27, 2.28, 2.29, 2.30, 2.34, 2.37, 2.39, 2.40. Result: **115 passed and 2 manual (skipped)**. The
   first run failed one scenario: criterion 2.40.4 ("a Conciliada O.T. cannot change") contradicted 2.39.1 and the
   Step 5 decision ("annul from any status except Anulada"). The team decided that a Conciliada O.T.
   can still be annulled (recorded in the Workshop 1 analysis, US 2.40); its two scenarios now say so. The two `@manual` scenarios (1.22.3, waiting 15 real minutes; 2.34.4,
   checking Odoo) are checked by people in the alpha session. Reports: `acceptance-junit.xml` and
   `acceptance-cucumber.json`.

   **Second delivery — all 70 stories (11 December 2026).** The other 51 stories got their `.feature`:
   **70 stories, 361 scenarios, 317 automated and 44 `@manual`**. Result: **317 passed, 44 manual
   (skipped)**, in about 10 minutes. `@manual` keeps what depends on the clock (15 minutes of
   inactivity, the 18:00 backup and its retention, the Monday report email, expired codes), on the AI
   (the test system never calls a provider: US 2.41, reading WhatsApp chats in US 2.42), on breaking
   the server on purpose (failed backup, email or restoration), on a real restoration, and the "no
   records yet" messages (they need an empty system; covered by the frontend tests). The traceability
   matrix `acceptance/TRACEABILITY.md` (generated by `acceptance/traceability.py`) lists, for each
   story, its feature, automated and manual criteria, and the backend and browser tests that cover it.
   What the second delivery found:
   - **A real defect:** two first pairings of the authenticator of the same account at the same time
     (the login screen and another device) both inserted their row and the second answered **500**.
     Fixed in `DjangoEnrollmentRepository.save` (savepoint; the last pairing wins, as a restart) with a
     backend regression test.
   - **The test system** kept the backups in a `tmpfs` of the API only, so the worker, which tests a
     backup before a restoration, saw every backup as corrupt: `docker-compose.e2e.yml` now shares a
     `backups` volume between both (removed by `down -v`).
   - The rest were test problems (reading a list before it refreshed, a queue that grows with every run,
     a second person signed in on the same browser), fixed in the steps.
2. **Alpha test:** the company's users try IMSI in the development environment, guided by the
   scenarios, with the team present.
3. **Beta / user acceptance:** on the deployed system, with real roles. It also covers the usability
   test of NFR-03-02 (2 users per role, each task < 5 minutes).
4. **Record:** an acceptance record per session (date, participants and role, scenarios, result
   per scenario, observations, signature of the company's representative), stored in
   `docs/testing/`. Whether the company can lend users is still to be confirmed (before deployment).
