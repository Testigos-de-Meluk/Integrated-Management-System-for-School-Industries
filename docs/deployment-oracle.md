# Oracle VM deployment notes (IMSI test instance)

Written 2026-12-13 from measurements taken live on the tenancy. Everything
below was verified in this session unless marked as an assumption or
community report. **This repository is public: no secrets, no `.env` values,
no private key paths and no ephemeral public IPs belong in this file.**

## 1. Always Free Ampere A1 limits (verified, with one open contradiction)

- The official announcement (2026-07-21, edited 2026-08-24) cut **Always Free
  tenancies** to **2 OCPU / 12 GB total**, i.e. 1,500 OCPU-hours and
  9,000 GB-hours per month, down from 4 OCPU / 24 GB.
- The Always Free resources doc currently says all tenancies get the first
  1,500 / 9,000 hours free.
- The Arm compute doc says **all tenancies, including paid and trial
  accounts, get the first 3,000 OCPU-hours and 18,000 GB-hours free**.
  The two official pages contradict each other; Oracle support answers
  have been reported as conflicting too.
- Community evidence (anecdotal, Dec 2026): several PAYG users report
  running 4 OCPU / 24 GB total across instances for months with zero
  compute charges; one measured report covers Aug 2026. Others say new
  PAYG tenancies are capped at 2/12. **Conclusion for a PAYG tenancy:
  4 OCPU / 24 GB free is plausible but not confirmed by a single
  consistent official source.** Measure before trusting it (section 3).
- This tenancy is PAYG. Measured service limits (SDK, 2026-12-13):
  `standard-a1-core-count` available 248 / used 2; memory available
  1654 / used 12. Service limits do not block provisioning; the free-hours
  allowance is separate metering.

## 2. Existing VM (agent host, do not disturb)

- `VM.Standard.A1.Flex`, **2 OCPU / 12 GB**, ARM (`aarch64`), 96 GB disk
  (58 GB free when measured), no swap, uptime 122 days at measurement.
- No Docker installed originally. It stays “active” through real work:
  Hermes/Kiro gateways run 24/7 plus cron jobs every 5–10 minutes.
  No dedicated anti-reclaim ping script was found on it.
- Oracle may reclaim idle Always Free instances: over a 7-day window,
  p95 CPU < 20 %, network < 20 % and (A1 only) memory < 20 % (official
  docs). Real scheduled work is what keeps this VM above that.

## 3. Billing guard (set before creating the test instance)

- Existing root-compartment budget: **US$1/month** (only one budget per
  compartment is allowed, so it was reused).
- Alert rule added: `ACTUAL` at **1 % of the budget (~US$0.01)**, by email.
  Budgets are soft limits: alerts are evaluated every 24 hours and never
  stop resources by themselves.
- Worst-case math (secondary price list figures, US$0.01/OCPU-hour +
  US$0.0015/GB-hour — *assumption*): a second 2 OCPU/12 GB instance costs
  ~US$0.038/h if fully billed (~US$0.91/day, ~US$28/month). With the alert
  above, detection happens within a day, so a test gone wrong costs
  roughly US$1–3 before termination.

## 4. New IMSI instance (`imsi-billing-test`)

Recreated once with SSH access (the first attempt had no key and no public
IP, so it could not be configured; it was terminated with its boot volume
deleted). Current shape:

- `VM.Standard.A1.Flex`, **2 OCPU / 12 GB**, Ubuntu 24.04 ARM64,
  50 GB boot volume, in the existing public subnet of the operator’s VCN
  (Bogotá region, single availability domain in this tenancy).
- Ephemeral public IP assigned (not recorded here on purpose: it changes
  if the instance is terminated; read it from the console).
- SSH key-only access. **Each team member must add their own public key**
  (launch metadata or `authorized_keys`); private keys never enter git.
