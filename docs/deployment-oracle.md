# Oracle VM deployment (IMSI)

**This repository is public: no secrets, no `.env` values, no private key
paths and no ephemeral public IPs belong in this file.**

Current state of the deployment (updated 2026-12-15). How it got here (first
mount on a bare IP, Mailpit, the empty AI key…) is in the Git history of this
file.

## 1. Overview

- **URL:** https://imsi-escolares.duckdns.org (free DuckDNS name pointing to
  the instance's public IP). Public quotation portal at `/cotizar`.
- **Machine:** Oracle Cloud `VM.Standard.A1.Flex` (`imsi-billing-test`),
  2 OCPU ARM (`aarch64`) / 12 GB, Ubuntu 24.04, 50 GB boot volume, Bogotá
  region, 2 GB swap file, Docker Engine + Compose plugin from Docker's apt
  repository. A systemd timer (every 5 minutes) does a little real work so
  Oracle does not reclaim the instance as idle.
- **Stacks on the instance:** production `imsi-prod` (`docker-compose.yml` +
  `docker-compose.prod.yml`, own volumes and network) and the development
  stack `imsi` with synthetic data only. Repository at `~/imsi`, branch
  `feat/first-release`.

```mermaid
flowchart LR
    U[Browser] -->|HTTPS 443, HTTP 80 → 308| C[Caddy: Let's Encrypt, HSTS]
    C --> F[nginx: built SPA + /api/ proxy]
    F --> B[Gunicorn + Django, config.settings.prod]
    B --> DB[(PostgreSQL 16, prod volume)]
    B --> R[(Redis)]
    B --> AI[AI provider]
    R --> W[Celery worker and beat]
    W --> DB
    W --> M[Gmail SMTP]
    W --> AI
```

## 2. Configuration

- **HTTPS:** Caddy with a 90-day Let's Encrypt certificate
  (`ACME_PROFILE=classic`; `shortlived` is only for a bare IP), HTTP → HTTPS
  308, HSTS on every answer, CSP and the other headers of
  `frontend/nginx-security-headers.conf`.
- **Settings:** `config.settings.prod`: refuses to start without independent
  `DJANGO_SECRET_KEY`, `JWT_SIGNING_KEY`, `TOTP_ENCRYPTION_KEY`,
  `BACKUP_ENCRYPTION_KEY`, `POSTGRES_PASSWORD`, `DJANGO_ALLOWED_HOSTS` and
  `FRONTEND_URL`; `DEBUG=False`, secure cookies, `CSRF_TRUSTED_ORIGINS`, API
  docs (`/api/docs/`, `/api/redoc/`, `/api/schema/`) absent (404, also blocked
  at Caddy). Login passwords over 72 bytes answer 400.
- **Images:** backend, worker and beat use the Dockerfile `prod` stage, tagged
  `imsi-backend:prod` (runtime dependencies only, code inside the image);
  the frontend uses the `web` stage (built SPA) with the SPA + `/api/` nginx
  configuration (same origin, no CORS). Only Caddy publishes ports (80/443).
- **Proxies and pool:** `NUM_PROXIES=2` (Caddy + nginx), so rate limits and
  the activity log see the real client IP. Gunicorn pool
  `DB_POOL_MAX_SIZE=32` (= threads) in the backend only; worker and beat 0.
- **Domain:** `.env.prod` sets `SITE_ADDRESS`, `FRONTEND_URL=https://<domain>`
  and `DJANGO_ALLOWED_HOSTS=<domain>,backend`. The public IP is still
  ephemeral: if it changes, update DuckDNS.
- **Email:** real, through the Gmail SMTP of the project account
  `imsi4project@gmail.com` (app password, 2-Step Verification on; set with
  `~/imsi-set-email.sh`, which asks for the password without showing it and
  sends a test email). Mailpit still runs but receives nothing. Messages from
  a new sender may land in spam.
- **AI provider:** configured and working, with the personal OpenCode Go plan
  of Carlos Cuervo (development and course demo only, see CLAUDE.md). Every
  free-text proposal in `/cotizar`, every AI price estimate for products
  without history (cached 6 hours per product) and every WhatsApp chat import
  spends its quota, so keep that usage low. A pay-as-you-go provider
  (OpenCode Zen or OpenRouter) is required before real use.
- **Accounts:** the production database has Superadministrador accounts,
  among them one for the course professor (final evaluation, December 2026).
  Never record passwords here.

