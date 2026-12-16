# IMSI Frontend

Single-page application (client-side rendering) of IMSI: the internal screens for the
Superadministrador, Administrador and Operador, and the public quotation portal (`/cotizar`).
Everything the user sees is in **Spanish**; code, comments and this file are in English.

## Stack

| Concern | Library |
|---|---|
| UI | React 19 + TypeScript, Tailwind CSS 4 |
| Build and dev server | Vite 7 |
| Routing | React Router 7 |
| Server state | TanStack Query 5 |
| Forms and validation | React Hook Form + Zod 4 |
| Tests | Vitest 5, React Testing Library, MSW 3 (mock API), jsdom |
| Lint | ESLint 9 (flat config, classic React hooks rules, no React Compiler) |

## Running it

**With Docker (normal way):** `docker compose up --build` from the repository root starts the frontend
at http://localhost:5173 together with the API (see the root `README.md`). The source folder is mounted,
so changes reload at once; `VITE_USE_POLLING=true` is set because Windows bind mounts do not send
file-change events into the container. After changing `package.json`:
`docker compose up --build -V frontend`.

**Without Docker:** with the API running on `localhost:8000`:

```bash
npm ci
npm run dev
```

The SPA calls relative URLs (`/api/...`). The Vite dev server proxies them to `VITE_API_PROXY_TARGET`
(default `http://localhost:8000`; in Docker `http://backend:8000`), so the browser and the API share one
origin and there is no CORS.

## Commands

| Command | What it does |
|---|---|
| `npm run dev` | Dev server with hot reload (port 5173). |
| `npm run lint` | ESLint, **0 warnings** allowed (CI fails otherwise). |
| `npm test` | All unit and component tests once. `npm run test:watch` keeps them running. |
| `npm run test:coverage` | Tests with coverage; fails below **70 % of lines** (see "Tests"). |
| `npm run typecheck` | TypeScript only. |
| `npm run build` | Type check + production build into `dist/`. |

Install new packages with **npm 11** (`npx npm@11 install <package>`): npm 10.9 crashes on vitest's
peer dependencies ("edgesOut"). `npm ci` works with either.

## Layout

```
src/
├── main.tsx              # Entry point. Its FIRST import must be shared/zodConfig (see "Security")
├── index.css             # Tailwind
├── app/
│   ├── router.tsx        # All routes and the permission each one needs
│   ├── guards.tsx        # SessionBootstrap (restores the session on load), RequireAuth, RequirePermission
│   ├── AppLayout.tsx     # Menu in groups (Operación, Datos maestros, Sistema; each entry only with its
│   │                     # permission), user and logout at its foot, page frame
│   ├── shortcuts.ts      # Keyboard shortcuts (?, /, N, [, ], G + letter)
│   ├── providers.tsx     # TanStack Query client
│   └── useActivityTracker.ts  # Reports real use so the 15-minute inactivity timeout is fair
├── pages/                # HomePage (Inicio) and NotFoundPage
├── features/<feature>/   # One folder per business feature: its pages, dialogs and api.ts
├── shared/
│   ├── api/http.ts       # The only HTTP client (token, refresh, errors, downloads, uploads)
│   ├── auth/session.ts   # Session state in memory, roles, permissions, useSession()
│   ├── forms/            # applyServerErrors: puts the API's field errors on the form
│   ├── calendar/         # Colombian business days and NonBusinessDayWarning
│   ├── ui/               # Button, TextField, Modal, ConfirmDialog, ReasonDialog, Menu (row ⋮), Badge,
│   │                     # Alert, SuggestInput (filters), SearchPicker (choose a record), BackButton
│   ├── format.ts         # Money (COP), dates and times in Bogotá
│   └── zodConfig.ts
└── test/                 # Test helpers (render.tsx, server.ts, setup.ts)
```

Each `features/<feature>/api.ts` holds the TypeScript types of its endpoints and the functions that
call them through `shared/api/http.ts`; the pages use them with TanStack Query.

## Screens

| Route | Menu entry | Permission | Feature folder |
|---|---|---|---|
| `/login` | (public) | none | `auth` |
| `/cotizar` | (public quotation portal, no account) | none | `quote-request` |
| `/` | Inicio | any signed-in user (each card needs its own permission) | `pages/HomePage` |
| `/catalogo` | Catálogo | `CATALOG_VIEW` | `products` |
| `/clientes`, `/clientes/:taxId` | Clientes | `CUSTOMER_MANAGE` | `customers` |
| `/cotizaciones`, `/cotizaciones/:quotationId` | Cotizaciones | `QUOTATION_MANAGE` | `quotations` |
| `/ordenes-trabajo`, `/ordenes-trabajo/:workOrderId` | Órdenes de trabajo | `WORK_ORDER_MANAGE` | `work-orders` |
| `/exportacion-odoo` | Exportación a Odoo | `EXPORT_QUEUE_MANAGE` | `export-queue` |
| `/historial-precios`, `/historial-precios/:importId` | Historial de precios | `PRICE_HISTORY_IMPORT` | `price-history` |
| `/respaldos` | Respaldos | `BACKUP_MANAGE` (the API also requires `BACKUP_RESTORE` to restore) | `backups` |
| `/informe-semanal` | (card on Inicio) | `REPORT_VIEW` | `reports` |
| `/bitacora` | Bitácora | `AUDIT_LOG_VIEW` | `audit-log` |
| `/cuentas` | Cuentas y permisos | `USER_MANAGE` | `users` |

