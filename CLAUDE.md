# CLAUDE.md

Guide for Claude Code (and any developer) working on this repository. **Read it before making
changes and keep it up to date**: whenever a decision, convention, module or pending item changes,
update this file in the same commit.

## Project

**IMSI** — Integrated Management System for School Industries, for *Industrias Escolares* (school
furniture manufacturer). Software Engineering II, Universidad Nacional de Colombia, 2026-2.
Team *Testigos de Meluk*: Cristofer Ordoñez, Andrés Franco, Carlos Cuervo, Juan Sebastián Gil.

Sources of truth, in order of precedence:

1. `docs/workshops/Workshop-1/` (analysis: requirements, user stories) and `docs/workshops/Workshop-2/`
   (design: BPMN, class diagram, mockups, DB model, architecture), already corrected, and the team
   decisions recorded in this file.
   (The former corrections README was removed from the repository in December 2026; it stays in the
   Git history.)
2. `backend/README.md` — architecture rules, module template, commands; `frontend/README.md` — layout,
   screens and their permissions, conventions, tests.

Documentation lives in `docs/`: `workshops/` (course deliverables, already corrected), `design-patterns/`,
`design-system/`, `testing/` (`README.md` = every test by category; `test-plan.md` = plan and log),
`docker/` (images and Compose files), `deployment-oracle.md` and `security-audits/` (one file per audit date).

## Conventions

- **Language:** code, comments, commit messages and documentation in **English**. Everything the end
  user sees (UI labels, error messages, emails, PDFs, status names such as "Conciliada") in
  **Spanish**.
- **Git:** work on `feat/first-release` (not pushed to `main`; no PR until the first release is
  ready). Conventional commits (`feat:`, `fix:`, `docs:`, `refactor:`). Commit only when the user asks.
  **No AI attribution**: commit messages and PR descriptions never carry `Co-Authored-By: Claude…`
  or "Generated with Claude Code" lines (team decision, November 2026).
  **Teammates on this PC:** when a teammate does a task on Cristofer's computer, the commit is
  made under the teammate's GitHub username and email for that command only:
  `git -c user.name="<username>" -c user.email="<email>" commit …` (push as usual). Only when
  that teammate actually did the work; otherwise commits are Cristofer's.

  | Teammate | `user.name` | `user.email` |
  |---|---|---|
  | Juan Sebastián Gil | megasord9 | jgilsan@unal.edu.co |
  | Andrés Franco | AFrancoSUNAL | afrancose@unal.edu.co |
  | Carlos Cuervo | carlonox | cjcuervob@gmail.com |
- **Never** commit `.env` or secrets. Use synthetic data in tests (NFR-05-02).
- **CI:** GitHub Actions `.github/workflows/ci.yml` on every push / PR (NFR-05-02): backend ruff
  lint + format, import-linter, migrations check, pytest with coverage (PostgreSQL 16 + Redis
  services, pg_dump 16 + xdelta3); frontend ESLint (0 warnings), Vitest with coverage (gate 70 %),
  type check, build; separate jobs `api` (Newman + Schemathesis, see "API tests"),
  `e2e` (Playwright, see "Browser tests"), `load` (Locust, see "Load tests")
  and `security` (see "Security checks"). Coverage gate
  **90 % line + branch** (`fail_under`; team decision, NFR-05-02 only asks 70 %; not a correction).
  Results: job summaries + artifacts `backend-test-results` /
  `frontend-test-results` / `api-test-results` / `e2e-test-results` /
  `load-results` / `security-results`. Test plan and results log:
  `docs/testing/test-plan.md` (levels of the course material *Testing Engineering*); update it with
  each new test level. The repository is public (user decision).

## Stack and how to run

- Backend: Python 3.12, Django 5.2 LTS, DRF, drf-spectacular, Celery + Beat, PostgreSQL 16, Redis.
- Frontend: React 19 + TypeScript + Vite 7 (SPA, client-side rendering), React Router 7,
  TanStack Query 5, React Hook Form + Zod 4, Tailwind CSS 4.
- Everything runs locally with Docker Compose (`docker compose up --build`), see root `README.md`.
  Services: db, redis, mailpit (emails at :8025), backend (:8000), worker, beat, frontend (:5173).
- Tests: `docker compose exec backend pytest` (always uses `config.settings.test` via `--ds`).
  Quality: `ruff check .`, `ruff format .`, `lint-imports`. Frontend: `npm run lint` (ESLint 9 flat
  config, classic React hooks rules: no React Compiler), `npm test` / `npm run test:coverage`
  (Vitest 5 + React Testing Library + MSW 3; gate 70 % of lines of `src/shared`, guards, `api.ts`,
  `format.ts`, password rules) and `npm run build` (type-checks). Frontend tests: next to the code
  (`*.test.ts(x)`), helpers in `src/test/` (`renderPage`, `signIn` synthetic users, `page()`);
  unhandled requests fail the test. Install frontend packages with **npm 11**
  (`npx npm@11 install …`): npm 10.9 crashes on vitest's peer set ("edgesOut"); `npm ci` works
  with either.
- API docs: Swagger `/api/docs/`, ReDoc `/api/redoc/`, schema `/api/schema/`.
- First user: `python manage.py create_superadmin --email … --name …`; recovery:
  `python manage.py reset_password --email … [--reset-authenticator]`.

## Architecture (must be respected)

Modular monolith; **every module is hexagonal** with four layers:

```
backend/modules/<module>/
├── domain/          entities, value objects, rules, events — pure Python
├── application/     use-case services (implement inbound ports)
├── ports/inbound/   use-case interfaces + DTOs (plain values only)
├── ports/outbound/  repositories and external services the module needs
└── infrastructure/  the Django app: models, migrations, api/ (DRF), persistence/, dependencies.py
```

Rules (1, 2, 3 and 5 enforced by import-linter contracts in `backend/pyproject.toml`):

1. Dependencies point inwards: infrastructure → application → ports → domain.
2. domain / ports / application never import django, rest_framework, celery, psycopg or redis.
3. Inner layers never import any `infrastructure` package.
4. Modules talk to each other **only through inbound ports** (e.g. `authentication` uses
   `user_accounts.ports.inbound.account_access.AccountAccess`). Never read another module's tables.
5. Use cases receive and return DTOs, never entities. REST adapters import ports, never a domain.

Modules: `shared_kernel`, `authentication`, `user_accounts`, `products`, `customers`, `chatbot`,
`quotations`, `work_orders`, `accounting_export`, `backups`, `price_history`, `reports`. Names follow
the architecture diagram (+ `price_history` and `reports`, new).

### Module template

