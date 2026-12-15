# Integrated Management System for School Industries

Comprehensive enterprise management system to optimize the commercial, production, financial, and administrative processes of school industries.

This repository contains the deliverables developed by the **Testigos de Meluk** team for the Software Engineering II course.

## Course Information

- **Course:** Software Engineering II
- **Semester:** 2026-2
- **University:** National University of Colombia
- **Faculty:** Faculty of Engineering
- **Department:** Department of Systems and Industrial Engineering
- **Professor:** [Liliana Marcela Olarte Mesa](mailto:lmolartem@unal.edu.co)

## Getting Started (local development)

The whole system runs locally with **Docker Compose**: PostgreSQL, Redis, Mailpit, the Django API,
the Celery worker and scheduler, and the React frontend. You only need
[Docker Desktop](https://www.docker.com/products/docker-desktop/) (on Windows, with the WSL 2 backend).

1. Clone the repository and open a terminal in its root folder.
2. Create your local environment file (only the first time):

   ```bash
   cp .env.example .env
   ```

3. Build and start everything (the first build takes a few minutes):

   ```bash
   docker compose up --build
   ```

4. Create the first Superadministrador (only the first time; the initial password is printed once):

   ```bash
   docker compose exec backend python manage.py create_superadmin --email admin@empresa.com --name "Nombre Apellido"
   ```

5. Log in at http://localhost:5173 with that email and password. On the first login, link an
   authenticator app (Google Authenticator, Microsoft Authenticator, etc.) by scanning the QR code;
   every later login asks for its 6-digit code. Emails sent by the system (e.g. credentials of new
   accounts) appear in Mailpit.

6. Open:

   | Service | URL |
   | --- | --- |
   | Frontend (React) | http://localhost:5173 |
   | API health check | http://localhost:8000/api/health/ |
   | API documentation (Swagger UI) | http://localhost:8000/api/docs/ |
   | API documentation (ReDoc) | http://localhost:8000/api/redoc/ |
   | Mailpit (emails sent in development) | http://localhost:8025 |

Everyday commands:

| Action | Command |
| --- | --- |
| Start (after the first time) | `docker compose up` |
| Stop | `Ctrl+C`, then `docker compose down` |
| See logs of one service | `docker compose logs -f backend` |
| Open a shell in the backend | `docker compose exec backend sh` |
| Rebuild after changing `requirements/*.txt` | `docker compose up --build` |
| Rebuild after changing `package.json` | `docker compose up --build -V frontend` |
| Delete the database and start clean | `docker compose down -v` |
| Backend tests (coverage gate 90 %) | `docker compose exec backend pytest --cov` |
| Frontend lint and tests (coverage gate 70 %) | `cd frontend`, then `npm run lint` and `npm run test:coverage` |
| API tests (Newman and Schemathesis, disposable environment) | See [`api-tests/README.md`](api-tests/README.md) |
| Browser tests (Playwright and axe, disposable environment) | See [`e2e/README.md`](e2e/README.md) |
| Security checks (gitleaks, Bandit, pip-audit, npm audit, ZAP) | See [`security/README.md`](security/README.md) |
| Load, stress and volume tests (Locust) | See [`load/README.md`](load/README.md) |
| Acceptance tests (Gherkin + Playwright, all 70 user stories) | See [`acceptance/README.md`](acceptance/README.md) |

Every push runs the same checks in GitHub Actions; the test plan is in
[`docs/testing/test-plan.md`](docs/testing/test-plan.md).

Code changes are picked up automatically (Django and Vite reload). The Celery worker does **not**
reload: restart it with `docker compose restart worker beat` after changing tasks.

More details: [`backend/README.md`](backend/README.md) (architecture rules and commands) and
[`frontend/README.md`](frontend/README.md) (screens, conventions and tests).

## Deployment

IMSI runs at **https://imsi-escolares.duckdns.org** on an Oracle Cloud virtual machine (ARM, Ubuntu
24.04) with the same Docker Compose files: `docker-compose.yml` + `docker-compose.prod.yml`, project
`imsi-prod`.

```
Browser ──HTTPS──▶ Caddy (Let's Encrypt, HSTS) ──▶ nginx (built SPA + /api/) ──▶ Gunicorn (Django, prod settings)
                                                                                   ├─ PostgreSQL 16
                                                                                   ├─ Redis ── Celery worker + beat
                                                                                   └─ Gmail SMTP (emails)
```

- Secrets live only in the server's `.env.prod` (template [`.env.prod.example`](.env.prod.example));
  `config.settings.prod` refuses to start without them.
- How to deploy, every command, decision and measurement:
  [`docs/deployment-oracle.md`](docs/deployment-oracle.md).
- **Plan B:** the same system on a team laptop, with its own secrets and demo data, in one command:
  [`fallback/README.md`](fallback/README.md).

