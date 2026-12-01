# Architecture as built (not as designed)

Generated from the code at the `carlos` branch (merge of `feat/first-release` `2dede19`).
Every edge and table below comes from the repository: imports under `backend/modules/`,
Django models introspected with the test settings, and the migrations. The design documents
(`Workshops/Corrections/`, `CLAUDE.md`) describe the target; this page shows what exists.

## 1. Modules and real dependencies

Edges are `from modules.X import ...` found in the source, which in this architecture means a
call through the other module's **inbound port** (import-linter enforces it). Every module also
imports `shared_kernel`; those edges are omitted to keep the graph readable.

```mermaid
flowchart LR
  auth[authentication]
  users[user_accounts]
  products[products]
  customers[customers]
  chatbot[chatbot]
  quotations[quotations]
  workorders[work_orders]
  export[accounting_export]
  backups[backups]
  price[price_history]
  reports[reports]
  sk[(shared_kernel<br/>audit · events · llm · db · calendar)]

  auth --> users
  backups --> auth
  backups --> users
  chatbot --> products
  chatbot --> quotations
  customers --> quotations
  customers --> workorders
  price --> products
  quotations --> customers
  quotations --> price
  quotations --> products
  quotations --> workorders
  reports --> backups
  reports --> price
  reports --> quotations
  reports --> users
  reports --> workorders
  workorders --> customers
  workorders --> products
  workorders --> quotations
  auth -.-> sk
  users -.-> sk
  products -.-> sk
  customers -.-> sk
  chatbot -.-> sk
  quotations -.-> sk
  workorders -.-> sk
  export -.-> sk
  backups -.-> sk
  price -.-> sk
  reports -.-> sk
```

Facts the graph shows:

- Three pairs are bidirectional (`quotations` ↔ `customers`, `quotations` ↔ `work_orders`,
  `customers` ↔ `work_orders`): each direction goes through a different inbound port, never
  through the other module's tables.
- `reports` is the widest reader: five modules, no tables of its own.
- `accounting_export` only talks to `work_orders` (`ExportableWorkOrders`) and to the bus.
- `chatbot` depends on `products` and `quotations`; it is the public assistant, not a channel.

## 2. Hexagonal shape, per module

Every module repeats the same four layers. File counts at this commit:

| Module | domain | application | ports | infrastructure |
|---|---:|---:|---:|---:|
| accounting_export | 3 | 2 | 5 | 18 |
| authentication | 4 | 2 | 6 | 17 |
| backups | 4 | 3 | 5 | 17 |
| chatbot | 1 | 1 | 3 | 9 |
| customers | 5 | 3 | 6 | 13 |
| price_history | 5 | 2 | 5 | 13 |
| products | 3 | 3 | 6 | 13 |
| quotations | 5 | 8 | 10 | 25 |
| reports | 2 | 2 | 5 | 9 |
| shared_kernel | 12 | 2 | 10 | 33 |
| user_accounts | 6 | 5 | 10 | 19 |
| work_orders | 4 | 5 | 9 | 17 |

`quotations` as the concrete example (the richest module):