`products` is the reference implementation (see `backend/README.md`, "Module template"). Every use
case: `actor.require(Permission.X)` → domain → repository → `AuditLogger` → output DTO. Tests in
`backend/tests/<module>/`: domain (no DB), use cases with in-memory fakes, API with real sessions
(`logged_in_client(RoleType.X)` fixture in `tests/conftest.py`).

### Cross-cutting decisions

- **Errors:** raise shared kernel errors (`ValidationError` 400, `AuthenticationError` 401,
  `PermissionDeniedError` 403, `NotFoundError` 404, `ConflictError` 409). API error body:
  `{"detail", "errors": {field: [...]}, "code"?}`. Messages in Spanish.
- **Transactions:** one per request (`ATOMIC_REQUESTS`). Failures that must be persisted (failed
  logins, lockout counter, their audit) are **returned as `Outcome` errors**, not raised, and the
  view uses `error_response()`; raising rolls them back, because `api_exception_handler` calls
  `set_rollback()`. **Never remove it** (missing until phase 5: refused requests kept partial
  writes, e.g. O.T.s exported without a file).
- **Audit:** `DatabaseAuditLogger` writes to `audit_entry`, insert-only: PostgreSQL triggers
  reject UPDATE / DELETE (row, `0002`) and TRUNCATE (statement, `0004`), so `manage.py flush` and
  `transaction=True` tests cannot work (use the default transactional rollback tests). The
  triggers do not stop the table owner (see pending items). Never include passwords/hashes.
  `actor_type` USER / SYSTEM / ANONYMOUS: a failed login on an **existing** account records that
  account as actor (USER = "the account involved", not proof that its owner acted); only an
  unknown email is ANONYMOUS (team decision).
- **Text rules:** names use `shared_kernel.domain.text.clean_text` (collapses spaces, collects
  errors); free text with line breaks (terms, reasons) uses quotations' `clean_multiline_text`.
