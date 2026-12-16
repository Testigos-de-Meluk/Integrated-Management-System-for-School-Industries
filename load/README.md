# Load tests (phase 5 of the [test plan](../docs/testing/test-plan.md))

[Locust](https://locust.io) simulates people with the **real** login, and Playwright measures the screens in a
browser at the same time. Everything runs in a disposable system (`docker-compose.e2e.yml` +
`docker-compose.load.yml`): its own database, no `.env`, no published ports and a **simulated AI**.

**Never point Locust at another system**: it can make it unavailable. Never load the real AI provider.

## Run

You only need Docker and Python 3.12 or newer. Stop the development system first (`docker compose stop`) and
do not use the computer meanwhile: both change the times. Each run starts empty and removes everything.

```powershell
python load/run.py normal --minutes 5 --screens --enforce
```

| Scenario | People | What it answers |
|---|---|---|
| `smoke` | 20 employees, 5 requesters | Does everything work? 1 minute, on every push |
| `normal` | 20 employees | NFR-02-01 |
| `assistant` | 20 employees, 50 requesters | NFR-02-02: half of the requesters use the AI, and they all download their PDF |
| `growth` | 20 employees, 1,000 requesters | NFR-07-01 (1,000 sessions, 50,000 quotations a day) |
| `stress` | 10 employees, 15 to 1,990 requesters | Where is the limit? Does it recover? It stops when 5 % fail or p95 is over 10 s |
| `queries` | 1 employee, every query | NFR-07-02: run it with few rows and with millions and compare them |
| `restore` | 80 at the same time | Two real restores with the connection pool open (pytest cannot rename databases) |

| Option | Meaning |
|---|---|
| `--server reference` / `small` | All IMSI together: 2 CPU and 4 GB, or 1 CPU and 1 GB. Locust, the browser and the simulated AI use other CPUs |
| `--data few` / `millions` | 1,000 quotations, or 1,000,000 (2 million items, 513,000 work orders, 1 million log entries and 100,000 customers). The millions take about 10 minutes and need 12 GB of free disk |
| `--screens` | Also measures 8 screens, from the click until their data is painted |
| `--enforce` | The limits of NFR-02-01 and NFR-02-02 can make it fail |
| `--no-pool`, `--threads N` | Other server settings, to compare them |
| `--keep`, `--reuse` | Keep the system at the end, or use the one that was kept (its accounts can only sign in once) |

The result is in `load/reports/<scenario>-<server>-<data>.json` and `.md` (not in Git). If a run is
interrupted, remove its system (with the millions it is several GB):

```powershell
docker compose -f docker-compose.e2e.yml -f docker-compose.load.yml --profile tests down -v
```

Docker Desktop may not give that space back to Windows until its virtual disk is compacted.

## A green result must mean something

A run fails with:

- **Wrong answers:** the content of each one is checked, not only its status.
- **Little activity:** not all the people arrived, or there were too few requests.
- **A slow Locust:** if it uses its whole CPU, the times are not reliable.
- **Lost, duplicated or half-saved data** (`verify.py`, NFR-04-02): everything IMSI confirmed is compared with
  the database. This fails **every** scenario, also `stress`.
- **A crash:** out of memory, a restart, a pool timeout, a deadlock or an error 500 in the logs.
- **No recovery after the stress:** with 20 people again, 95 % in 2 s and without errors.

In `growth` and `stress`, errors and crashes are measurements, so they are only reported. Times without
`--enforce` are also only reported. The browser has its own check: with the API 1,500 ms slower on purpose,
every screen must take at least that long.

## Results (30 November 2026)

On the laptop of the team (Windows, Docker Desktop), limited to the size of each server. **They are an
estimate:** cloud CPUs and disks are usually slower, and the internet adds its own time. The final
measurement is done on the real server. A first run on the Oracle server (December 2026, the `small`
preset, a 2-core machine that also ran the generator) passed `smoke`, `normal` (p95 46 ms) and
`assistant`: see `docs/deployment-oracle.md`, section 5. The reference preset, `stress` and the real AI
are still to be measured there.

| Run | Within the limit | p95 (longest) | CPU |
|---|---|---|---:|
| Normal, reference | Employees 100 % in 2 s. Screens 100 % in 2 s | 34 ms (150 ms). Screens 95 ms (214 ms) | 8 % |
| Assistant, reference | Pages 100 % in 2 s. AI (2 s simulated) and PDF 100 % in 3 s | AI 2,019 ms (2,091 ms). PDF 21 ms (77 ms) | 16 % |
| Growth, reference | 1,020 people, 0 errors. 1,884 quotations saved, a rate of 533,000 a day | Assistant pages 26 ms (353 ms) | 17 % |
| Normal, small | Employees and screens 100 % in 2 s | 67 ms (315 ms). Screens 115 ms (294 ms) | 20 % |
| Assistant, small | Pages 100 % in 2 s. AI and PDF 100 % in 3 s | AI 2,027 ms (2,090 ms). PDF 32 ms (161 ms) | 26 % |
| Normal, **millions of rows**, reference | Employees **97.81 %** in 2 s. Screens **99.72 %** in 2 s | 1,150 ms (28,584 ms). Screens 514 ms (2,185 ms) | 50 % |

With millions of rows, the requirement is met for **all the actions together**, but not for each one. Just after
the system started, searching quotations, generating a work order and requesting a quotation had only 86 to 88 %
within 2 s, and the longest answer took 28.6 s. In another run, with that database already in use, the longest took
3.5 s (98.85 % of all the actions within 2 s). The likely reason is that the data was not in memory yet (it was
not proven). A server with more memory or a faster disk should help.

**Stress** (pauses of only 1 to 3 s, few rows). Nothing was lost or duplicated, and every run recovered:

| Server | Most people with 95 % in 2 s (tested steps) | It stopped at |
|---|---:|---|
| Reference, with the pool | **600** (198 requests/s) | 1,500 people: 24 % of the requests failed ("connection closed") |
| Reference, without the pool | 150 (75 requests/s) | 800 people: p95 over 10 s |
| Small, with the pool | **300** (104 requests/s) | 800 people: 30 % of the requests failed |

Why the connections were closed beyond that limit was not investigated.

**Volume** (`queries`, one person, median time):

| Query | Few rows | Millions, before | Millions, now |
|---|---:|---:|---:|
| Home | 22 ms | 14,400 ms | 453 ms |
| Quotations without a work order, text not found | 7 ms | 13,877 ms | 286 ms |
| Quotations by product (the slowest one now) | 13 ms | 2,483 ms | 1,151 ms |
| Request a quotation | 17 ms | 2,428 ms | 989 ms |
| A pending quotation | 8 ms | 1,738 ms | 526 ms |

With millions, 95 % of the times of **every** query are under 1.4 s. They are not as fast as with few rows:
counting all the results of a search still depends on how many there are.

## Decisions

- **Gunicorn** (`backend/gunicorn.conf.py`), not `runserver`: 2 workers (1 in the small server) with 32 threads.
  A thread waits while the AI answers, so with 16 the limit came earlier (400 people: p95 of 2,758 ms,
  and 299 ms with 32, in the first tests).
- **Connection pool** (`DB_POOL_MAX_SIZE`; NFR-05-01, Singleton), with the same size as the threads. Only for
  Gunicorn: in total, workers x threads must be well below PostgreSQL's 100 connections. Never in
  `runserver`. Celery does not need it, although the restore also passed with a pool in its worker.
- **The pool recovers at once** (`shared_kernel/infrastructure/database`). With Django's own check, after a
  restore one person alone waited 10 s and got an error 500: it discards the broken connections one by one,
  waiting longer each time. Persistent connections (`CONN_MAX_AGE`) also worked, but the requirement asks
  for a pool.
- **No renewal of the workers** (`max_requests`): they reached the limit almost together and IMSI stopped
  while they started. With 300 people, p95 was 6,224 ms with it and 164 ms without it, with the rest the
  same. Memory stayed at 25 % of its limit.

## Limits

- **The simulated AI always takes 2 s.** It proves that IMSI adds very little (about 20 ms), not that the real
  AI answers in 3 s. That needs a few questions to the production provider, with permission.
- Emails go to a test mailbox, and all the people come from one address, so the rate limits per IP are relaxed
  (pytest tests the real ones).
- The generated data is regular: for example, all the names look alike. Real searches can be faster or slower.
- Five-minute runs do not find slow problems, such as a memory leak after several days.
- The real server also runs Celery Beat and the operating system, and at 18:00 the backup. They were not
  measured together.
- Backup and restore times with millions of rows were not measured.