```mermaid
flowchart TB
  subgraph api[infrastructure/api]
    views[DRF views]
  end
  subgraph app[application]
    review[QuotationReviewService]
    request[QuotationRequestService]
    approved[ApprovedQuotationsService]
    indicators[QuotationIndicatorsService]
    estimators[PriceEstimator strategies]
    dispatch[MedianDispatchDateEstimator]
    proposals[ItemProposer]
  end
  subgraph inports[ports/inbound]
    reviewport[QuotationReview]
    requestport[QuotationRequests]
    approvedport[ApprovedQuotations]
    indicatorsport[QuotationIndicators]
  end
  subgraph domain[domain]
    quotation[Quotation + items]
    events[QuotationApproved]
  end
  subgraph outports[ports/outbound]
    repo[QuotationRepository]
    docs[QuotationDocumentGenerator]
    notifier[Notifier]
    publisher[EventPublisher]
    audit[AuditLogger]
    catalog[ProductCatalog]
    directory[CustomerDirectory]
    samples[PriceHistory / ImportedPriceHistory]
    wo[ExportableWorkOrders / DispatchSamples]
  end
  subgraph infra[infrastructure]
    django_repo[DjangoQuotationRepository]
    reportlab[ReportLabQuotationGenerator]
    celery[CeleryEmailNotifier]
    bus[InProcessEventBus]
    auditdb[DatabaseAuditLogger]
    pricing[DjangoPriceHistory · WhatsAppPriceHistory]
    pdfapi[api/pdf]
  end
  views --> reviewport
  views --> requestport
  views --> approvedport
  views --> indicatorsport
  reviewport --> review
  requestport --> request
  approvedport --> approved
  indicatorsport --> indicators
  review --> quotation
  review --> repo
  review --> docs
  review --> notifier
  review --> publisher
  review --> audit
  review --> estimators
  request --> proposals
  request --> dispatch
  repo --> django_repo
  docs --> reportlab
  notifier --> celery
  publisher --> bus
  audit --> auditdb
  samples --> pricing
  catalog --> products_in[(products module)]
  directory --> customers_in[(customers module)]
  wo --> workorders_in[(work_orders module)]
  bus -. QuotationApproved .-> review
```

## 3. Flows that cross modules

### 3.1 Approval of a quotation (Observer, fixed on `carlos`)

```mermaid
sequenceDiagram
  participant U as Admin (React)
  participant API as DRF view
  participant S as QuotationReviewService
  participant R as QuotationRepository
  participant B as InProcessEventBus
  participant O as notify_approval
  participant M as CeleryEmailNotifier
  U->>API: PATCH /api/quotations/{id}/approve
  API->>S: approve_quotation(actor, command)
  S->>R: update(quotation)
  S->>S: audit APPROVED
  S->>B: publish(QuotationApproved)
  B->>O: notify_approval(quotation_id)
  O->>R: get(quotation)
  O->>O: formal_pdf() (ReportLab)
  O->>M: send(email + PDF)
  S-->>API: detail
```

### 3.2 Work order → export queue (Observer)

```mermaid
sequenceDiagram
  participant W as WorkOrderService
  participant B as InProcessEventBus
  participant F as export_queue_feed
  participant E as ExportQueueService
  participant P as ExportableWorkOrders
  W->>B: publish(WorkOrderGenerated)
  B->>F: enqueue(work_order_id)
  E->>P: list pending
  E->>E: OdooSaleOrderXlsxFormatter
  E->>P: register_exported(ids)
```

### 3.3 Restore (6b)

```mermaid
flowchart LR
  req[POST /api/backups/restores/] --> sandbox[TemporaryDatabaseSandbox<br/>load + migrate the backup]
  sandbox -->|ok| confirm[Confirm RESTAURAR<br/>30 min window]
  confirm --> maintenance[MaintenanceMode<br/>503 except progress]
  maintenance --> swap[SwapDatabaseRestorer<br/>rename databases]
  swap --> sessions[close all sessions<br/>SYSTEM_RESTORED]
  swap --> mail[email administrators]
  sandbox -->|fails| intact[production untouched]
```

## 4. Database as built

19 tables. Solid lines are real foreign keys; dashed lines are **logical references stored as
plain UUIDs** — the modules never point at another module's table, so PostgreSQL cannot enforce
them.