- **Events (Observer + Singleton):** services call `EventPublisher.notify(event)`; the observers are classes
  (`EventObserver.update`, in each module's `observers.py`), subscribed in `AppConfig.ready()` to
  `EventManager.get_instance()`, the only way to get it (one per process, safe with threads). They run
  synchronously in the same transaction (also in Celery): if one fails, nothing is saved. Events carry
  ids, **never passwords** (the emails with credentials are sent by their service). A new event must
  be added to `tests/test_design_patterns.py`.
- **Creating entities (Factory Method):** `Product`, `NaturalPerson`, `LegalEntity`, `Quotation`,
  `WorkOrder` and `User` are `AuditedEntity`. They are created with the `EntityCreator` subclass of their
  module (`application/creators.py`): `register()` (shared) calls `create_entity()` (its factory method),
  saves and audits. Entities still validate themselves in their creation methods (`Product.register`…),
  which are not the Factory Method. Services check permissions first. Dataclasses with secrets use
  `field(repr=False)`.
- **Emails:** `Notifier` port → Celery after commit (`on_commit(robust=True)`); Mailpit in dev.
- **Roles:** fixed (SUPERADMIN, ADMIN, OPERATOR); matrix in `shared_kernel/domain/security.py`;
  stored as a column of `app_user` (no ROLE tables). SUPERADMIN and ADMIN share permissions.
- **Pagination:** server-side, max 50 per page (`PageRequest`), envelope
  `{count, page, page_size, total_pages, results}`.
- **Authentication:** PyJWT behind `TokenIssuer` (not SimpleJWT). Login = password → pre-auth token
  → TOTP enrollment (QR, 5 min) or 6-digit verification. Access token 5 min (kept in browser
  memory), refresh token in an httpOnly SameSite=Strict cookie on `/api/auth/`, rotated on use
  (reuse closes the session). Session writes go through three intent methods of
  `SessionRepository` (`record_activity`, `rotate_refresh_token`, `record_termination`), each a
  single conditional UPDATE of its own columns **and only while the row is ACTIVE**: a late write
  never reopens a closed session (audit F-01/F-02) nor undoes another request's rotation, and the
  first closing reason wins (the second termination writes nothing and is not audited). Never
  add a generic "save the whole session" method. A tab that loses a rotation race gets 409
  `REFRESH_CONFLICT`, the cookie is **not** cleared (it is shared by all tabs) and the client
  retries once; tabs also serialize refreshes with the Web Locks API. If the session was closed
  meanwhile, the refresh answers its closing reason instead. Every request checks the `session`
  row: single session, 15-minute inactivity, deactivated account; the role is read from the
  account on each request. Lockout: 3 failures (password, verification code or enrollment code)
  → 15 minutes, enforced in every step (login, enrollment start/confirm, verify): while locked
  even the right code is refused. **Unknown emails** follow the same counter and lock
  (`UnknownEmailAttempts`, kept in the cache under an HMAC of the email, never the address), so
  answers never reveal which emails exist (audit F-03a). Accepted trade-off (F-03b): anyone can
  lock a known account for 15 minutes; mitigated by the per-IP limits and the manual unlock.
  **Rate limits per IP** (audit F-04): `auth_login` 10/min, `auth_code` 20/min (enrollment and
  verify), `auth_refresh` 60/min; 429 answers `code: RATE_LIMITED` with a Spanish message and a
  `Retry-After` header. `auth_refresh` counts page loads/reloads, new tabs and the 5-minute token
  renewal of each tab, shared by everyone behind the same IP (not SPA navigation). A refresh 429
  is **never a logout** (the session is still open): on page load the loading screen shows
  "Demasiadas solicitudes desde esta conexión. Reintentando en N segundos…" and retries after
  `Retry-After` (up to 3 times, then /login with the message); inside the app the request that
  needed the token fails with the server's message (`renewAfter401` in `http.ts`). The
  pre-auth token is a stateless JWT (several attempts allowed until it expires). TOTP secrets
  encrypted with Fernet.
- **Client IP:** `client_ip()` uses DRF's `get_ident` (the same as the rate limits): behind
  `NUM_PROXIES` trusted proxies it reads `X-Forwarded-For`, with 0 it ignores that header. Set
  `NUM_PROXIES` to the real number of reverse proxies in production, never higher.
- **Tests:** an autouse fixture clears the cache before and after each test (rate-limit counters
  and unknown-email locks live there).
- **API tests (phase 3, done; Andrés):** `api-tests/` (see its README) + `docker-compose.api-tests.yml`,
  a disposable project (`imsi-api-tests`: in-memory database, no `.env`, no ports, no AI, no worker,
  relaxed rate limits, 180-minute token). `seed.py` creates one Superadministrador per tool with
  random passwords in the `run-data` volume; both tools do the real TOTP login. Always
  `down -v` first (each account enrolls once). Newman = 57 requests by flow (run in order).
  Schemathesis excludes backups, logout, the AI proposal and the WhatsApp upload, never changes its own
  account (`before_call`) and fails if its session closes (`session_stays_open`): never remove that
  check, without it a closed session looks green. `MAX_EXAMPLES` 10 on push, 100 by hand. Only
  JUnit reports are published (the repository is public; others could include tokens). A new
  endpoint must match its schema: declare its success responses and file content types; the shared
  4xx errors and the required token are added by `shared_kernel.infrastructure.api.schema`.
- **Browser tests (phase 4a, done; Juan Sebastián):** `e2e/` (see its README) +
  `docker-compose.e2e.yml`, a disposable project (`imsi-e2e`) with the whole system: built SPA (target
  `web` of `frontend/Dockerfile`) behind nginx, API, worker, Mailpit; Playwright shares nginx's network
  to open `http://localhost:8080` (secure context). 21 tests, 1 worker, **no retries**; Chromium on
  push, plus Firefox and WebKit by hand (the company uses a Mac). Always `down -v` first. Accessibility:
  WCAG 2.1 AA (NFR-03-03, new), critical/serious fail. Layout (NFR-03-01) is measured at 1349 × 633, what
  a 1366 × 768 screen leaves; new screens go in `tests/screens.ts`. Public reports: never enable
  traces, videos or the HTML report, never take screenshots of logins or passwords, and pass
  every new secret through `secret()` (`redact.mjs` removes them). `@playwright/test`,
  `playwright-core` and the image must have the same version.
- **Security checks (phase 4b, done; Cristofer):** `security/` (see its README) +
  `docker-compose.security.yml` on top of `docker-compose.e2e.yml`: gitleaks (all branches **and merges**:
  keep `--diff-merges=first-parent`, the default misses them), Bandit (medium+), pip-audit (any), npm
  audit (high+; Newman only reported) and ZAP signed in (`security/zap/scan.py`; passive on push, active
  by hand and alone). **Never point ZAP at another system.** It fails with a high alert, any 5xx, a closed
  session or fewer than 55 of 59 protected operations reached: never remove those checks nor lower the
  limit; fix its data and examples (ASCII only) when the API changes. Exceptions: rule + operation +
  named parameters + reason in `zap/exceptions.json` (today only a false positive in the activity log
  export, whose filters must all be in `test_sql_injection.py`), or `# nosec` with its reason.
- **Load tests (phase 5, done; Cristofer):** `load/` (see its README: every result, decision and limit) +
  `docker-compose.load.yml` on top of `docker-compose.e2e.yml`; `python load/run.py <scenario>`
  (`smoke` on push; `normal`, `assistant`, `growth`, `stress`, `queries`, `restore` by hand), simulated AI
  of 2 s, `--server reference|small`, `--data few|millions`, `--screens`, `--enforce`. **Never point
  Locust at another system or at the real AI.** `verify.py` fails every scenario if data is lost, duplicated
  or half saved: never relax it. Stop the development system while measuring.
- **Production server (phase 5):** Gunicorn (`backend/gunicorn.conf.py`), 32 threads, no `max_requests`
  (renewing the workers stopped IMSI). `DB_POOL_MAX_SIZE` = threads, **only for Gunicorn** (0, no pool, for
  `runserver`, Celery and commands); workers × size well below PostgreSQL's 100. ENGINE is
  `modules.shared_kernel.infrastructure.database`: after a restore it replaces all the broken
  connections of the pool at once (Django's own check made people wait 10 s and get a 500). After
  touching it, the pool or the restore, run `python load/run.py restore`.
- **Millions of rows (NFR-07-02):** never send a growing list of ids between modules:
  `quotation.has_active_work_order` is a copy that the work orders module keeps through
  `ApprovedQuotations.set_active_work_order` (same transaction; the partial unique index of `work_order`
  is still the rule). `icontains` searches on large tables need a GIN `pg_trgm` index on the same
  `Upper(...)` expressions (`text_index()` in quotations), checked in `test_volume.py`. Data migrations
  go **before** the ones that create indexes. Document numbers are taken just before saving (they lock the
  counter); their columns have 30 characters.
- **Excel files:** always add rows with `shared_kernel.infrastructure.spreadsheets.append_row`, never
  `sheet.append`: text stays text (no formulas) and invisible characters cannot break the file.
- **Security headers:** `frontend/nginx-security-headers.conf` (CSP without `unsafe-*`, X-Frame-Options,
  nosniff…), also for the production nginx, which must add HSTS. `shared/zodConfig.ts` (`jitless`)
  must be the first import of `main.tsx`, or Zod breaks the CSP. New external resources are blocked.
- **Database connections:** `DB_CONN_MAX_AGE` is 0 by default, because `runserver` leaks persistent connections
  until PostgreSQL has none left. Keep it at 0: the pool of Gunicorn needs it too.
- **Design system (December 2026; Cristofer):** `docs/design-system/README.md` (tokens, components,
  icons per action, motion, shortcuts) and the living reference `frontend/design-system.html`
  (`npm run dev` → `/design-system.html`, development only). Type scale IBM Carbon productive (12–28 px, base 14) and an 8 px spacing grid with 4 px half steps, as tokens in `index.css`. Colors only through the tokens of
  `frontend/src/index.css` (tones of the Workshop 2 mockups: `brand` red `#c52d36` only for primary buttons and the company name; `accent` blue `#1f6fbf` (the mockup steel blue, brightened so links reach 3:1 against black text) for
  links, menu, tabs, focus and checkboxes; `danger`, `success`, `warning`, `info`, `slate`), never a raw palette;
  every text pair passes WCAG AA. Build screens with the classes `page-header`/`page-title`/…, `card`,
  `filter-bar` + `field-label` + `filter-actions`, `field` (inputs, selects and md buttons are all 40 px),
  `table-wrap`/`table-head`/`table-row`, `tab`, and the `shared/ui` components (`Button` with `icon`,
  `iconEnd`, `loading`, `shortcut`; `Modal`; `Alert`; `FieldError`; `Badge` with `*_TONES`; `Loading`;
  `Icon`; `showToast()`; `Menu` = row menu ⋮ for secondary or risky actions; `SearchPicker` = choose a record
  while typing, base of `CustomerPicker` and `ProductPicker`). Icons only on the main action of each screen and on downloads; every other button is text
  only (row actions are small secondary buttons; a row link that opens a page uses `buttonClass()`; the
  actions column has no visible title), and help text goes where the decision is (guide: "Buttons" and "Messages"). Filters always have visible labels; text filters use
  `SuggestInput` + `listSuggestions(path, param, pick)` (live suggestions from the list's own endpoint).
  List filters, page and tab use `useRememberedState` (forgotten by `endSession()`, never in browser
  storage). Keyboard shortcuts in `app/shortcuts.ts` (`?`, `/`, `N`, `[`, `]`, `G` + letter); they never
  fire while typing or with a dialog open. Motion tokens `--ease-out`/`--ease-in` and
  `--duration-*`; dialogs animate in and out (`@starting-style`), everything stops with
  `prefers-reduced-motion`. Tables use `<th scope="col">`. A new token or component is added to the
  guide and to `src/dev/DesignSystemPage.tsx` first.
- **Forms in dialogs:** create the form component when the dialog opens, with `defaultValues`. Never
  `reset()` it in an effect: it erases what the user types in the first milliseconds.
- **API errors outside DRF** (unknown URL, id that is not a UUID, unexpected error) are JSON through the
  `handler400/404/500` of `config/urls.py` (only with `DEBUG=False`). Pages are limited to `MAX_PAGE`
  (1,000,000): a larger one overflowed the database offset and answered 500.
- **State transitions** are `POST` actions (`/activate/`, `/deactivate/`, later `/approve/`…).
- **Customers:** abstract `Customer` with `NaturalPerson` / `LegalEntity` (one
  creator each). NIT validated with the DIAN check digit; natural ID 5–15 digits; tax id and
  type immutable; inactive customers are read-only and can be reactivated. Profile route
  `/clientes/:taxId` (API `/api/customers/by-tax-id/<tax_id>/` accepts any common format).
  Commercial notes: only the author edits, anyone with `CUSTOMER_MANAGE` deletes (text kept in the
  audit log); the author's name is a snapshot taken from `Actor.display_name`.
- **Frontend:** `shared/api/http.ts` adds the Bearer token, refreshes once on 401 (single-flight)
  and sends the user to `/login` with the reason. Permissions from `useSession().user`
  (`hasPermission`) only hide UI; the backend enforces them.
- **Quotations (4a):** public portal `/cotizar` (3 steps, no account) → `/api/chatbot/…` (public,
  rate-limited per IP with DRF `ScopedRateThrottle`; `NUM_PROXIES` controls the client IP). The
  `chatbot` module is the public adapter; it calls the `quotations.QuotationRequests` and
  `products.ProductCatalog` inbound ports. Prices are `PriceRange` (whole COP, `Decimal`); a line
  without history is `None` = "Precio por confirmar" (user decision). Estimator =
  `FallbackPriceEstimator` (see AI features below), statistical = interquartile range of APPROVED
  final unit prices in the last 365 days. Dispatch date = `MedianDispatchDateEstimator`
  (5b, see below). Quotation numbers `COT-YYYYMMDD-NNNNN` (see Step 5 decisions; migration
  `quotations.0004` renumbered the old `COT-<year>-<0001>` ones). Validity 15 days.
  Data-processing consent (Law 1581) required. PDFs with ReportLab (escape user text). The
  requester gets an `access_key` to download/email only their quotation: it always travels in the
  request body (PDF and email are `POST`), never in the URL (logs, history), and is compared as
  bytes with `compare_digest` (any key → same 404). Institution and NIT are
  optional fields (to suggest linking a customer in 4b).
- **Quotation review (4b):** `QuotationReview` inbound port (`QUOTATION_MANAGE`, Operador denied)
  under `/api/quotations/` (list with filters, detail, `/modify/`, `/approve/`, `/reject/`,
  `/customer/`, `/pdf/`). Modify (→ MODIFIED) requires a reason (audited); approve requires a final
  unit price per item and a dispatch date ≥ today, stores `final_total`/`approved_at`/`approved_by`,
  restarts the 15-day validity, notifies `QuotationApproved` (its observer
  emails the formal PDF); reject requires a reason and notifies `QuotationRejected`
  (its observer emails it). APPROVED/REJECTED are
  immutable (`QuotationLocked`, 409); the only later change is linking a customer to an approved
  quotation without one. Customers are reached through the new `customers.CustomerDirectory`
  inbound port (suggestion when the requester's NIT matches an active customer, with or without
  check digit). The 360 history uses `quotations.CustomerQuotations` (`QuotationsCommercialHistory`
  adapter). The two composition roots import each other lazily (inside the functions) to avoid an
  import cycle. Frontend: `/cotizaciones` tray and `/cotizaciones/:id` review; protected PDFs are
  downloaded with `downloadFile()` (Bearer token + blob).
- **AI provider (4c):** OpenRouter (OpenAI-compatible) configured by `LLM_BASE_URL`, `LLM_API_KEY`,
  `LLM_MODEL` in `.env` (default `google/gemma-4-31b-it:free`: in November 2026 OpenRouter had no
  free DeepSeek model; `deepseek/deepseek-v4.1-flash` is a cheap paid option). Switching provider
  or model = changing env vars. Shared kernel port `LanguageModel.complete_json()` + adapter
  `OpenAICompatibleLanguageModel` (stdlib `urllib`, no extra dependency); tests force
  `LLM_API_KEY=""` and never call a real provider. It sends its own `User-Agent` (Cloudflare
  blocks `Python-urllib`, error 1010) and logs the provider's error message, never the key. It never
  follows redirects (the key would go to the other server) and requires HTTPS, except for a model on
  the same computer; with any other address the AI is off.
  `LLM_SESSION_HEADER` (optional) sends a new `ses_<random>` id per call for providers that
  require it. **OpenCode Go** (personal plan of Carlos Cuervo; keep its use low): base URL
  `https://opencode.ai/inference/go/openai/v1`, model `deepseek-v4.1-flash`,
  `LLM_SESSION_HEADER=x-opencode-session`; **development and course demo only**: Go is designed
  for coding agents and the OpenCode Terms limit the services to internal use, not for the benefit
  of third parties. **Production** must use a pay-as-you-go API instead (OpenCode Zen:
  `https://opencode.ai/inference/openai/v1`, same model id, no session header; or OpenRouter).
- **AI features (4c):** (1) **free text → proposal** (US 2.41): `ItemProposer` sends the active
  catalog + the description with emails / long numbers removed (`strip_personal_data`), keeps only
  real catalog codes, nothing is added until the requester confirms, the text is not stored;
  `/api/chatbot/assistant/` says whether the option is on, `/api/chatbot/proposal/` (throttle
  `public_proposal`, 503 `AI_UNAVAILABLE` when it fails). (2) **AI price estimate**: the chain is
  `FallbackPriceEstimator([StatisticalPriceEstimator, CachedPriceEstimator(AiPriceEstimator)])`:
  the product's own history first; the AI only fills gaps, in ONE batch call, using recent approved
  prices of other products as references. An AI range is discarded unless it cites real reference
  codes and stays within ×4 of their prices; no references → no call ("Precio por confirmar").
  Results (including "no estimate") are cached per product in Redis for `AI_PRICE_CACHE_SECONDS`.
  Each item stores `price_source` (HISTORY / AI), shown to the requester ("Estimado con IA") and
  in the review. Personal data is never sent to the AI.
- **Accounting system: Odoo Community 20 replaces Siigo Pyme 10.1** (decision of Industrias
  Escolares with the team, November 2026; NFR-06-02). In the
  deliverables: "they use Siigo Pyme 10.1 and are migrating to Odoo Community". Version: Odoo 20
  Community for Windows, installer `odoo_setup_20.0.20261128.exe` (same build for everybody),
  database with country Colombia and the Ventas app. Integration **by file** (no API), imported
  by hand in Odoo (Ventas → Pedidos → Importar registros); customers (same name) and products
  (internal reference = IMSI code) are created by hand in Odoo, or by Odoo itself during the import
  (it offers to create missing ones). Manual import test **passed** (November 2026; no Odoo in
  Docker). Code uses neutral names (`REGISTERED_IN_ACCOUNTING`, shown
  "Registrada en Odoo"; `mark_registered_in_accounting()`). Old migrations and the historical
  Workshop files keep the word Siigo. Evaluated and rejected: ERPNext, Alegra (paid), Nubicta.
- **Step 5 decisions (work orders and export, November 2026; team decisions):** quotation cycle PENDING_REVIEW ("Pendiente de revisión") → MODIFIED ("Modificada",
  optional, repeatable) → APPROVED ("Aprobada") or REJECTED ("Rechazada"); the last two are final.
  O.T. cycle PENDING ("Pendiente") → REGISTERED_IN_ACCOUNTING ("Registrada en Odoo", **only** set by
  generating the export file) → RECONCILED ("Conciliada", manual, requires `actual_dispatch_date`
  ≤ today); CANCELLED ("Anulada") from any other status, with a reason, plus a "also annul it in
  Odoo" warning once exported. Only a PENDING O.T. is editable (customer, items, quantities,
  agreed date). O.T.s have **no prices**. A quotation has at most one non-cancelled O.T.; after
  annulling, a new one can be generated. "Generar O.T." lives on the work orders screen (list of
  approved quotations without an active O.T.); choosing a customer there also links it to the
  quotation. The **export queue holds work orders** (not quotations): an O.T. enters on
  `WorkOrderGenerated`, leaves when annulled before export or when exported. Numbers:
  `COT-YYYYMMDD-NNNNN` and `OT-YYYYMMDD-NNNNN` (creation date + global 5-digit counter per document
  type that never restarts); existing dev quotations are renumbered by a data migration that is a
  no-op on an empty database. Sub-steps: 5a work orders + numbering, 5b dispatch-date median + O.T.
  in the 360 history, 5c export queue, 5d Odoo export batches. Ask who is in charge at the start of each sub-step.
- **Work orders (5a, done):** `work_orders` module, API `/api/work-orders/` (list with filters,
  `available-quotations/`, POST generate, GET/PATCH `<id>/`, `<id>/cancel/`, `<id>/reconcile/`),
  `WORK_ORDER_MANAGE`. Reaches quotations through the new `quotations.ApprovedQuotations` inbound
  port (requires `WORK_ORDER_MANAGE`; lists approved quotations without an active O.T., links the customer and audits it in the quotations module), customers through
  `CustomerDirectory` and products through `ProductCatalog`. O.T. rows keep snapshots of the
  quotation number, customer (tax id, name) and items. One active O.T. per quotation is enforced
  by a partial unique index (`work_order_one_active_per_quotation`, mapped to 409
  `ACTIVE_WORK_ORDER_EXISTS`). `WorkOrder.mark_registered_in_accounting()` is called only by the
  export (5d). Generating publishes `WorkOrderGenerated` (no subscriber until 5c). Numbers come from
  `shared_kernel.domain.document_numbers` (Bogotá date) and single-row counters locked with
  `select_for_update`. Frontend: `/ordenes-trabajo` (list + "Generar O.T." dialog) and
  `/ordenes-trabajo/:id` (edit while Pendiente, annul with the Odoo warning, reconcile);
  `ProductPicker` (products) and `ReasonDialog` (shared/ui) are shared with the quotation review.
- **Dispatch date and 360 history (5b, done):** business days = Monday–Friday minus Colombian
  holidays (`shared_kernel.domain.business_days`, computed in Python incl. Ley Emiliani and Easter;
  `GET /api/calendar/holidays/?year=` for the screens). `MedianDispatchDateEstimator` (quotations)
  reads real dispatches through `work_orders.DispatchHistory` (adapter
  `WorkOrderDispatchSamples`): RECONCILED, non-annulled O.T.s of the last 365 days, product and
  quantity from the O.T., lead time in business days from `quotation_approved_at` (snapshot on the
  O.T.) to `actual_dispatch_date`; median per product and bucket (1–10, 11–50, 51–100, >100),
  rounded up; ≥ 3 samples for EVERY item or no suggestion; largest median wins; suggested date =
  today + N business days. Recomputed in the review (`suggested_dispatch_date` in the detail; using
  it keeps the source SUGGESTED). A non-business dispatch or agreed date only shows a warning
  (`NonBusinessDayWarning`). The customer 360 history has two tabs (`?type=QUOTATION|WORK_ORDER`,
  `ModulesCommercialHistory` adapter over `CustomerQuotations` and `work_orders.CustomerWorkOrders`);
  links only where the user has the permission. Quotations and customers import the work orders
  composition root lazily (work orders imports both at module level).
- **Export queue (5c, done):** `accounting_export` module, `GET /api/accounting-export/queue/`
  (`EXPORT_QUEUE_MANAGE`; filters generation date range, customer, O.T. number; oldest first).
  `QueueEntry` (table `processing_queue_entry`, one row per O.T., `work_order_id` unique) with
  status PENDING_EXPORT / EXPORTED / WITHDRAWN; entries are never deleted. Fed in
  `AccountingExportConfig.ready()` by `WorkOrderGenerated` (enqueue, idempotent) and
  `WorkOrderCancelled` (withdraw only if still pending) through their observers, inside the same
  transaction. The queue stores only which O.T. and since when; it shows the current O.T. data via
  `work_orders.ExportableWorkOrders.search_among(ids, …)`. `python manage.py sync_export_queue`
  enqueues missing PENDING O.T.s and withdraws stale entries (safe to repeat). Frontend
  `/exportacion-odoo` (menu "Exportación a Odoo"), tab "Pendientes de exportar": filters,
  checkboxes kept across pages.
- **Export batches (5d, done; Juan Sebastián):** `POST /api/accounting-export/batches/`
  `{work_order_ids}` → 201 batch; `GET batches/` (newest first, current status of each O.T.,
  `cancelled_after_export` = "Anulada después de exportar"); `GET batches/<id>/file/` re-downloads
  the stored file byte for byte. Export = `work_orders.ExportableWorkOrders.register_exported`
  (locks the O.T. rows, all must be PENDING or 409 `WORK_ORDERS_NOT_PENDING` naming them, moves
  them to REGISTERED_IN_ACCOUNTING and audits STATUS_CHANGED in the work orders module) → lock
  the queue entries → `OrderFileFormatter` (`OdooSaleOrderXlsxFormatter`, openpyxl) →
  `ExportBatch` (table `export_batch`, keeps `content`) → entries EXPORTED with `export_batch_id`
  → audit EXPORTED (entity ExportBatch, O.T. numbers). Lock order work orders → queue, the same
  as annulling, so they never deadlock. Max 200 O.T.s per batch. File
  `IMSI-Odoo-YYYYMMDD-HHMMSS.xlsx` (Bogotá time), sheet "Pedidos de venta", row 1 = Odoo technical
  names `partner_id` (customer name), `client_order_ref` (O.T.), `origin` (quotation),
  `commitment_date` (agreed date, 12:00), `order_line/product_id` (code), `order_line/name`,
  `order_line/product_uom_qty`; one row per item, order fields only on its first row; no prices.
  Frontend: "Generar archivo para Odoo" (confirmation, then downloads), tab "Lotes exportados"
  (re-download with the duplicate warning, import instructions).
- **No company server; deployment:** Industrias Escolares has no server. IMSI
  runs on a **cloud virtual machine** with the same Docker Compose: **Oracle Cloud** Ampere A1
  (ARM, 2 OCPU / 12 GB, Ubuntu 24.04; Carlos, December 2026; Azure for Students failed). Production
  = `docker-compose.prod.yml` over `docker-compose.yml`, project `imsi-prod`, at
  **https://imsi-escolares.duckdns.org** (free DuckDNS name, December 2026): Caddy (Let's Encrypt,
  `ACME_PROFILE` classic for a domain, shortlived only for a bare IP; HSTS) → nginx (built SPA + `/api/`) → Gunicorn
  (Dockerfile `prod` stage, `NUM_PROXIES=2`, pool only in the backend). Secrets only in the
  server's `.env.prod` (template `.env.prod.example`, ignored by git). Record, commands and
  measurements: `docs/deployment-oracle.md`.
  **Plan B (laptop backup copy):** `docker-compose.fallback.yml` + `fallback/run.ps1` (see
  `fallback/README.md`): same code and prod images, project `imsi-fallback`, its own secrets in
  `.env.fallback` and synthetic demo data from `manage.py seed_demo` (reports module; refuses a
  non-empty catalog or a real SMTP server); public HTTPS only through a Cloudflare Quick Tunnel.
  Never copy the production database to a laptop.
- **Backups (6a, done; Andrés):** `backups` module, API `/api/backups/` (`BACKUP_MANAGE`): GET
  inventory (filters date range, size MB, type, integrity; newest first), POST = "Respaldar ahora"
  (US 1.24; failure returned as `BACKUP_FAILED`, not raised, so its audit is kept; 409
  `BACKUP_IN_PROGRESS` while another runs — PostgreSQL advisory lock), `<id>/verify/`, `<id>/file/`
  (verifies first; a corrupted one answers 409 `BACKUP_CORRUPTED`, returned so "Corrupto" is kept).
  Only the PostgreSQL database. Full = `pg_dump` plain SQL gzipped; differential = `xdelta3` of the
  dump against the month's full base (the **first backup of each month is full**, also a new full if
  the base fails its hash). Then AES-256-GCM (`IMSIBK1` + nonce + ciphertext; key
  `BACKUP_ENCRYPTION_KEY`, base64 32 bytes, empty = derived from SECRET_KEY in dev only; the
  **Administrador** keeps a copy outside the system), SHA-256 of the encrypted bytes, written to
  `BACKUP_DIR` (named volume `backups` at `/backups`) through `BackupStorage`
  (`LocalFolderStorage`), read back and verified, then the retention plan: every backup starts
  DAILY; all of the last 7 days kept, last of each of the last 4 weeks WEEKLY, last of each of the
  last 12 months MONTHLY (labels are recomputed after each backup, so today's latest shows as
  MONTHLY until a newer one exists); purged files are audited DELETED; a base needed by a kept
  differential is never purged (also `on_delete=PROTECT`). Files `IMSI-respaldo-YYYYMMDD-HHMMSS-
  completo|diferencial.enc` (Bogotá). Celery Beat: `run_backup_if_due` every quarter hour (backs up
  only if nothing covers the last 18:00 Bogotá, so it also catches up after the machine was off; at
  most 3 attempts per slot, one email "Fallo en la ejecución del respaldo automático del [Fecha]"
  to the active Administradores/Superadministradores via the new `user_accounts`
  `AdministratorDirectory` inbound port) and `verify_all_backups` Sundays 19:00. A newly corrupted
  backup is audited and emailed once. Backend image: `postgresql-client-16` from the PostgreSQL apt
  repository (same major as the server) and `xdelta3`. Frontend `/respaldos` (menu "Respaldos").