- Recreation path if terminated: console/SDK launch with the same shape,
  image, 50 GB boot and the operator’s public key. Termination must also
  delete the boot volume to release the 200 GB Always Free block quota.

## 5. Server preparation done (2026-12-13)

- Swap file 2 GB (persisted in fstab).
- Docker Engine + Compose plugin from Docker’s official apt repository
  (ARM64). Service active.
- Keepalive (anti-reclaim heartbeat), systemd timer every 5 minutes:
  `curl` to oracle.com and github.com, ~10 s of CPU hashing, timestamped
  line in `~/keepalive.log`. It reduces idle-detection risk; the real
  guarantee is IMSI’s own load once deployed.
- Repository cloned at `~/imsi`, branch `feat/first-release`
  (at `bcb9d0d` when written).
- `.env` created from `.env.example`: **development placeholders only**.
- `docker compose config` validates. **The production deployment is not
  done**: there is no `config/settings/prod.py` yet (see CLAUDE.md
  pending items), so the dev stack below is a smoke test, not a release.

## 6. Credentials policy (public repository)

- `.env` is gitignored (line 151 of `.gitignore`) and must **never** be
  committed, pasted into issues, or included in attachments.
- Generate real secrets **on the server only** (database password, Django
  secret key, JWT/TOTP/backup encryption keys — see the pending
  `prod.py` item in CLAUDE.md: today they are derived from `SECRET_KEY`).
- Hand them to the team through a password manager or another
  out-of-band secure channel, never through git.
- If a value is ever committed to this public repo, treat it as
  compromised and rotate it immediately; deleting the commit is not
  enough (clones and scrapers keep copies).

## 7. Smoke test (dev stack, synthetic data only)

`docker compose up -d --build` on the instance: backend, worker, beat,
frontend, db (healthy), redis (healthy), mailpit. Measured in idle:

- `GET /api/health/` → `{"status":"ok","database":"ok","redis":"ok"}`,
  ~12 ms on localhost; frontend HTTP 200 (~5 ms localhost).
- Host load average 0.22; RAM 1.2 GiB used of 11 GiB, swap untouched;
  disk 7.6 GB of 48 GB. Whole stack ~570 MB RAM; backend ~164 MB,
  worker ~172 MB, frontend ~101 MB.
- Access is by SSH tunnel only (the security list only opens port 22):
  forward 5173/8000 over SSH. First user via `create_superadmin`
  (see repo README). **No real company data on this dev stack.**

## 8. Load tests on this instance (2026-12-13)

`load/run.py` refuses to run here by design (it requires host CPUs ≥
server preset + 2 for the generator; a 2-core VM cannot host the
`reference` preset). Only the server copy’s guard was relaxed and the
`small` preset was used (IMSI pinned to 1 CPU, Locust to the other).
The dev stack stayed up idle (rule gate blocked stopping it), so
contention was minor and against the results. Reports on the server:
`/home/ubuntu/imsi/load/reports/`.

| Scenario | Result | Key numbers |
|---|---|---|
| `smoke --server small` | PASSED | p95 ≤ 59 ms everywhere except simulated AI (~2,026 ms, simulated 2 s) |
| `normal --minutes 5 --enforce` (NFR-02-01) | PASSED | Aggregated p95 **46 ms** (limit 2,000 ms); worst endpoint p95 57 ms; CPU avg 16 % of the 1-CPU preset, max 75 % |
| `assistant --minutes 3 --enforce` (NFR-02-02) | PASSED | Simulated AI proposal p95 2,036 ms (limit 3,000 ms); rest ≤ 159 ms; CPU avg 32 %, peaks at 100 % of the preset |

Memory peaks (all scenarios): worker 65 % of its preset limit (highest),
backend 38–42 %. Zero errors; data checks passed.

Caveats: `small` preset ≠ `reference`; generator had 1 core instead of 2
(not extrapolable to the `stress` scenario); AI was simulated, not the
real provider; browser screens (`--screens`) not measured. Not run:
`growth`, `stress`, `queries` (millions), `restore`. The reproducible
reference run remains the one from a ≥4-core host (see
`docs/testing/test-plan.md`).

