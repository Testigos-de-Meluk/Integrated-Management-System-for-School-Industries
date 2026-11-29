# IMSI test plan

How IMSI is tested, level by level, and where the results of each level are recorded. The levels
follow the course material *Testing Engineering* (Software Engineering II, UNAL): base code quality,
static analysis, unit, integration, API, system (functional, non-functional, regression), stress and
acceptance testing. Keep this file up to date: when a level gets new tests or a new tool, update its
section, the status table and the results log in the same commit.

## 1. Scope and quality goals

| Quality attribute | Requirement | Measured by |
|---|---|---|
| Functionality | Functional requirements and user stories (Workshop 1, corrections README) | Unit, integration, API, system and acceptance tests |
| Reliability | NFR-05-02: 100 % of the tests pass on every integration | CI (GitHub Actions) on every push |
| Maintainability | NFR-05-01 (patterns), hexagonal architecture | Static analysis, import-linter contracts, coverage gate |
| Performance | NFR-02-01: 95 % of requests ≤ 2 s with 20 concurrent users | Stress tests (phase 5) |
| Usability | NFR-03-01 (from 1366 × 768), NFR-03-02 (2 users per role, < 5 min) | System tests (phase 4) and acceptance (phase 6) |
| Security | Security audit 2026-11-26 (ISO 27001 spirit: risk assessment, controls) | Static security analysis and DAST (phase 4) |

Test data is always synthetic (NFR-05-02). Tests never call a real AI provider (`LLM_API_KEY=""`)
and never use the company's real chats or workset.

## 2. Levels, techniques and tools

| Level (course material) | What it checks in IMSI | Tool | Status |
|---|---|---|---|
| Base code quality & good practices | Conventional commits, one branch per release, code reviews, documentation (CLAUDE.md, READMEs) | Git/GitHub, security audit review | In place |
| Static analysis | Python lint + format, hexagonal architecture rules, migrations in sync; TypeScript lint + type check | ruff, import-linter, `makemigrations --check`, ESLint, `tsc` | **Phase 1 — done (CI)** |
| Unit | Domain rules (entities, value objects) without a database; use cases with in-memory fakes | pytest | Backend done; frontend in phase 2 |
| Integration (bottom-up) | Adapters with the real PostgreSQL, Redis, pg_dump, xdelta3; modules through their inbound ports | pytest + pytest-django | Backend done |
| API | Every endpoint with real sessions: status codes, permissions, error body, pagination | pytest (DRF client); Postman/Newman and Schemathesis in phase 3 | Partly done |
| System — functional | Whole flows in the browser (quote → review → O.T. → export → reconcile) | Playwright | Phase 4 |
| System — non-functional | Accessibility, 1366 × 768, security (SAST, dependencies, secrets, DAST) | axe, Playwright, Bandit, pip-audit, npm audit, gitleaks, OWASP ZAP | Phase 4 |
| System — regression | The whole automated suite on every change | GitHub Actions | **Phase 1 — done** |
| Stress (load, performance, scalability) | NFR-02-01 and the breaking point | Locust | Phase 5 |
| Acceptance (user, alpha, beta) | User story criteria from the user's point of view; usability with the company | pytest-bdd (Gherkin) + sessions with the company | Phase 6 — **pending**, see section 7 |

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

### Backend suite today (29 November 2026)

| Kind | Tests | Files |
|---|---:|---|
| Unit — domain (no database) | 112 | `test_domain.py`, `test_review_domain.py`, `test_chat.py`, `test_dispatch_estimator.py`, `test_business_days.py`, … |
| Unit — use cases with fakes | 76 | `test_service.py`, `test_review_service.py`, `test_ai.py` |
| Integration and API (PostgreSQL, real tools) | 129 | `test_api.py`, `test_public_api.py`, `test_review_api.py`, `test_restore.py`, `test_export.py`, `test_queue.py`, … |
| **Total** | **317** | Coverage 94 % (line + branch) |

## 3. Entry and exit criteria