- **Restore (6b, done; Carlos):** `BACKUP_RESTORE`, API `/api/backups/restores/` (GET latest 10,
  POST `{backup_id}` → VERIFYING), `<id>/`, `<id>/confirm/` (`{confirmation: "RESTAURAR",
  with_safety_backup}`), `<id>/cancel/`. `RestoreProcess` VERIFYING → VERIFIED / VERIFICATION_FAILED
  → CONFIRMED → COMPLETED / FAILED; CANCELLED from VERIFYING or VERIFIED; one active at a time; a
  successful test is valid 30 minutes. Celery tasks `verify_restore` / `run_restore`, enqueued
  on commit. Sandbox = `TemporaryDatabaseSandbox`: CREATE DATABASE `<db>_sandbox_<hex>`, load the
  rebuilt dump with `psql --single-transaction ON_ERROR_STOP`, refuse a backup whose
  `django_migrations` has unknown migrations (newer IMSI), always DROP. Restore =
  `SwapDatabaseRestorer`: optional safety backup first (checkbox, default on) → integrity again →
  new database `<db>_restore_<hex>` loaded and migrated (temporary `restore_target` alias) → copy
  kept rows from production (`audit_entry` only the missing ids, `backup_file` and
  `restore_process` replaced) → `ALLOW_CONNECTIONS false`, terminate backends, rename production
  away and the new one in, drop the old one (renamed back if the swap fails). Maintenance mode
  (`shared_kernel.infrastructure.maintenance`, Redis flag, middleware 503 `MAINTENANCE` except
  `/api/health/` and `/api/backups/restores/`; scheduled backups skip). Afterwards
  `AuthUseCases.terminate_all_sessions("SYSTEM_RESTORED")` (new reason, 401 code
  `SYSTEM_RESTORED`), audit RESTORED and email. `CONN_HEALTH_CHECKS` on so connections reconnect
  after the swap. Needs CREATEDB / database owner (dev: superuser). Not testable in pytest (it
  renames whole databases): verified by hand in Docker (November 2026).
