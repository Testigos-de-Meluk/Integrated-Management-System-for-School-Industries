# Design patterns (NFR-05-01)

Evidence map of the design patterns the code applies, at the `feat/first-release` commit
`2dede19` merged into `carlos`. NFR-05-01 requires **Factory, Singleton, Observer and
Strategy**; `Workshops/Corrections/README.md` (section 5.2, NFR-05-01 row) fixes where each
one lives. This page is the deliverable list: every row points to code, not to intent.

## Required patterns

| Pattern | Where it lives | Evidence |
|---|---|---|
| **Strategy** — price estimation | `PriceEstimator` port with four implementations plus a composite and a decorator | port `backend/modules/quotations/ports/outbound/ports.py:89`; `StatisticalPriceEstimator` (`.../quotations/application/estimators.py:42`), `ImportedHistoryPriceEstimator` (`:65`), `FallbackPriceEstimator` (`:88`), `AiPriceEstimator` (`:119`) |
| **Strategy** — dispatch-date estimation | `DispatchDateEstimator` port; median over real dispatches (FR-02-06) | port `.../quotations/ports/outbound/ports.py:117`; `MedianDispatchDateEstimator` (`.../quotations/application/dispatch_estimator.py:39`) |
| **Strategy** — export file formatter | `OrderFileFormatter` port; Odoo sale-order workbook | port `backend/modules/accounting_export/ports/outbound/ports.py:113`; `OdooSaleOrderXlsxFormatter` (`.../accounting_export/infrastructure/files/odoo_sale_orders.py:52`) |
| **Strategy** — backup storage | `BackupStorage` port; local folder today, cloud later | port `backend/modules/backups/ports/outbound/ports.py:45`; `LocalFolderStorage` (`.../backups/infrastructure/adapters/tools.py:125`) |
| **Strategy** — price-sample extraction | `PriceSampleExtractor` port; AI adapter | port `backend/modules/price_history/ports/outbound/ports.py:34`; `AiPriceSampleExtractor` (`.../price_history/infrastructure/extraction.py:36`) |
| **Singleton** — event bus | One bus per process, imported by every module | `backend/modules/shared_kernel/infrastructure/events/in_process_event_bus.py:36` |
| **Singleton** — composition roots | One service/repository instance per process, built once per module | `@lru_cache(maxsize=1)` in `backend/modules/*/infrastructure/dependencies.py` |
| **Singleton** — database pool | One pool per Gunicorn process shared by its threads; the custom backend replaces broken connections after a restore | `backend/config/settings/base.py:87` (`DB_POOL_MAX_SIZE`), `.../shared_kernel/infrastructure/database/base.py:18` |
| **Observer** — work orders → export queue | Generating/annulling an O.T. publishes; the export module subscribes | events `.../work_orders/domain/events.py:10,19`; publish `.../work_orders/application/work_order_service.py:179,217`; subscribe `.../accounting_export/infrastructure/apps.py:20,23` |
| **Observer** — account events → session closing | Deactivation and password change close sessions | subscribe `.../authentication/infrastructure/apps.py:22,23` |
| **Observer** — quotation approved → email | Approval publishes `QuotationApproved`; the quotations app subscribes and emails the formal PDF | event `.../quotations/domain/events.py:11`; publish `.../quotations/application/quotation_review_service.py:212`; subscribe `.../quotations/infrastructure/apps.py:20`; handler `.../quotation_review_service.py:223` |
| **Factory Method** — customer | Chooses the subclass (`NaturalPerson` / `LegalEntity`) | `backend/modules/customers/domain/customer.py:84` |

## Other patterns the code applies

| Pattern | Where | Evidence |
|---|---|---|
| **Repository** | One outbound port + Django adapter per aggregate | e.g. `.../quotations/ports/outbound/ports.py:15` + `.../quotations/infrastructure/persistence/repositories.py:145`; `SessionRepository` is the case documented in the corrections README |
| **Adapter** (hexagonal) | Every outbound port has an infrastructure adapter | `OpenAICompatibleLanguageModel` (`.../shared_kernel/infrastructure/llm/openai_compatible.py:87`), `CeleryEmailNotifier`, `DatabaseAuditLogger` |
| **Decorator** | `CachedPriceEstimator` wraps the AI estimator and adds a cache | `.../quotations/infrastructure/pricing/cached_estimator.py:20` |
| **Composite / pipeline** | `FallbackPriceEstimator` walks a list of estimators, passing the pending items | `.../quotations/application/estimators.py:88` |

## Naming notes (do not overclaim)

- `Customer.register` is the only **Factory Method** in the GoF sense (it picks a subclass).
  `Product.register`, `User.register`, `Session.open`, `WorkOrder.generate`,
  `ExportBatch.generate` and `RequesterContact.create` are **static factory methods**
  (named constructors): they validate and build their own class. The `# Factory Method`
  comments on those files describe that narrower use.
- `*Command` classes (`RegisterCustomerCommand`, `RequestQuotationCommand`, …) are frozen
  DTOs used as use-case input, not the Command pattern: no receiver, no `execute()`, no undo.
- `FallbackPriceEstimator` and `CachedPriceEstimator` are presented as Strategy in the
  corrections README; they are Composite and Decorator over the same port.
- The database pool is a Singleton by Django's design (one pool per process); the repo only
  configures its size and replaces broken connections.

## How to re-check

```bash
# ports (Strategy) and their implementations
grep -rn "class .*(PriceEstimator)\|class .*(OrderFileFormatter)\|class .*(BackupStorage)" backend/modules
# Observer wiring
grep -rn "event_bus.subscribe" backend/modules
# Singleton roots
grep -rln "lru_cache(maxsize=1)" backend/modules
```
