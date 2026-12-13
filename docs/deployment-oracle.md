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