- **WhatsApp price history (6c, done; Carlos):** `price_history` module, API `/api/price-history/`
  (`PRICE_HISTORY_IMPORT`): `imports/` (GET, POST multipart `file` + optional `date_order` DMY/MDY),
  `imports/<id>/`, `imports/<id>/samples/?status=`, `samples/<id>/` (PATCH corrections),
  `samples/<id>/confirm/`, `samples/<id>/discard/`. Upload (in the request, in memory): `.txt`
  (iPhone `[10/9/26, 10:05:57 AM] Name: text` / Android `9/10/26, 10:05 - Name: text`), iPhone
  `.zip` (only its `.txt`) or `.md` conversion (`## October 9, 2026` + `[10:05 AM] **Name:** text`),
  max 5 MB → `parse_chat` (day/month detected if a number > 12, else 400 `DATE_ORDER_REQUIRED` and
  the screen asks) → `anonymize` (senders → "Empresa" for "Tú"/"You", else "Cliente"; participant
  names, names after courtesy words/introductions, emails, 10+ digit numbers removed; prices kept)
  → `build_fragments` (price message + up to 8 earlier messages of the same day) → batch with the
  file's SHA-256 only (same file again → 409 `ALREADY_IMPORTED`) → Celery
  `extract_price_samples` (fragments only, after commit) → `AiPriceSampleExtractor` (12 fragments
  per call) → samples validated, re-anonymized, de-duplicated by `dedupe_key` → READY_FOR_REVIEW /
  COMPLETED / FAILED. Upload refused with 503 when no AI is configured. Review: match an active
  product (`ProductPicker`), correct quantity/price, confirm or discard; batch COMPLETED when none
  pending. Prices VAT included (same as quotations). Estimator chain in quotations:
  `StatisticalPriceEstimator` → `ImportedHistoryPriceEstimator` (confirmed WhatsApp samples of the
  product, 730 days, source WHATSAPP "Según historial de WhatsApp") → cached AI, whose references
  add confirmed WhatsApp samples of other products (port `ImportedPriceHistory`, adapter
  `WhatsAppPriceHistory` over `price_history.ConfirmedPriceSamples`). Samples never change the
  catalog. Frontend `/historial-precios` (menu "Historial de precios"); `http.ts` sends `FormData`.