## API overview

All routes live under `/api/`. Swagger UI at `/api/docs/`, ReDoc at `/api/redoc/`, health check at
`/api/health/`.

| Prefix | What it exposes |
| --- | --- |
| `/api/auth/` | `login/`, `enrollment/` + `enrollment/confirm/` (first login), `verify/`, `refresh/`, `logout/`, `me/`, `activity/` |
| `/api/users/` | Account CRUD, roles and permissions |
| `/api/products/` | Catalog: list, create, edit, activate/deactivate |
| `/api/customers/` | Customers, `by-tax-id/<tax_id>/`, 360° history, commercial notes |
| `/api/chatbot/` | Public assistant: `catalog/`, `assistant/`, `proposal/`, `estimate/`, `quotations/`, quotation `pdf/` and `email/` |
| `/api/quotations/` | Admin review: list, detail, `modify/`, `approve/`, `reject/`, `customer/`, `pdf/` |
| `/api/work-orders/` | Work orders: list, `available-quotations/`, generate, edit, `cancel/`, `reconcile/` |
| `/api/accounting-export/` | Odoo export: `queue/`, `batches/` (create, list, `file/` re-download) |
| `/api/backups/` | Backups: inventory, back up now, `verify/`, `file/`; `restores/` (test, confirm, cancel) |
| `/api/price-history/` | WhatsApp chats: `imports/`, price `samples/` (correct, confirm, discard) |
| `/api/audit-log/` | Activity log: list, `options/`, `export/` (Excel), entry detail |
| `/api/reports/` | `dashboard/` (home) and `weekly/` (+ `weekly/pdf/`) |
| `/api/calendar/holidays/` | Colombian holidays of a year (business days) |

`auth/me/` returns the current user and permissions (used by the API, security and acceptance
tests; the SPA gets the same data from `login`/`refresh`); `auth/activity/` records activity so the
15-minute inactivity timeout counts real use. In production `/api/docs/`, `/api/redoc/` and
`/api/schema/` do not exist.

## Repository Structure

```
Integrated-Management-System-for-School-Industries/
├── backend/                    # Django + DRF + Celery (modular monolith, hexagonal modules)
│   ├── config/                 # Settings, root URLs, Celery app
│   ├── modules/                # One package per module: domain/ application/ ports/ infrastructure/
│   ├── tests/
│   ├── Dockerfile
│   └── README.md
├── api-tests/                  # Postman/Newman collection and Schemathesis (API tests)
├── e2e/                        # Playwright: browser, accessibility and screen-size tests
├── security/                   # Security checks (secrets, code, dependencies, OWASP ZAP)
├── load/                       # Locust: load, stress and volume tests
├── acceptance/                 # Acceptance: Gherkin scenarios (pytest-bdd) in a real browser
├── fallback/                   # Plan B: run.ps1 to start IMSI on a team laptop
├── .github/workflows/ci.yml    # CI: backend, frontend, API, browser, load and security jobs
├── frontend/                   # React + TypeScript + Vite (SPA, client-side rendering)
│   ├── src/
│   │   ├── app/                # Providers and router
│   │   ├── features/           # One folder per business feature
│   │   ├── pages/
│   │   └── shared/             # API client and shared components
│   ├── Dockerfile
│   └── README.md
├── CLAUDE.md                   # Working guide: conventions, architecture rules, roadmap
├── docker-compose.yml          # Local development environment
├── docker-compose.prod.yml     # Production override (Gunicorn, built SPA, Caddy)
├── docker-compose.fallback.yml # Plan B on a laptop
├── docker-compose.*.yml        # Disposable test environments (api-tests, e2e, acceptance, security, load)
├── Caddyfile                   # HTTPS reverse proxy of production
├── .env.example                # Environment variables template (copy to .env)
├── .env.prod.example           # Production variables (the real .env.prod only on the server)
├── .env.fallback.example       # Plan B variables (fallback/run.ps1 creates .env.fallback)
├── docs/
│   ├── deployment-oracle.md    # Production deployment record
│   ├── docker/                 # How Docker and Compose are used (development, production, tests)
│   ├── design-patterns/        # Where each design pattern lives in the code (NFR-05-01)
│   ├── design-system/          # Interface design system (tokens, components, shortcuts)
│   ├── security-audits/        # Security audit records (one file per audit date)
│   ├── testing/                # Testing overview (README), test plan and results log
│   └── workshops/              # Course deliverables (Workshop 1 and 2, already corrected)
│       ├── Corrections/
│       │   └── README.md
│       ├── Workshop-1/
│       │   ├── Analysis.pdf
│       │   ├── User_Story_Map_Testigos_De_Meluk.drawio
│       │   └── User_Story_Map_Testigos_De_Meluk.pdf
│       └── Workshop-2/
│           ├── Architecture Diagram/
│           │   ├── Architecture_Diagram_Testigos_De_Meluk.drawio
│           │   └── Architecture_Diagram_Testigos_De_Meluk.pdf
│           ├── Business Model Processes/
│           │   ├── Big ones/
│           │   │   ├── M2_01_Quote_Request_and_Approval.bpmn
│           │   │   ├── M2_03_Work_Order_Management.bpmn
│           │   │   └── M2_05_Customer_Management.bpmn
│           │   └── Small ones/
│           │       ├── M1_03_Session_Control.bpmn
│           │       ├── M1_04_Role_Based_Access_Control.bpmn
│           │       ├── M1_05_Automated_Backup.bpmn
│           │       ├── M2_02_Odoo_Export.bpmn
│           │       ├── M2_04_Product_Catalog_Management.bpmn
│           │       └── M2_06_Customer_Notes.bpmn
│           ├── Class Diagram/
│           │   └── UML_Class_Diagrams_Testigos_de_Meluk.drawio
│           ├── Mockups/
│           │   ├── Backups.png
│           │   ├── Catalog.png
│           │   ├── Export Siigo.png
│           │   ├── Login.png
│           │   ├── Other views.png
│           │   ├── Quotation.png
│           │   └── Work orders.png
│           ├── Relational Database Model/
│           │   ├── Relational Database Model.mmd
│           │   └── Relational Database Model.pdf
│           └── Design.pdf
├── .gitignore
└── README.md
```