## 3. Secrets and access

- Secrets live only in the server's `/home/ubuntu/imsi/.env.prod` (mode 600,
  generated on the server, never printed or committed; template
  `.env.prod.example`, which lists every variable and the commands that
  generate them). `.env` and `.env.prod` are ignored by git.
- Hand them to teammates through a password manager or another out-of-band
  channel. A value ever committed to this public repository is compromised:
  rotate it (deleting the commit is not enough).
- SSH is key-only; each team member adds their own public key to
  `authorized_keys`. Private keys never enter git.
- The shared VCN security list opens TCP/22, 80 and 443 to `0.0.0.0/0`
  (it is shared with another VM of the operator).

## 4. Operating the server

Update to the latest release:

```bash
cd ~/imsi && git fetch && git checkout feat/first-release && git pull
# compare .env.prod with .env.prod.example (new required variables)
docker compose --env-file .env.prod -f docker-compose.yml -f docker-compose.prod.yml \
  -p imsi-prod up -d --build db redis backend worker beat frontend mailpit caddy
docker restart imsi-prod-frontend-1   # nginx must look up the new backend
```

Stop production only (the development stack keeps running):

```bash
docker compose --env-file .env.prod -f docker-compose.yml -f docker-compose.prod.yml \
  -p imsi-prod down
```

Things to remember:

- The production backend image must keep its own tag (`imsi-backend:prod`);
  with `imsi-backend:dev` it replaces the development stack's image.
- nginx resolves `backend` only when it starts: after recreating the
  backend, restart the frontend or the API answers 502. Caddy only reads a
  new `Caddyfile` when recreated (`up -d --force-recreate caddy`).
- After updating, check: `/api/health/` 200, HSTS and CSP on the SPA,
  `/api/docs/` 404, HTTP → HTTPS 308, and that the activity log records the
  real client IP.
- Before an update that touches data, keep a `pg_dump` of the production
  database on the server (never copy it to a laptop).
- Automated agents must never test against this instance: in December 2026
  one logged in as a Superadministrador and paired its own authenticator.
  Tests go to the disposable stacks.
- Plan B (the same release on a laptop): `fallback/README.md`.

## 5. Checks and measurements on this instance

| Check | Result |
|---|---|
| `manage.py check --deploy` with prod settings | 0 errors; warnings: no CSRF middleware (by design: Bearer tokens, SameSite=Strict refresh cookie) and no HSTS preload |
| HTTPS, HSTS, CSP, HTTP → HTTPS 308, API docs 404, password > 72 bytes → 400 | OK (NFR-01-01) |
| `NUM_PROXIES=2`: real client IP in the activity log | OK |
| Load `smoke`, preset `small` | PASSED, p95 ≤ 59 ms except the simulated AI (~2 s) |
| Load `normal` 5 min `--enforce` (NFR-02-01) | PASSED, aggregated p95 46 ms (limit 2,000 ms) |
| Load `assistant` 3 min `--enforce` (NFR-02-02) | PASSED, simulated AI proposal p95 2,036 ms (limit 3,000 ms) |

The load tests ran on 2026-12-13 with the `small` preset (IMSI pinned to 1
CPU, Locust to the other): `load/run.py` normally refuses a 2-core host, so
its guard was relaxed only on the server copy. Zero errors and the data checks
passed; memory peaked at 65 % of the worker's limit. The AI was simulated, not
the real provider (its quota is Carlos Cuervo's). Not measured here: the
`reference` preset, `growth`, `stress`, `queries`, `restore` and browser
screens; the reference results are the ones in `docs/testing/test-plan.md`.

## 6. Pending

- Reserve the public IP (or update DuckDNS whenever it changes).
- Separate database roles (owner for `migrate`, application role without
  UPDATE / DELETE / TRUNCATE on `audit_entry`), see CLAUDE.md.
- Restrict port 22 to known addresses or use Tailscale only.
- Billing: confirm that this second A1 instance is not charged. Oracle's own
  pages disagree on the free allowance (2 OCPU / 12 GB or 4 OCPU / 24 GB per
  tenancy). The root compartment has a US$1/month budget with an email alert
  at 1 % of actual spend (alerts are checked every 24 h and do not stop
  anything).
- Load tests with the `reference` preset, `stress` and the real AI time
  (about 10 synthetic questions, each ≤ 3 s, with permission).
- A pay-as-you-go AI provider before real use.
- Alpha/beta acceptance with the company.