## 9. Security notes

- The VCN’s default security list already had TCP/22 open to `0.0.0.0/0`
  before this instance existed (it is shared with the agent VM).
  It was not added for IMSI. **Open decision for the operator:**
  restrict it to a known source CIDR, or drop the public rule and use
  Tailscale only (the IMSI instance would need Tailscale installed).
  Key-only SSH mitigates, but does not remove, the exposure.
- IMSI application ports are not reachable from the internet (only 22
  is open); use SSH tunnels until the production reverse proxy exists.

## 10. Pending before a real deployment

From CLAUDE.md “Pending items”: production settings module, separate
database roles, production Compose (built frontend, reverse proxy with
HTTPS/HSTS, Gunicorn pool), real email account, paid AI provider,
Azure-vs-this-VM decision, alpha/beta acceptance with the company,
real-provider AI timing (~10 synthetic questions ≤ 3 s), and repeating
the load tests on the reference preset from a suitable host. Until
then, this instance is a test/smoke environment with synthetic data.

## 11. Production mount on this instance (2026-12-13)

How it works, end to end:

```mermaid
flowchart LR
    U[Browser / team] -->|HTTPS 443| C[Caddy proxy]
    U -->|HTTP 80| C
    C -->|docs paths: 404| X[blocked]
    C --> F[nginx: built SPA + /api/ proxy]
    F --> B[Gunicorn + Django prod settings]
    B --> DB[(PostgreSQL prod volume)]
    B --> R[(Redis)]
    B --> W[Celery worker / beat]
    W --> M[Mailpit for now]
```

- **URL:** `https://<public IP>` (ephemeral; read it from the console).
  Caddy terminates TLS. For a bare IP, Let’s Encrypt only issues
  certificates under its `shortlived` profile (~6 days, auto-renewed by
  Caddy); the Caddyfile sets that profile explicitly plus `default_sni`,
  because browsers send no server name for IP addresses. HTTP redirects
  to HTTPS (308). To move to a domain later: point DNS to the instance,
  set `SITE_ADDRESS=<domain>` and `FRONTEND_URL=https://<domain>` in
  `.env.prod`, recreate `caddy` and the backend/worker; nothing else
  changes.
- **Production settings** (`backend/config/settings/prod.py`, this
  branch): refuses to start without independent `DJANGO_SECRET_KEY`,
  `JWT_SIGNING_KEY`, `TOTP_ENCRYPTION_KEY` and `BACKUP_ENCRYPTION_KEY`;
  `DEBUG=False`; secure cookies; HSTS + proxy SSL header. The API docs
  (`/api/docs/`, `/api/redoc/`, `/api/schema/`) are hidden at the proxy
  (404) and, since section 13, also absent from Django’s URLconf.
- **Secrets** were generated *on the server* into
  `/home/ubuntu/imsi/.env.prod` (mode 600, never printed, never
  committed): fresh `DJANGO_SECRET_KEY`, `JWT_SIGNING_KEY`, Fernet
  `TOTP_ENCRYPTION_KEY`, base64 `BACKUP_ENCRYPTION_KEY` and a new
  `POSTGRES_PASSWORD` for the prod project’s own database volume.
  `.env.prod` is the file to hand to teammates out-of-band (like `.env`).
- **Compose:** `docker-compose.prod.yml` overlays the dev compose as
  project `imsi-prod` (separate volumes/network from the dev stack):
  backend/worker/beat use Gunicorn/Celery commands on the image built
  from the Dockerfile `prod` stage (since section 13; it was `dev`), frontend uses the `web`
  stage (built SPA, security headers) with the e2e nginx config
  (SPA fallback + `/api/` proxy, same origin, no CORS), Caddy publishes
  80/443, db/redis/mailpit publish nothing.
  Up: `docker compose --env-file .env.prod -f docker-compose.yml
  -f docker-compose.prod.yml -p imsi-prod up -d --build db redis
  backend worker beat frontend mailpit caddy`.
  Stop/rollback of production only:
  `docker compose --env-file .env.prod -f docker-compose.yml
  -f docker-compose.prod.yml -p imsi-prod down`
  (the dev stack `imsi` keeps running untouched).