- **Activity log screen (done; Cristofer):** read side in the shared kernel (the log belongs there):
  `AuditLog` inbound port → `AuditLogService` → `DjangoAuditReader`, `XlsxAuditSpreadsheet` and
  `ActorNames` (adapter over the new `user_accounts.AccountNames` inbound port; the composition root
  `shared_kernel.infrastructure.audit.api.audit_log()` imports user accounts lazily). API
  `/api/audit-log/` (list with filters `occurred_from/to`, `user_id`, `action`, `entity_type`,
  `result`, `text`; newest first), `options/`, `export/` (xlsx, max 5,000 rows, audited as
  EXPORTED entity `AuditLog`), `<id>/` (old/new values). `AUDIT_LOG_VIEW` (Administrador,
  Superadministrador); viewing is not audited. Spanish labels and references in
  `shared_kernel.domain.audit_labels`; `targeted_account` marks LOGIN_FAILED / ACCOUNT_LOCKED rows
  with a USER actor ("Cuenta afectada"). Frontend `/bitacora` (menu "Bitácora"), opens on the
  last 7 days.
- **Home dashboard and weekly report (done; Andrés):** new read-only module `reports` (no tables):
  `ReportsService` implements `HomeDashboard` and `WeeklyReports` and calls other modules' inbound
  ports directly: new `quotations.QuotationIndicators`, `work_orders.WorkOrderIndicators`,
  `backups.BackupIndicators`, `price_history.PriceHistoryIndicators` (each over a small read-only
  outbound port / ORM adapter), plus `AuditLog`, `WorkOrderManagement.available_quotations` and
  `AdministratorDirectory`. API `/api/reports/dashboard/` (any user; each section is null without
  its permission: quotations `QUOTATION_MANAGE`, work orders `WORK_ORDER_MANAGE`, export
  `EXPORT_QUEUE_MANAGE`, WhatsApp `PRICE_HISTORY_IMPORT`, backup `BACKUP_MANAGE`, activity
  `AUDIT_LOG_VIEW`, week card `REPORT_VIEW`), `weekly/?week=` and `weekly/pdf/?week=` (new
  permission `REPORT_VIEW`, Administrador and Superadministrador; Monday–Sunday Bogotá, no future
  weeks). Celery Beat `send_weekly_report` Mondays 07:00 (last week's PDF to the active
  administrators). New timestamps `Quotation.rejected_at`, `WorkOrder.registered_at`,
  `WorkOrder.cancelled_at` (empty for older rows). Frontend: new `HomePage` (cards, 5 steps, next 5
  tasks, week card, recent activity by day, system status as a small line for the Superadministrador
  only; Few's dashboard rules: color only what needs attention, the order flow is a pipeline with drawn
  arrows and the bottleneck in amber) and
  `/informe-semanal`.
