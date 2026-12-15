# Testing IMSI

Everything that checks IMSI, in one place: what each kind of test proves, how many there are, the
coverage, how to run them, and what is **not** tested. Numbers of **15 December 2026**.

- The plan, the levels of the course material, entry and exit criteria, the results log and every
  defect found: [`test-plan.md`](test-plan.md).
- How the test environments are built with Docker: [`docs/docker/README.md`](../docker/README.md).

## 1. Summary

| Category | Tool | Tests | Coverage / result | On every push? |
|---|---|---:|---|---|
| Static analysis (backend) | ruff (lint + format), import-linter, `makemigrations --check` | 4 architecture contracts | 0 problems | yes |
| Static analysis (frontend) | ESLint (0 warnings), TypeScript, production build | — | 0 problems | yes |
| Unit — backend | pytest | 217 | backend total **95 %** line + branch (gate 90 %) | yes |
| Integration — backend | pytest + PostgreSQL, Redis, pg_dump, xdelta3 | 287 | (same) | yes |
| Unit and component — frontend | Vitest + React Testing Library + MSW | 132 | **87.1 %** of lines of the gated scope (gate 70 %) | yes |
| API | Newman (Postman), Schemathesis | 57 requests / 176 checks; ~4,200 generated cases | all pass | yes |
| System — browser | Playwright (Chromium; Firefox and WebKit by hand) | 21 | all pass | yes |
| System — accessibility | axe (WCAG 2.1 AA) inside Playwright | 31 views | 0 findings | yes |
| System — security | gitleaks, Bandit, pip-audit, npm audit, OWASP ZAP | 5 tools | no findings above the limits | yes (ZAP passive) |
| Performance — load, stress, volume | Locust + Playwright | 7 scenarios | requirements met (estimate) | `smoke` only |
| Acceptance | pytest-bdd (Gherkin) + Playwright | 361 scenarios (70 stories) | 317 pass, 44 manual | by hand |

**Total automated checks in CI on every push:** 504 backend + 132 frontend + 176 Newman checks +
~4,200 Schemathesis cases + 21 browser tests + security + 1 minute of load. **100 % must pass**
(NFR-05-02); one failure blocks the change.

All test data is **synthetic**; no test calls a real AI provider or uses the company's real data.

## 2. Static analysis and linters

| Tool | What it checks | Where |
|---|---|---|
| **ruff** check | Python errors and bad practices (unused imports, mutable defaults, security rules…) | `backend/pyproject.toml`; also `acceptance/` |
| **ruff** format | One code style for every Python file | same |
| **import-linter** | The hexagonal architecture: (1) layers point inwards, (2) domain/ports/application never import Django, DRF, Celery, psycopg or Redis, (3) inner layers never import any infrastructure, (4) REST adapters only use inbound ports | contracts in `backend/pyproject.toml` |
| **makemigrations --check** | The models and the migrations match | CI |
| **ESLint 9** | TypeScript/React errors and the hooks rules; **0 warnings** allowed | `frontend/eslint.config.js` |
| **TypeScript** (`tsc`) + `npm run build` | Types and the production bundle | CI |
| Design patterns check (by hand) | Every line linked from `docs/design-patterns/README.md` still points at the pattern | `python docs/design-patterns/check_references.py` |

```bash
docker compose exec backend sh -c "ruff check . && ruff format --check . && lint-imports && python manage.py makemigrations --check --dry-run"
cd frontend && npm run lint && npm run build
```

## 3. Unit tests

### Backend (217)

| Kind | Tests | What they prove |
|---|---:|---|
| Domain, no database | 115 | The business rules alone: NIT check digit, password policy, quotation and O.T. states and transitions, totals, document numbers, Colombian business days (Easter, Ley Emiliani), the dispatch-date median, the WhatsApp chat parser and anonymizer, backups' retention |
| Use cases with in-memory fakes | 102 | Each service with fake repositories: permissions (`actor.require`), audit records, events, the AI estimator and proposer with a simulated model, and the design patterns: Singleton (32 threads), Observer and Factory Method (`test_design_patterns.py`) |

Files: `tests/<module>/test_domain.py`, `test_service.py`, `test_review_*.py`, `test_ai.py`,
`test_business_days.py`, `test_document_numbers.py`, `test_design_patterns.py`.

### Frontend (132, also component tests)

