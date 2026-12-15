# Docker in IMSI

Everything IMSI runs, from a developer's laptop to the production server and every test suite, is
built from the **same two Dockerfiles** and started with **Docker Compose**. This guide explains the
images, every Compose file, how they combine, and how production works. For the commands of each
test suite see [`docs/testing/README.md`](../testing/README.md); for the production record see
[`docs/deployment-oracle.md`](../deployment-oracle.md).

## 1. The pieces of IMSI

| Service | Image | What it does |
|---|---|---|
| `db` | `postgres:16-alpine` | The database. Backups use `pg_dump` 16, so the client and the server have the same major version |
| `redis` | `redis:7-alpine` | Celery's queue, the cache (rate-limit counters, AI price cache) and the maintenance flag of a restore |
| `backend` | `imsi-backend:<tag>` (backend `Dockerfile`) | The Django API: `runserver` in development, **Gunicorn** in production |
| `worker` | same image | Celery worker: emails, backups, restores, the AI reading of WhatsApp chats |
| `beat` | same image | Celery Beat, the clock: backup check every 15 minutes (18:00 Bogotá), integrity check on Sundays, weekly report on Mondays |
| `frontend` | frontend `Dockerfile` | Development: the Vite dev server. Production and tests: **nginx** with the built SPA, proxying `/api/` to the backend |
| `mailpit` | `axllent/mailpit` | A fake mailbox that keeps every email (development, tests, plan B) |
| `caddy` | `caddy:2-alpine` | Production only: HTTPS with Let's Encrypt, HSTS, the only service open to the internet |

The backend, the worker and beat are **one image with three commands**: the code is the same, only
the process started changes.

## 2. The images

### Backend (`backend/Dockerfile`)

| Target | Base | Contents | Used by |
|---|---|---|---|
| `base` | `python:3.12-slim` | `postgresql-client-16` (from the PostgreSQL apt repository, same major as the server), `xdelta3` (differential backups), user `appuser` (uid 1000), folder `/backups` | the two below |
| `dev` | `base` | `requirements/dev.txt` (runtime **plus** pytest, ruff, import-linter…). Compose mounts the code at `/app`, so changes reload without rebuilding | development, CI tests, API/browser/acceptance/security/load environments |
| `prod` | `base` | `requirements/base.txt` only; the code is **copied into** the image; `DJANGO_SETTINGS_MODULE=config.settings.prod`; runs as `appuser` | production (`imsi-backend:prod`) and plan B (`imsi-backend:fallback`) |

Each environment tags its own image (`imsi-backend:dev`, `:prod`, `:fallback`): building one never
replaces another on the same machine (it happened once on the server, see the deployment record).

### Frontend (`frontend/Dockerfile`)

| Target | Base | Contents | Used by |
|---|---|---|---|
| `dev` | `node:22-alpine` | `npm ci` and the Vite dev server on port 5173 with hot reload | development |
| `build` | `dev` | `npm run build` (type check + production bundle in `dist/`) | only to produce the next one |
| `web` | `nginx:1.28-alpine` | `dist/` + `nginx-security-headers.conf` (CSP without `unsafe-*`, X-Frame-Options, nosniff…) | production, plan B and every test environment |

The `web` image does not contain the nginx site: each Compose file mounts `e2e/nginx.conf`, which
serves the SPA (any unknown path → `index.html`) and proxies `/api/` to `backend:8000`, so the
browser sees **one origin** and there is no CORS.

### Test images

| Image | Used for |
|---|---|
| `e2e/Dockerfile` (`mcr.microsoft.com/playwright:v1.65.0-noble`) | Browser tests (Chromium, Firefox, WebKit) |
| `acceptance/Dockerfile` | Gherkin acceptance tests (pytest-bdd + Playwright for Python) |
| `load/Dockerfile` | Locust and the simulated AI |
| `zricethezav/gitleaks`, `python:3.12-slim`, `node:22-alpine`, `ghcr.io/zaproxy/zaproxy` | Security checks |
| `api-tests/postman/Dockerfile` (Newman) and `api-tests/schemathesis/Dockerfile` | API tests |

## 3. The Compose files