- **Design patterns (NFR-05-01, December 2026):** Factory Method
  (`EntityCreator`), Singleton and Observer (`EventManager`), Adapter, Proxy (`CachedPriceEstimator`)
  and Facade (`ReportsService`), each with the structure of the course material or Refactoring Guru.
  Documentation with every file and line: `docs/design-patterns/README.md` (**update it in the same
  commit** when a part of a pattern moves or a new one is added; check it by hand with
  `python docs/design-patterns/check_references.py`, not in the CI: it compares every linked line
  with `references.lock.json`; fix the numbers, read the links, then `--update`). **Strategy was removed** from the
  requirement: do not call the price estimators, the dispatch date or the Odoo formatter a Strategy.
  The database pool is not a classic Singleton (Django keeps one per process), `lru_cache` is not a
  Singleton, and Chain of Responsibility was evaluated for the prices and rejected.

## Roadmap (implementation order chosen by the user: option D)

| # | Step | Status |
|---|---|---|
| 0 | Documentation corrections | Done |
| 1 | Skeleton, Docker, Products (template) | Done |
| 2 | Authentication + user accounts + audit (backend and frontend) | Done |
| 3 | Customers and commercial notes | Done |
| 4 | Chatbot (hybrid assistant) + Quotations | Done (4a public assistant, 4b admin review, 4c AI: free text + AI price estimate) |
| 5 | Odoo export queue + Work orders | Done (5a work orders + numbering, 5b dispatch median + 360 history, 5c export queue, 5d Odoo export batches) |
| 6 | Backups + WhatsApp price history import | Done (6a backups, 6b restore with sandbox, 6c WhatsApp price history) |