| Area | Tests | What they prove |
|---|---:|---|
| Client logic | 46 | HTTP client (Bearer token, one shared refresh on 401, `REFRESH_CONFLICT` retry, a 429 is never a logout, downloads), session in memory, COP and Bogotá dates, "Atrasada N días", password rules (same as the backend), server field errors, activity log texts |
| Shared components | 37 | Route guards by permission, dialogs, alerts and badges, the row menu ⋮, filter suggestions, `SearchPicker`, keyboard shortcuts, business-day warning |
| Screens (component tests) | 49 | Login with TOTP (sixth digit sends the code, enrollment, expired QR, lockout), public `/cotizar`, home per role and weekly report, quotation review (approve only with every price, choose a customer while typing), work orders, Odoo export, customers, users and products |

Every request goes to MSW (a fake API); a request without a handler fails the test, so nothing
reaches a real server.

```bash
docker compose exec backend pytest --cov        # backend: 504 tests, gate 90 %
cd frontend && npm run test:coverage            # frontend: 132 tests, gate 70 %
```

## 4. Integration tests (backend, 287)

Bottom-up: each module is integrated with the real infrastructure only after its domain and use
cases passed.

| Group | Tests | What they prove |
|---|---:|---|
| REST API of every module, with real sessions | 89 | Status codes, permissions per role, the error body `{detail, errors, code}`, pagination, the two-step login, single session, lockout, rate limits (the real ones) |
| SQL injection | 92 | Every filter of every list with injection payloads |
| API contract | 26 | JSON errors for unknown URLs and ids, page limit, the schema documents every error and content type, health check public |
| AI security | 16 | No personal data sent, no redirects (the key never leaves), HTTPS required, invalid answers discarded |
| Restore | 13 | Sandbox verification, unknown migrations refused, maintenance mode |
| Volume | 8 | Indexes exist and are used on the large tables (millions of rows) |
| Odoo export and queue | 15 | All-or-nothing batches, the file byte for byte, locks in a fixed order |
| Spreadsheets | 6 | Text never becomes a formula; invisible characters never break the file |
| Activity log | 9 | Insert-only (UPDATE, DELETE and TRUNCATE are refused), filters, export |
| Transactions | 2 | A refused request never keeps a partial write (NFR-04-02) |
| Connection pool, health, docs, commands, demo data | 11 | Pool recovers after a restore; `create_superadmin`, `reset_password`, `seed_demo` |

## 5. API tests

Both tools call the **real backend** in a disposable environment
([`api-tests/README.md`](../../api-tests/README.md)).

| Tool | Scope | What it proves |
|---|---|---|
| **Newman** (Postman collection) | 57 requests in 8 folders, **176 checks**, in business order | The whole flow with a real authenticator code: login, roles, products, customers, public quotation, review, work order, Odoo export, reconciliation; 400/401/403/404/409 cases; no 5xx |
| **Schemathesis** | 72 of 84 operations of `/api/schema/`; ~4,200 generated cases on every push, 10,460 by hand | No server error with any input; every answer matches its documented status, content type and body; protected operations reject requests without a valid token; its own session must stay open (`session_stays_open`) |

Left out of Schemathesis (pytest covers them): backups and restore, logout, the AI operations.

## 6. System tests (whole system in a browser)

21 Playwright tests on the **built** SPA behind nginx with the real API, worker, database and email
([`e2e/README.md`](../../e2e/README.md)).

| Area | Tests | What they prove |
|---|---:|---|
| Functional flows | 7 | Access (first and second login, reload, logout, wrong password, one session per user); quotation → review → O.T. → Odoo → reconcile with three people, their emails and files; the Operador's permissions; administration; backups |
| Accessibility | 2 | axe, WCAG 2.1 A and AA, in 31 views: critical and serious problems fail (today 0 of any level) |
| Keyboard | 3 | A quotation requested and approved with the keyboard only; focus border contrast ≥ 3:1; Esc and focus return |
| Screen sizes (NFR-03-01) | 6 | 17 screens at 1366 × 768 (1349 × 633 usable) and 1920 × 1080: no horizontal scrolling, nothing cut |
| Browser security | 3 | Security headers; the CSP blocks an injected script; saved HTML is shown as text |