- **Security list:** TCP/80 and TCP/443 were added to the shared VCN
  security list (same list as section 9, source `0.0.0.0/0`). This also
  opens 80/443 on the agent VM’s public IP (nothing listens there
  publicly today). Restricting it is still the open decision from
  section 9.
- **Email — still not real.** `.env.prod` points `EMAIL_HOST=mailpit`
  (internal capture only), because no SMTP provider account exists yet.
  To go live, create the provider account (e.g. Resend), verify a
  sender domain, and set `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_USE_TLS`,
  `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD` and `DEFAULT_FROM_EMAIL` in
  `.env.prod`, then recreate backend/worker/beat and remove `mailpit`
  from the `up` list. No code change is needed: Django’s SMTP backend
  reads those variables (see `backend/config/settings/base.py`).
- **AI provider:** `LLM_API_KEY` is empty in `.env.prod`, so AI features
  stay off (statistics-only prices) until a production key is set there.

## 12. Tests performed on this instance (2026-12-13)

| Test | Where | Result |
|---|---|---|
| Inventory: cores/RAM/disk/uptime, Docker presence | SSH read-only | 2 OCPU ARM, 11 GiB, 58 GB free, no Docker (before setup) |
| Dev stack smoke: build + `up`, `/api/health/`, frontend | Instance | 7/7 containers up; health ok; frontend 200 |
| Idle resources with dev stack up | `docker stats` | Load 0.22; RAM 1.2/11 GiB; stack ~570 MB; disk 17 % |
| Load `smoke` (`small`) | Section 8 | PASSED |
| Load `normal` 5 min, `--enforce` | Section 8 | PASSED (aggregated p95 46 ms) |
| Load `assistant` 3 min, `--enforce` | Section 8 | PASSED (simulated AI p95 2,036 ms vs 3,000 ms limit) |
| Prod compose merge validation | `docker compose config -q` | OK (after fixing the backend image target to the Dockerfile `dev` stage, the only stage with dependencies) |
| Django deploy check (prod settings) | `manage.py check --deploy` in prod backend | 0 errors; 2 warnings: CSRF middleware not enabled in base settings (pre-existing repo configuration), HSTS preload not set (not applicable to an IP) |
| HTTPS through Caddy (IP certificate) | From operator PC | `GET /api/health/` 200 in 0.47 s, valid public certificate |
| API docs hidden in production | Through Caddy | `/api/docs/` → 404 |
| HTTP → HTTPS redirect | Through Caddy | 308 to `https://<IP>/` |
| Dev stack unaffected by prod mount | Both projects on same host | Dev backend health still ok after prod came up |

Not tested here: real SMTP delivery (no provider account yet), a named
domain (only the IP URL), login flow with a real user on the prod
database (no superadmin was created there, to avoid printing its
one-time password), browser screens under load (`--screens`),
`growth`/`stress`/`queries`/`restore` scenarios, real AI provider
timing, and the alpha/beta acceptance with the company. Known leftover
from the prod checklist: cap login passwords at 72 bytes (bcrypt) in
the authentication login path — new-password policy already caps it,
and the prod database starts empty, so no account can hit it today.

## 13. Integration into `feat/first-release` (2026-12-13)

Only the deployment files of the `carlos` branch were brought (its older
quotation email change was left out: `feat/first-release` already sends
that PDF from its own observer). Changes made while integrating:

