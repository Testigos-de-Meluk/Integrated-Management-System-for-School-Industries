# Backup copy on a laptop (plan B)

If the Oracle server fails during a presentation, IMSI runs on a team laptop with the **same code
and production images**, its own data and its own secrets. It is not another branch: it is
`docker-compose.fallback.yml` on top of `docker-compose.yml`, so it always runs the checked-out
version (keep the laptop on the same commit as the server: `git pull` before the presentation).

Requirements: Docker Desktop running, this repository, and port 8080 and 8026 free.

## Commands (PowerShell, from the repository folder)

| Command | What it does |
|---|---|
| `.\fallback\run.ps1 start` | First time: creates `.env.fallback` with new random secrets, builds the images, starts everything and loads the demo data (`manage.py seed_demo`). Later: starts it again with the same data |
| `.\fallback\run.ps1 admin -Email <email> -Name "<name>"` | Creates a Superadministrador; its initial password is shown once, in that terminal only. On the first login it asks to link an authenticator app, as on the server |
| `.\fallback\run.ps1 tunnel` | Cloudflare Quick Tunnel: prints a public `https://….trycloudflare.com` address, valid while the laptop and the tunnel are on. No account needed. If Cloudflare answers 429 it waits and retries |
| `.\fallback\run.ps1 status` / `stop` | Shows or stops the containers (data kept) |
| `.\fallback\run.ps1 reset` | Deletes the copy's data (asks to type BORRAR). Never touches the server |

- IMSI: <http://localhost:8080>. Emails (quotation PDFs, new accounts): <http://localhost:8026>.
- AI: write the OpenCode Go key in `LLM_API_KEY` of `.env.fallback` and run `start` again. It is
  Carlos Cuervo's personal plan (development and course demo only): keep its use low.
- If the laptop's Windows blocks the script: `powershell -ExecutionPolicy Bypass -File .\fallback\run.ps1 start`.

## Decisions

- **Its own secrets and data, never the server's.** Copying the production database would also
  copy the authenticators (encrypted with the server's key) and real data to a laptop. The demo
  data set is synthetic (`example.com` addresses) and loaded through the use cases, so it is
  validated and appears in the activity log.
- **`seed_demo` refuses** a non-empty catalog and any email server other than Mailpit, so it can
  never send emails to the fake requesters nor mix with real data.
- Production settings (`config.settings.prod`) with `DJANGO_SECURE_SSL_REDIRECT=0`: the laptop
  serves plain `http://localhost` (a secure context for the browser); the tunnel adds HTTPS.
- Ports bound to `127.0.0.1`: from outside, the only way in is the tunnel.
- Project `imsi-fallback` and image `imsi-backend:fallback`: never mixed with development or tests.

## Checked (December 2026)

On Cristofer's PC: `start` built and started everything and loaded 12 products, 5 customers,
8 quotations (5 approved, 1 rejected, 2 pending) and 4 work orders (2 reconciled, 1 exported,
1 pending) with one Odoo batch; `/api/health/` 200 locally and through the tunnel; the tunnel got a
429 on the first try and an address on the retry.