| File | Project | Purpose | Used alone? |
|---|---|---|---|
| `docker-compose.yml` | `imsi` | **Development** on a laptop | yes |
| `docker-compose.prod.yml` | `imsi-prod` | **Production** override | on top of `docker-compose.yml` |
| `docker-compose.fallback.yml` | `imsi-fallback` | **Plan B**: the production images on a team laptop | on top of `docker-compose.yml` |
| `docker-compose.api-tests.yml` | `imsi-api-tests` | API tests (Newman, Schemathesis) | yes |
| `docker-compose.e2e.yml` | `imsi-e2e` | Browser tests: the whole system, disposable | yes |
| `docker-compose.acceptance.yml` | (imsi-e2e) | Acceptance tests | on top of `docker-compose.e2e.yml` |
| `docker-compose.security.yml` | `imsi-security` | Security checks and ZAP | on top of `docker-compose.e2e.yml` |
| `docker-compose.load.yml` | `imsi-load` | Load, stress and volume tests | on top of `docker-compose.e2e.yml` |

**Why different project names:** Compose names containers, networks and volumes after the project.
With different names, the development database, the production database, the plan B database and
the tests' databases can never be mixed up, even on the same computer.

**How overrides work:** `-f a.yml -f b.yml` merges both files; `b` adds or replaces keys of `a`.
`!override` replaces a whole list (for example the published ports, or the env files) instead of
appending to it; `!reset` removes a key.

### 3.1 Development: `docker-compose.yml`

```bash
cp .env.example .env          # first time
docker compose up --build     # first time, or after changing dependencies
docker compose up             # every other time
```

| Service | Port | Notes |
|---|---|---|
| frontend | http://localhost:5173 | Vite with hot reload; `VITE_USE_POLLING=true` because Windows bind mounts do not send file events |
| backend | http://localhost:8000 | `migrate` then `runserver`; the code is mounted, so Django reloads by itself |
| mailpit | http://localhost:8025 | Every email sent in development |
| db | `localhost:5432` (configurable) | Volume `pgdata`: survives `docker compose down` |
| worker, beat | — | **Do not reload**: `docker compose restart worker beat` after changing tasks |

Volumes: `pgdata` (database) and `backups` (encrypted backups). `docker compose down -v` deletes
both. Settings: `config.settings.dev` (from `.env`).

### 3.2 Production: `docker-compose.prod.yml`

Used on the Oracle Cloud server (ARM, Ubuntu 24.04), at **https://imsi-escolares.duckdns.org**:

```bash
docker compose --env-file .env.prod -f docker-compose.yml -f docker-compose.prod.yml -p imsi-prod \
  up -d --build db redis backend worker beat frontend mailpit caddy
docker restart imsi-prod-frontend-1   # nginx must look up the new backend
```

```
Internet ──443 HTTPS──▶ caddy ──▶ frontend (nginx, built SPA) ──/api/──▶ backend (Gunicorn)
   │ 80 → 308 to HTTPS    │                                               ├─ db (PostgreSQL 16)
                     Let's Encrypt                                        ├─ redis ── worker + beat (Celery)
                     certificate, HSTS                                    └─ Gmail SMTP (emails)
```

What the override changes, service by service:

| Service | Change in production |
|---|---|
| backend, worker, beat | Image `imsi-backend:prod` (target `prod`: code inside, no test tools), env file `.env.prod` only, no code mount (only the `backups` volume). The backend runs `migrate` and then **Gunicorn** (`backend/gunicorn.conf.py`: 2 processes × 32 threads) with `NUM_PROXIES=2` (Caddy + nginx: the real client IP for rate limits and the activity log) and a pool of 32 database connections; worker and beat have no pool |
| frontend | Target `web` (nginx + built SPA + security headers) with `e2e/nginx.conf`; no published port |
| db, redis, mailpit | No published ports: only the other containers reach them |
| caddy (new) | Ports 80 and 443. Reads `Caddyfile`: certificate for `SITE_ADDRESS` (profile `ACME_PROFILE`: `classic`, 90 days, for a domain; `shortlived` only for a bare IP), `Strict-Transport-Security` on every answer, compression, 404 for `/api/docs`, `/api/redoc` and `/api/schema`. Its certificates live in the `caddy_data` volume |