```mermaid
erDiagram
  app_user {
    uuid id PK
    string email
    string role
    string status
  }
  session {
    uuid id PK
    uuid user_id
    string status
    string termination_reason
  }
  totp_enrollment {
    uuid id PK
    uuid user_id
    string status
  }
  audit_entry {
    uuid id PK
    datetime occurred_at
    string action
    string entity_type
    string entity_id
  }
  product {
    uuid id PK
    string code
    string name
    string status
  }
  customer {
    uuid id PK
    string tax_id
    string name
    string status
  }
  commercial_note {
    uuid id PK
    uuid customer FK
  }
  quotation {
    uuid id PK
    string quotation_number
    uuid customer_id
    string status
    decimal final_total
  }
  quotation_item {
    uuid id PK
    uuid quotation FK
    uuid product_id
    int quantity
  }
  quotation_counter {
    int id PK
    int last_number
  }
  work_order {
    uuid id PK
    string order_number
    uuid quotation_id
    uuid customer_id
    string status
  }
  work_order_item {
    uuid id PK
    uuid work_order FK
    uuid product_id
  }
  work_order_counter {
    int id PK
    int last_number
  }
  processing_queue_entry {
    uuid id PK
    uuid work_order_id
    string status
    uuid export_batch_id
  }
  export_batch {
    uuid id PK
    string file_name
    binary content
  }
  backup_file {
    uuid id PK
    string file_name
    string kind
    uuid base_backup FK
  }
  restore_process {
    uuid id PK
    uuid backup_id
    string status
  }
  price_import_batch {
    uuid id PK
    string file_name
    string status
  }
  historical_price_sample {
    uuid id PK
    uuid batch FK
    uuid product_id
    string status
  }

  app_user ||..o{ session : "user_id"
  app_user ||..o{ totp_enrollment : "user_id"
  customer ||--o{ commercial_note : "customer"
  quotation ||--o{ quotation_item : "quotation"
  work_order ||--o{ work_order_item : "work_order"
  customer ||..o{ quotation : "customer_id"
  quotation ||..o{ work_order : "quotation_id"
  customer ||..o{ work_order : "customer_id"
  product ||..o{ quotation_item : "product_id"
  product ||..o{ work_order_item : "product_id"
  work_order ||..o{ processing_queue_entry : "work_order_id"
  export_batch ||..o{ processing_queue_entry : "export_batch_id"
  backup_file ||--o{ backup_file : "base_backup"
  backup_file ||..o{ restore_process : "backup_id"
  price_import_batch ||--o{ historical_price_sample : "batch"
  product ||..o{ historical_price_sample : "product_id"
```

Readings that matter:

- `quotation.customer_id`, `work_order.quotation_id`, `work_order.customer_id`,
  `processing_queue_entry.work_order_id`, `restore_process.backup_id`, `audit_entry.user_id` and
  `session.user_id` are UUID columns **without** FK: cross-module integrity is a domain rule, not
  a database constraint.
- Snapshots are deliberate: `work_order` keeps `quotation_number`, `customer_tax_id`,
  `customer_name`; `quotation_item` and `work_order_item` keep product code and description.
- The audit log is insert-only by trigger (row and statement level), and `audit_entry` has no FK
  to `app_user`, so a deleted account cannot break the history.

## 5. What is missing (as of this commit)

| Area | Missing | Where it shows |
|---|---|---|
| Deployment | production stage in `backend/Dockerfile` (only `dev` exists) | image runs `runserver` + dev requirements |
| Deployment | `config/settings/prod.py` (N-01…N-03: required keys, `DEBUG=False`, secure cookie, hidden schema, entrypoints) | `backend/config/settings/` has only `base`, `dev`, `test` |
| Deployment | `docker-compose.prod.yml`, reverse proxy with TLS/HSTS | only dev and test compose files |
| Deployment | database roles (owner for `migrate`, app role with `SELECT/INSERT` on `audit_entry`) | today the app connects as owner |
| Deployment | real email account, paid AI provider, Azure confirmation | `CLAUDE.md` pending items |
| Tests | acceptance phase 6: zero `.feature` files, alpha/beta sessions, signed record | `docs/testing/test-plan.md` section 7 |
| Tests | one failing test in the suite | `tests/backups/test_restore.py::test_maintenance_mode_answers_503_except_the_restore_progress` |
| CI | image publishing to ghcr.io (nothing publishes today) | `.github/workflows/ci.yml` only |
| Delivery | PR/merge to `main` (46 commits behind) | `origin/main` = `cfc6ff7` |

Patterns and the evidence map live in `docs/design-patterns.md`.