### Documentation (`docs/`)

| Path | Description |
| --- | --- |
| [`deployment-oracle.md`](docs/deployment-oracle.md) | Production deployment on Oracle Cloud: server, commands, decisions, checks and incidents. |
| [`docker/README.md`](docs/docker/README.md) | Docker in IMSI: the images, every Compose file, production, plan B and the test environments. |
| [`design-patterns/README.md`](docs/design-patterns/README.md) | Each design pattern (NFR-05-01) with the files and lines where it lives. |
| [`design-system/README.md`](docs/design-system/README.md) | Design system of the interface: color, typography, sizes, motion, components, icons and keyboard shortcuts. |
| [`security-audits/`](docs/security-audits/) | Security audit records, one file per audit date (today [`2026-11-26.md`](docs/security-audits/2026-11-26.md)). |
| [`testing/README.md`](docs/testing/README.md) | Every test of IMSI by category: how many, coverage, how to run them and what is not tested. |
| [`testing/test-plan.md`](docs/testing/test-plan.md) | Test plan and results log. |
| [`workshops/`](docs/workshops/) | Course deliverables, described below. |

### Corrections (`docs/workshops/Corrections/`)

| Path | Description |
| --- | --- |
| `README.md` | Corrections to Workshops 1 and 2: what changed and what is kept. The Workshop files are already corrected (December 2026), except the PNG mockups. |

### Workshop 1: Analysis (`docs/workshops/Workshop-1/`)

| File | Description |
| --- | --- |
| `Analysis.pdf` | System analysis document. |
| `User_Story_Map_Testigos_De_Meluk.drawio` | Editable user story map (draw.io). |
| `User_Story_Map_Testigos_De_Meluk.pdf` | User story map in PDF format. |

### Workshop 2: Design (`docs/workshops/Workshop-2/`)

| Path | Description |
| --- | --- |
| `Design.pdf` | Design report. |
| `Architecture Diagram/Architecture_Diagram_Testigos_De_Meluk.drawio` | Editable software architecture diagram (draw.io). |
| `Architecture Diagram/Architecture_Diagram_Testigos_De_Meluk.pdf` | Software architecture diagram in PDF format. |
| `Business Model Processes/Big ones/` | BPMN models of the larger business processes: Quote Request and Approval, Work Order Management, and Customer Management. |
| `Business Model Processes/Small ones/` | BPMN models of the smaller processes: Session Control, Role-Based Access Control, Automated Backup, Odoo Export, Product Catalog Management, and Customer Notes. |
| `Class Diagram/UML_Class_Diagrams_Testigos_de_Meluk.drawio` | Editable UML class diagrams (draw.io). |
| `Mockups/` | Interface mockups: Backups, Catalog, Export Siigo, Login, Other views, Quotation, and Work orders. |
| `Relational Database Model/Relational Database Model.mmd` | Editable relational database model (Mermaid). |
| `Relational Database Model/Relational Database Model.pdf` | Relational database model in PDF format. |

## Authors

**Testigos de Meluk**

- [Cristofer Damian Camilo Ordonez Osa](mailto:crordonezo@unal.edu.co)
- [Andres Felipe Franco Sepulveda](mailto:afrancose@unal.edu.co)
- [Carlos Javier Cuervo Baracaldo](mailto:ccuervoba@unal.edu.co)
- [Juan Sebastian Gil Sanchez](mailto:jgilsan@unal.edu.co)