The role → permission matrix is the backend's (`backend/modules/shared_kernel/domain/security.py`).
In the frontend, permissions **only hide** menu entries, routes and buttons; the backend enforces them
on every request. Every detail page (quotation, O.T., customer, WhatsApp review, weekly report) starts
with `BackButton`. The second login step sends the code at its sixth digit.

## Conventions

- **HTTP:** always go through `shared/api/http.ts` (`api.get/post/patch/delete`, `downloadFile`,
  `postAnonymousBlob`). It adds the Bearer token, sends `FormData` as multipart, turns error bodies
  (`{detail, errors, code}`) into `ApiError`, and on a 401 refreshes the token once (single-flight,
  serialized across tabs with the Web Locks API) before sending the user to `/login` with the reason.
  A 409 `REFRESH_CONFLICT` is retried once; a 429 on refresh is never a logout.
- **Session:** the access token lives **only in memory** (`shared/auth/session.ts`); the refresh token is
  an httpOnly cookie the code never sees. On page load `SessionBootstrap` restores the session with a
  refresh.
- **Protected files** (PDFs, Excel, backups) are downloaded with `downloadFile()` (token + blob), never
  with a plain link.
- **Forms:** React Hook Form + a Zod schema; API field errors go back to the form with
  `applyServerErrors`. Forms inside dialogs are created when the dialog opens, with `defaultValues`;
  never `reset()` them in an effect (it erases what the user types in the first milliseconds).
- **Lists** are paginated by the server (`Paginated<T>`: `count`, `page`, `page_size`, `total_pages`,
  `results`; at most 50 per page).
- **Dates and money** are formatted with `shared/format.ts` (Bogotá time, whole pesos).
- **Design system:** read [`docs/design-system/README.md`](../docs/design-system/README.md) before
  building a screen; `npm run dev` and open `/design-system.html` to see every component (development
  only, not in the build).
- **Colors and components:** only the design tokens of `src/index.css` (`brand` for primary buttons, `accent` blue for
  links and navigation, `danger`, `success`,
  `warning`, `info`, plus `slate` for neutrals), never a raw Tailwind palette; each meaning has one
  color in every screen and all pairs pass WCAG AA. Build screens with `shared/ui`: `Button`
  (`loading` while saving), `Modal` (closes with its X, Esc or a click outside; `dismissible={false}`
  while an action runs), `Alert` and `FieldError` (errors with an icon, linked to the field with
  `aria-describedby`), `Badge` (statuses: `*_TONES` maps in each `api.ts`), `Loading`, `Icon` and
  `showToast()` (a short confirmation after an action). Inputs use the `field` class. Animations are
  short and stop with `prefers-reduced-motion`. Buttons take an `icon` (or `iconEnd` for moving
  forward); reuse the icon the same action already has elsewhere. List filters and page use
  `useRememberedState`, so they survive opening a detail and coming back. Choosing a customer or a
  product while typing uses `SearchPicker` (`CustomerPicker`, `ProductPicker`): never ask for a full
  identifier and a "Buscar" button.
- **Texts:** Spanish for the user (labels, messages, status names such as "Conciliada"), English for
  everything else.

## Security

- The production image serves the built SPA with nginx and `nginx-security-headers.conf`
  (Content-Security-Policy without `unsafe-*`, X-Frame-Options, nosniff…). The Vite dev server does not
  send those headers.
- Because of that CSP, `shared/zodConfig.ts` (`jitless`) must stay the **first import** of `main.tsx`,
  and new external resources (fonts, scripts, images from other domains) are blocked: serve them from
  the app.

## Tests

- Unit and component tests live **next to the code** (`*.test.ts(x)`). Every request goes to MSW
  (`src/test/server.ts`); a test adds the handlers it needs with `server.use(...)`, and an unhandled
  request fails the test.
- Helpers in `src/test/render.tsx`: `renderPage()` (router + query client), `signIn(role)` with
  **synthetic** users (never real data), `testUser()` and `page()` to build a paginated answer.
- Tests run with `TZ=America/Bogota`, as in production.
- The 70 % line gate covers the shared code and the client logic (`src/shared`, `guards.tsx`, every
  `api.ts` and `format.ts`, the password rules). Screens are also tested end to end with Playwright
  (`e2e/`, including accessibility and the 1366 × 768 layout) and by the acceptance tests.
- Today (December 2026): **133 tests** in 24 files, **87.1 % of lines** of the gated scope (gate 70 %).
  The per-test timeout is 15 s: with coverage, the tests that type a whole form pass 5 s on slower
  machines.
- Reports: `reports/junit.xml` and `reports/coverage/` (git-ignored; published by the CI).

## Docker image

`Dockerfile` has three targets: `dev` (Vite dev server, used by `docker-compose.yml`), `build` (runs
`npm run build`) and `web` (nginx with the built `dist/` and the security headers, used by the browser,
security and load test environments, by production and by the laptop plan B). The nginx configuration that proxies `/api/`
is mounted by each Compose file.