- **Entry:** the change builds, migrations are created, the developer ran the module's tests.
- **Exit (gate of every push, enforced by CI):**
  - ruff lint and format, import-linter (4 contracts), no missing migrations;
  - 100 % of the backend tests pass (NFR-05-02);
  - backend **coverage ≥ 90 %, line + branch** (`fail_under` in `backend/pyproject.toml`). This is
    a team decision (November 2026): NFR-05-02 asks for 70 %; the higher gate keeps today's level
    (94 %) from eroding. It is not a correction to the documents, since the requirement is met;
  - frontend: ESLint with zero warnings, TypeScript type check and production build.

## 4. Continuous integration

Workflow `.github/workflows/ci.yml`, on every push to any branch, on pull requests and by hand:

| Job | Steps |
|---|---|
| Backend | PostgreSQL 16 + Redis services → pg_dump 16 and xdelta3 → ruff lint → ruff format → import-linter → migrations check → pytest with coverage → summary → artifact |
| Frontend | Node 22 → `npm ci` → ESLint → type check + build |

Run the same checks locally before pushing:

```powershell
docker compose exec backend sh -c "ruff check . && ruff format --check . && lint-imports && pytest --cov"
```

```powershell
cd frontend; npm run lint; npm run build
```

## 5. How results are recorded

| Level | Evidence | Where |
|---|---|---|
| Static analysis | Annotations on the changed lines, job log | GitHub Actions run |
| Unit / integration / API (backend) | Totals, failed tests, coverage table | Job summary of each run |
| Same | `junit.xml`, `coverage.xml`, HTML coverage report | Artifact `backend-test-results` (30 days) |
| System, stress, security (later phases) | Playwright HTML report, Locust report, ZAP and axe reports | Artifacts of their workflows (added with each phase) |
| Acceptance | Gherkin report + signed acceptance record | Section 7 and `docs/testing/` |

Results log of milestone runs (add a row for each delivery or presentation):

| Date | Commit / run | Scope | Result | Evidence |
|---|---|---|---|---|
| 2026-11-29 | Local run before the first CI push | Backend + frontend checks | 317 passed, 0 failed; coverage 94.03 %; ESLint 0 problems; build OK | This plan (section 2) |

## 6. Phases

| # | Phase | Responsible | Status |
|---|---|---|---|
| 1 | Base: CI on GitHub Actions, coverage gate, ESLint, this plan | Cristofer | Done |
| 2 | Frontend unit and component tests (Vitest + React Testing Library) | — | Pending |
| 3 | API: Postman collection from `/api/schema/` run with Newman in CI; Schemathesis | — | Pending |
| 4 | System: Playwright E2E, accessibility (axe), 1366 × 768, security (Bandit, pip-audit, npm audit, gitleaks, ZAP) | — | Pending |
| 5 | Stress: Locust (NFR-02-01, then up to the breaking point) | — | Pending |
| 6 | Acceptance (section 7) | — | **Pending: defined after the first presentation, before deployment** |

The responsible person of each phase is chosen when the phase starts.

## 7. Acceptance testing (pending)

To be defined in detail after the first presentation and done **before deployment**. Planned approach:

1. **Automated acceptance (Gherkin).** The acceptance criteria of each user story become scenarios
   in `.feature` files (Given / When / Then), run by **pytest-bdd** so they reuse the existing
   fixtures and run in CI. Gherkin is the same format as Cucumber and Behave. The feature files
   are themselves the documentation of the expected behaviour ("living documentation"): each
   one names its user story, and a short writing guide (one feature per user story, one scenario
   per criterion, business language only, no technical steps) will be added here. Still to
   decide: the language of the scenarios (Gherkin supports Spanish with `# language: es`).
2. **Alpha test:** the company's users try IMSI in the development environment, guided by
   scenarios, with the team present.
3. **Beta / user acceptance:** on the deployed system, with real roles. It also covers the usability
   test of NFR-03-02 (2 users per role, each task < 5 minutes).
4. **Record:** an acceptance record per session (date, participants and role, scenarios, result
   per scenario, observations, signature of the company's representative), stored in
   `docs/testing/`. Whether the company can lend users is still to be confirmed (before deployment).