**Configuration (`.env.prod`, only on the server, mode 600, ignored by git):** template
[`.env.prod.example`](../../.env.prod.example). `config.settings.prod` refuses to start without
`DJANGO_SECRET_KEY` (long and random), `JWT_SIGNING_KEY`, `TOTP_ENCRYPTION_KEY`,
`BACKUP_ENCRYPTION_KEY`, `POSTGRES_PASSWORD`, `DJANGO_ALLOWED_HOSTS` and `FRONTEND_URL`; it sets
`DEBUG=False`, secure cookies, HSTS, the HTTPS redirect behind the proxy and removes the API
documentation. Email: Gmail SMTP with an app password (`~/imsi-set-email.sh` on the server); AI:
`~/imsi-set-ai.sh`. Both ask for the secret without showing it.

**Updating:** `git pull`, then the `up -d --build` above. Three lessons of the first deployments:
restart nginx after recreating the backend (it looks the backend up only once, when it starts),
recreate Caddy after changing the `Caddyfile` (`up -d --force-recreate caddy`), and keep a
`pg_dump` before risky changes.

### 3.3 Plan B: `docker-compose.fallback.yml`

The production images on a team laptop, in case the server fails during a presentation:
`.\fallback\run.ps1 start` (see [`fallback/README.md`](../../fallback/README.md)). Differences with
production: its own secrets (`.env.fallback`, generated the first time), synthetic demo data
(`manage.py seed_demo`), no Caddy (http://localhost:8080, emails at http://localhost:8026), ports
bound to `127.0.0.1`, and an optional Cloudflare Quick Tunnel (`run.ps1 tunnel`) for a temporary
public HTTPS address.

### 3.4 Test environments

All of them are **disposable**: no `.env`, no published ports, the database in memory (`tmpfs`),
synthetic accounts with random passwords, no AI provider. Always start with `down -v`.

| File | What it starts | Tests |
|---|---|---|
| `docker-compose.api-tests.yml` | db, redis, `seed` (migrations + one account per tool), backend (`runserver`), `newman`, `schemathesis`; no worker (emails stay queued) | Newman and Schemathesis against the real API |
| `docker-compose.e2e.yml` | The **whole** system: db, redis, mailpit, seed, backend, worker, `web` (nginx + SPA) and `playwright`, which shares nginx's network to open `http://localhost:8080` (a secure context) | Browser, accessibility and screen-size tests |
| `+ docker-compose.acceptance.yml` | The e2e system + the `acceptance` runner | Gherkin acceptance (all 70 user stories) |
| `+ docker-compose.security.yml` | The e2e system + gitleaks, Bandit/pip-audit, npm audit and ZAP (on nginx's network) | Security. **Never point ZAP at another system** |
| `+ docker-compose.load.yml` | The e2e system with Gunicorn, CPU and memory limits of a real server (`cpuset`, `mem_limit`), the database on disk, Locust and a simulated AI outside those limits | Load, stress and volume (`python load/run.py <scenario>`). **Never point Locust at another system** |

Rate limits and the 5-minute token are relaxed only in these environments (one address sends
thousands of requests); pytest tests the real ones.

## 4. Continuous integration

`.github/workflows/ci.yml` builds the same images on every push and pull request: the backend and
frontend jobs run directly on the runner (with PostgreSQL 16 and Redis as services), and the
`api`, `e2e`, `load` and `security` jobs start their Compose environment. A transient error while
pulling an image (`failed to solve: … EOF`) is the network of GitHub, not IMSI: re-run the job.

## 5. Everyday commands

| Action | Command |
|---|---|
| Start development | `docker compose up` |
| Logs of one service | `docker compose logs -f backend` |
| Shell in the backend | `docker compose exec backend sh` |
| Backend tests | `docker compose exec backend pytest --cov` |
| Rebuild after changing dependencies | `docker compose up --build` (frontend: `docker compose up --build -V frontend`) |
| Delete the development data | `docker compose down -v` |
| Production status (on the server) | `docker compose --env-file .env.prod -f docker-compose.yml -f docker-compose.prod.yml -p imsi-prod ps` |
| Plan B | `.\fallback\run.ps1 start \| admin \| tunnel \| status \| stop \| reset` |
| Free disk space | `docker system df`, then `docker image prune` (never `volume prune` on the server: it deletes data) |

## 6. Rules

- Never commit `.env`, `.env.prod` or `.env.fallback`: only the `*.example` templates.
- Never copy the production database to a laptop or a test environment.
- Never point ZAP or Locust at the production server or any system that is not a disposable one.
- Automated agents never test against production.