Chromium on every push; Firefox and WebKit (Safari's engine) by hand: 63 of 63 the last time. No
retries: a test that passes only the second time hides a problem.

## 7. Security

[`security/README.md`](../../security/README.md); audit record:
[`docs/security-audits/2026-11-26.md`](../security-audits/2026-11-26.md).

| Check | Tool | Result |
|---|---|---|
| Secrets in the whole history (all branches and merges) | gitleaks | none |
| Python code (SAST) | Bandit (medium+) | none |
| Python dependencies | pip-audit | no known vulnerabilities |
| npm dependencies | npm audit (high+) | none in IMSI; Newman (test tool) only reported |
| Running system, passive (every push) | OWASP ZAP | no high alerts; ≥ 55 of 59 protected operations reached (59 today) |
| Running system, active (by hand) | OWASP ZAP | 44,301 requests, no 5xx, one false positive with its written reason |
| HTTPS and HSTS (NFR-01-01) | curl on the deployed system | valid certificate, HTTP → HTTPS 308, HSTS and CSP on every answer, no API docs |

## 8. Performance: load, stress and volume

[`load/README.md`](../../load/README.md). Locust simulates employees and requesters with the real
login against IMSI with Gunicorn, limited to the CPU and memory of a real server; Playwright
measures the screens at the same time; `verify.py` fails if any data is lost or duplicated.

| Scenario | Requirement | Result (laptop estimate, simulated AI of 2 s) |
|---|---|---|
| `smoke` (every push, 1 min, 25 people) | no errors, no lost data | passes |
| `normal` | NFR-02-01: 95 % ≤ 2 s with 20 users | met on both server sizes |
| `assistant` | NFR-02-02: 50 assistant users | met (IMSI adds ~20 ms; the real AI is not measured) |
| `growth`, `stress` | NFR-07-01: 1,000 sessions; the breaking point | 1,020 people without errors; breaks at ~600 with the pool |
| `queries` (`--data millions`) | NFR-07-02: millions of rows | every query: 95 % under 1.4 s for one person |
| `restore` | recovery after a restore | the pool recovers at once |

On the Oracle server (December 2026, `small` preset): `smoke`, `normal` (p95 46 ms) and `assistant`
passed.

## 9. Acceptance tests

[`acceptance/README.md`](../../acceptance/README.md), matrix
[`acceptance/TRACEABILITY.md`](../../acceptance/TRACEABILITY.md).

- **All 70 user stories** of Workshop 1: one `.feature` per story, **one scenario per acceptance
  criterion: 361 scenarios**, written in Gherkin (English, with the screen texts in Spanish).
- **317 run automatically** in a real browser with the real two-step login; **44 are `@manual`**:
  they depend on the clock (15 minutes of inactivity, the 18:00 backup, the Monday email), on the
  real AI, on breaking the server on purpose, on a real restore, or on an empty system.
- The traceability matrix links every story to its feature, its criteria and the backend and browser
  tests that also cover it.

## 10. What is NOT tested (or not yet)

| Gap | Why / plan |
|---|---|
| **Alpha and beta sessions with the company**, the usability test NFR-03-02 (2 users per role, each task < 5 minutes) and the signed acceptance record | Need the company's users; pending |
| The **44 manual acceptance scenarios** | Checked by people in those sessions |
| **Real AI response time** (NFR-02-02, ≤ 3 s) | Only simulated; ~10 synthetic questions to the real provider are pending |
| **Load on the real server** with the reference preset, `stress` and the real AI | Only `small` preset runs there so far |
| **Safari** on the company's Mac (with downloads) | WebKit on Linux is not Safari; one unexplained WebKit download failure |
| **Restore inside pytest** | It renames whole databases; tested by hand and by `load/run.py restore` |
| **Code reviews of the design patterns** (NFR-05-01) | The team must do and record them |
| **Separate database roles** | Today the application can disable the audit triggers; a deployment item |
| Mutation testing, visual regression, Firefox/WebKit on every push | Not required by the course; Firefox and WebKit run by hand |
| Screens of backups, WhatsApp history and activity log in **component** tests | Covered by browser and acceptance tests instead |

## 11. Where the results are

Every CI run publishes a job summary and an artifact per suite: `backend-test-results`,
`frontend-test-results`, `api-test-results`, `e2e-test-results`, `load-results`,
`security-results`. Reports never contain passwords, tokens or traces (the repository is public).
Milestone runs and every defect found are logged in [`test-plan.md`](test-plan.md), section 5.