- `prod.py` also requires `POSTGRES_PASSWORD`, `DJANGO_ALLOWED_HOSTS` and
  `FRONTEND_URL`, refuses a short or `dev` secret key, sets
  `CSRF_TRUSTED_ORIGINS` and `API_DOCS_ENABLED = False`.
- Backend image: new Dockerfile `prod` stage (runtime dependencies only,
  code inside the image, `config.settings.prod`).
- `NUM_PROXIES=2` for the backend (Caddy + nginx). Without it every user
  shared nginx's IP: one login rate limit for everybody and the same IP in
  the activity log. **Check it on the server after redeploying.**
- Gunicorn pool: `DB_POOL_MAX_SIZE=32` (= threads) for the backend only;
  worker and beat forced to 0.
- Caddy adds HSTS to every answer (Django only added it to the API's).
- Login refuses passwords longer than 72 bytes before hashing (bcrypt).
- `.env.prod.example` lists every variable, with the commands that generate
  the secrets and the Gmail settings of the project account;
  `.gitignore` now ignores `.env.prod` (it did not).

Redeploy on the server (the instance ran `bcb9d0d`):

```bash
cd ~/imsi && git fetch && git checkout feat/first-release && git pull
# compare .env.prod with .env.prod.example (new required variables)
docker compose --env-file .env.prod -f docker-compose.yml -f docker-compose.prod.yml \
  -p imsi-prod up -d --build db redis backend worker beat frontend mailpit caddy
docker restart imsi-prod-frontend-1   # nginx must look up the new backend
```

**Redeployed 2026-12-13 (Cristofer, over SSH) at `82f0411`.** Before
updating, Carlos's loose copies of the deployment files, his local
`load/run.py` change and a `pg_dump` of the production database were kept
in `~/imsi-before-<date>` on the server (mode 700). Checked afterwards:
settings `config.settings.prod`, `DEBUG False`, `NUM_PROXIES 2` (the
activity log records the real client IP), pool 32 in the backend and 0 in
the worker, no test tools in the image, `/api/health/` 200, HSTS and CSP on
the SPA, `/api/docs/` and `/api/schema/` 404, HTTP → HTTPS 308, a password
over 72 bytes answers 400, and the login page of this release.

Two lessons of this redeploy:

- The production backend image needs its own tag (`imsi-backend:prod`):
  with `imsi-backend:dev` it replaced the development stack's image.
- nginx resolves `backend` once, when it starts: after recreating the
  backend, restart the frontend (`docker restart imsi-prod-frontend-1`),
  or the API answers 502. Caddy, likewise, only reads a new `Caddyfile`
  when recreated (`up -d --force-recreate caddy`).

Still pending: no Superadministrador exists in the production database
yet (`create_superadmin`), real email (Gmail app password in `.env.prod`), a domain or
a reserved IP, separate database roles, the AI provider, port 22 open to
everybody, and the billing check (two A1 instances may exceed the free
allowance; see section 1).

## 14. Real email and domain (2026-12-13)

- **Email:** Gmail SMTP of the project account `imsi4project@gmail.com`
  (app password, 2-Step Verification on), set on the server by
  `~/imsi-set-email.sh`, which asks for the password without showing it and
  sends a test email. Mailpit still runs but receives nothing.
- **Domain:** `imsi-escolares.duckdns.org` (DuckDNS, free) → the public
  IP. `.env.prod`: `SITE_ADDRESS`, `FRONTEND_URL=https://<domain>`,
  `DJANGO_ALLOWED_HOSTS=<domain>,backend`, `ACME_PROFILE=classic` (90-day
  certificate; `shortlived` is only for a bare IP). The IP is still
  ephemeral: reserve it, or update DuckDNS if it changes.
- **Incident:** an automated agent with SSH access logged in as the
  Superadministrador and paired its own authenticator several times,
  deleting the pairing directly in the database (not audited). Resolved by
  the team; agents must test in the disposable stacks, never in production.