The first push/PR happens when the user decides (first release with several modules working).

## Pending items — remind the user at the right time

- **Workshop deliverables (done, December 2026):** corrected in place in `docs/workshops/` (Analysis and
  Design PDFs exported again from the Google Docs, user story map, architecture and class diagrams,
  relational model, BPMN M1_05, M2_01, M2_02 renamed Odoo Export, M2_03; no M2_07). When a class changes,
  update its page of the class diagram (16 pages: 0 overview with methods, 12-14 new modules, 15 design
  patterns). The 7 PNG mockups were redrawn in December 2026 from the corrected Design and Analysis
  text (same style; `Export Siigo.png` became `Export Odoo.png`), not from the running app; the Design
  Google Doc shows one screen of each. The workshop files never say they were corrected (user
  decision). Not corrected (team decisions): the covers (Daniel still listed) and BPMN M2_05 / M2_06.
- **Before deployment — test phases** (user request, November 2026; `docs/testing/test-plan.md`
  section 6; ask who is in charge at the start of each phase): 1 CI + coverage gate + ESLint (done,
  Cristofer); 2 frontend unit/component tests (done, Carlos; 133 tests today, 87.1 % of lines); 3 API:
  Newman + Schemathesis (done, Andrés); 4a browser: **Playwright**
  (user choice over Selenium), axe, 1366 × 768 (done, Juan Sebastián); 4b security (done,
  Cristofer; HTTPS/HSTS, NFR-01-01, checked on the deployed system in December 2026); 5 load, stress and volume (done,
  Cristofer); 6 acceptance (**in progress**, Cristofer): **automated part done**
  (December 2026): `acceptance/` (see its README) + `docker-compose.acceptance.yml` on top of the e2e
  system, Gherkin in **English** (team decision) run by **pytest-bdd** + Playwright for Python in a real
  browser, one `.feature` per story and one scenario per criterion; **all 70 stories / 361 scenarios:
  317 pass, 44 `@manual`** (clock, AI, forced failures, real restore, empty system), traceability matrix
  `acceptance/TRACEABILITY.md` (regenerate with `python acceptance/traceability.py`); criterion 2.40.4 was
  corrected with the team (a "Conciliada" O.T. can still be annulled, as 2.39.1 and Step 5 say;
  US 2.40). The e2e/acceptance system shares a `backups` volume between API and worker
  (the restore test needs it). Next: alpha/beta sessions with the company (also the NFR-03-02 usability test) and a signed record; whether the company can lend
  users is still to confirm; include a short check in Safari on the company's Mac, with downloads (one unexplained WebKit failure). Backend today: 504 tests, 95 % line + branch coverage.
- **Real AI time (NFR-02-02):** the load tests simulate it. With the user's permission, send about 10
  synthetic questions to the production provider and check that each answer takes ≤ 3 s.
- **Repeat the load tests on the real server:** Carlos ran `smoke`, `normal` and `assistant` with the
  `small` preset on Oracle (passed, December 2026); the reference preset, `stress` and the real AI are
  still to be measured there.
- **Newman's vulnerable dependencies** (test tool, reported only): review when there is a new version.
- **Design patterns:** code and `docs/design-patterns/README.md` done (December 2026). NFR-05-01
  also asks to verify them in **code reviews**: the team must do and record them.
- **Deployment:** running on Oracle (see "No company server"). Still
  pending: reserve the public IP (DuckDNS points to it; if it changes, update DuckDNS); the
  database roles below; port 22 open to everybody; confirm the second A1 instance is not billed;
  automated agents must never test against production (one paired its own authenticator on the
  Superadministrador account in December 2026).
- **WhatsApp screenshots** (6c left them out): only if there is time, with a vision-capable model
  or OCR.
- **AI in production**: the deployed instance uses Carlos Cuervo's personal OpenCode Go plan
  (development and course demo only; the professor was asked to use it sparingly, and the real-AI
  load measurement was skipped for that reason); switch to a pay-as-you-go provider (OpenCode Zen
  or OpenRouter) before any real deployment. Current state: `docs/deployment-oracle.md`.
- **Production settings module:** done (`config/settings/prod.py`, audit N-01…N-03): refuses to
  start without its own keys, `DEBUG=False`, secure cookies, HSTS, no API docs; the prod image and
  `.env.prod` set `DJANGO_SETTINGS_MODULE=config.settings.prod`. Login passwords over 72 bytes are
  refused (400) before hashing.
- Security audit record: `docs/security-audits/2026-11-26.md` (Carlos Cuervo); keep its status
  table updated when an item is fixed.
- **Database roles (before any real deployment):** today Django connects as `imsi`, owner and
  superuser, who can disable the audit triggers. Split into an owner role used only by `migrate`
  and an application role (backend, worker, beat) that does not own the tables and has only
  `SELECT, INSERT` on `audit_entry` (no UPDATE / DELETE / TRUNCATE / ALTER). The restore (6b)
  creates, renames and drops databases: run it with the owner role (e.g. a separate worker). Migration `0003`
  (`REVOKE … FROM PUBLIC`) is harmless but does not provide this.
- Frontend bundle > 500 kB: split by route later.
- **Dispatch-date estimation options** (later): let the user choose the
  history window (fixed at 365 days today) and evaluate estimators besides the median.

## Environment notes

- Windows host; Docker Desktop with WSL 2. The repo path contains spaces and accents.
- Inside Docker, `.env` sets `DJANGO_SETTINGS_MODULE=config.settings.dev`; pytest overrides it.
- Raw SQL in migrations: avoid `%` (psycopg placeholder) or pass `params=None`.
