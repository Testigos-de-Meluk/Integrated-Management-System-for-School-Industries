# Design patterns of IMSI

This document is the formal documentation that **NFR-05-01** asks for (new text in the
[corrections](../../Workshops/Corrections/README.md#42-non-functional-requirements)): for each pattern, its
purpose, why IMSI needs it, its class diagram, how it is implemented and the **exact place** of each of
its parts. The structure of every pattern follows the course material (*Design Patterns*, Software
Engineering II) or [Refactoring Guru](https://refactoring.guru/design-patterns); where IMSI differs, this
document says so.

All paths are relative to the repository. When a part of a pattern moves, **update its line numbers in the
same commit**, and check them by hand ([section 8](#8-how-to-check-them)).

## Contents

1. [Summary](#1-summary)
2. [Factory Method](#2-factory-method) — creating and registering entities
3. [Singleton](#3-singleton) — one event manager per process
4. [Observer](#4-observer) — reacting to domain events
5. [Adapter](#5-adapter) — the AI provider and other modules
6. [Proxy](#6-proxy) — caching the AI price estimates
7. [Facade](#7-facade) — the home dashboard and the weekly report
8. [How to check them](#8-how-to-check-them)

---

## 1. Summary

| Pattern | Kind | What it solves in IMSI | Main file | Tests |
|---|---|---|---|---|
| **Factory Method** | Creational | The same steps (create, save, audit) for six kinds of entity, each created its own way | [`entity_creator.py`](../../backend/modules/shared_kernel/application/entity_creator.py) | [`test_design_patterns.py`](../../backend/tests/test_design_patterns.py) |
| **Singleton** | Creational | Exactly one event manager per process, also with 32 threads | [`event_manager.py`](../../backend/modules/shared_kernel/infrastructure/events/event_manager.py) | same file |
| **Observer** | Behavioral | A module reacts to what happens in another without either knowing the other | [`event_manager.py`](../../backend/modules/shared_kernel/infrastructure/events/event_manager.py), `observers.py` of each module | same file |
| **Adapter** | Structural | IMSI talks to the AI provider and to other modules through the interface it expects | [`openai_compatible.py`](../../backend/modules/shared_kernel/infrastructure/llm/openai_compatible.py) and four more | [`test_ai.py`](../../backend/tests/quotations/test_ai.py), [`test_llm_security.py`](../../backend/tests/test_llm_security.py) |
| **Proxy** | Structural | The AI is not asked again for a price it already estimated | [`cached_estimator.py`](../../backend/modules/quotations/infrastructure/pricing/cached_estimator.py) | `test_cached_estimator_asks_once_per_product` in [`test_ai.py`](../../backend/tests/quotations/test_ai.py#L116) |
| **Facade** | Structural | One call gives the home dashboard or the weekly report, with data of six modules | [`reports_service.py`](../../backend/modules/reports/application/reports_service.py) | [`test_reports.py`](../../backend/tests/reports/test_reports.py) |

### Where they live in the hexagonal architecture

Every module has four layers (`domain` → `ports` → `application` → `infrastructure`, see
[`backend/README.md`](../../backend/README.md)). The patterns respect them, and `lint-imports` checks it:

| Layer | Parts of the patterns |
|---|---|
| `domain` (pure Python) | Factory Method *products* (`AuditedEntity` and the entities); the domain events |
| `ports` (interfaces) | `EventObserver`, `EventPublisher`, `EntityRepository`; the interfaces the adapters and the proxy implement |
| `application` (use cases) | Factory Method *creators*; the observers that only use ports; the facade |
| `infrastructure` (Django, HTTP, Redis) | `EventManager`; the observers that call other modules; the adapters; the proxy; where everything is connected (`dependencies.py`, `apps.py`) |

---

## 2. Factory Method

### Purpose and why IMSI uses it

IMSI creates six kinds of entity that must always be **saved and written in the activity log** in the
same way (NFR-08-01). What changes is *which* entity is made and *how*: a product validates its code, a
quotation takes a document number, a work order copies the products of its quotation, a natural person
and a company validate different documents.

The Factory Method keeps the common steps **in one place** (the creator) and lets each module decide
**which entity** is created (its concrete creator). Before, each service repeated "create, save, audit";
if a new entity had forgotten the audit, nothing would have noticed.

### Participants

| Course material / Refactoring Guru | IMSI | Defined in |
|---|---|---|
| **Product** (interface) | `AuditedEntity`: `ENTITY_TYPE`, `id`, `snapshot()` | [`shared_kernel/domain/entities.py:7`](../../backend/modules/shared_kernel/domain/entities.py#L7) |
| **Concrete products** | `Product` | [`products/domain/product.py:45`](../../backend/modules/products/domain/product.py#L45) |
| | `Customer` (abstract) → `NaturalPerson`, `LegalEntity` | [`customers/domain/customer.py:70`](../../backend/modules/customers/domain/customer.py#L70) |
| | `Quotation` | [`quotations/domain/quotation.py:152`](../../backend/modules/quotations/domain/quotation.py#L152) |
| | `WorkOrder` | [`work_orders/domain/work_order.py:95`](../../backend/modules/work_orders/domain/work_order.py#L95) |
| | `User` | [`user_accounts/domain/user.py:52`](../../backend/modules/user_accounts/domain/user.py#L52) |
| **Creator** | `EntityCreator` (abstract) | [`shared_kernel/application/entity_creator.py:39`](../../backend/modules/shared_kernel/application/entity_creator.py#L39) |
| Creator's `someLogic()` | `EntityCreator.register()` | [`entity_creator.py:44`](../../backend/modules/shared_kernel/application/entity_creator.py#L44) |
| **Factory method** `createProduct()` | `EntityCreator.create_entity()` (abstract) | [`entity_creator.py:62`](../../backend/modules/shared_kernel/application/entity_creator.py#L62) |
| **Concrete creators** | `ProductCreator` | [`products/application/creators.py:6`](../../backend/modules/products/application/creators.py#L6) |
| | `CustomerCreator` (abstract) → `NaturalPersonCreator`, `LegalEntityCreator` | [`customers/application/creators.py:13`](../../backend/modules/customers/application/creators.py#L13), [`:30`](../../backend/modules/customers/application/creators.py#L30), [`:35`](../../backend/modules/customers/application/creators.py#L35) |
| | `QuotationCreator` | [`quotations/application/creators.py:20`](../../backend/modules/quotations/application/creators.py#L20) |
| | `WorkOrderCreator` | [`work_orders/application/creators.py:24`](../../backend/modules/work_orders/application/creators.py#L24) |
| | `UserCreator` | [`user_accounts/application/creators.py:17`](../../backend/modules/user_accounts/application/creators.py#L17) |
| **Client** | The service of each module (table below) | |
| *(support)* What the creator saves into | `EntityRepository` (only `add`) | [`shared_kernel/ports/outbound/entity_repository.py:6`](../../backend/modules/shared_kernel/ports/outbound/entity_repository.py#L6) |
| *(support)* Who appears in the log | `Author` | [`entity_creator.py:29`](../../backend/modules/shared_kernel/application/entity_creator.py#L29) |

### Class diagram

```mermaid
classDiagram
    direction TB
    class AuditedEntity {
        <<abstract>>
        +ENTITY_TYPE: str
        +id: UUID
        +snapshot()* Mapping
    }
    class EntityCreator~Data, Entity~ {
        <<abstract>>
        -repository: EntityRepository
        -audit: AuditLogger
        +register(data, author) Entity
        +create_entity(data)* Entity
    }
    class ProductCreator { +create_entity(data) Product }
    class CustomerCreator {
        <<abstract>>
        -_ensure_unique(customer) Customer
    }
    class NaturalPersonCreator { +create_entity(data) NaturalPerson }
    class LegalEntityCreator { +create_entity(data) LegalEntity }
    class QuotationCreator {
        -numbers: QuotationNumberGenerator
        +create_entity(data) Quotation
    }
    class WorkOrderCreator {
        -numbers: WorkOrderNumberGenerator
        +create_entity(data) WorkOrder
    }
    class UserCreator { +create_entity(data) User }

    EntityCreator <|-- ProductCreator
    EntityCreator <|-- CustomerCreator
    CustomerCreator <|-- NaturalPersonCreator
    CustomerCreator <|-- LegalEntityCreator
    EntityCreator <|-- QuotationCreator
    EntityCreator <|-- WorkOrderCreator
    EntityCreator <|-- UserCreator

    AuditedEntity <|-- Product
    AuditedEntity <|-- Customer
    Customer <|-- NaturalPerson
    Customer <|-- LegalEntity
    AuditedEntity <|-- Quotation
    AuditedEntity <|-- WorkOrder
    AuditedEntity <|-- User

    EntityCreator ..> AuditedEntity : creates
    ProductCreator ..> Product : creates
    NaturalPersonCreator ..> NaturalPerson : creates
    LegalEntityCreator ..> LegalEntity : creates
    QuotationCreator ..> Quotation : creates
    WorkOrderCreator ..> WorkOrder : creates
    UserCreator ..> User : creates
```

### How it is implemented

**The product** ([`entities.py:7`](../../backend/modules/shared_kernel/domain/entities.py#L7)): what the
creator needs from any entity, so it can save and audit it without knowing which one it is.

```python
class AuditedEntity(ABC):
    __slots__ = ()  # so the entities can have their own ``slots=True``

    ENTITY_TYPE: ClassVar[str]
    id: UUID

    @abstractmethod
    def snapshot(self) -> Mapping[str, Any]:
        """Its values for the activity log. Never passwords or other secrets."""
```

**The creator** ([`entity_creator.py:39`](../../backend/modules/shared_kernel/application/entity_creator.py#L39)):
`register()` is the logic that is the same for everyone; it calls the factory method, which each
subclass defines.

```python
class EntityCreator[Data, Entity: AuditedEntity](ABC):
    def __init__(self, repository: EntityRepository[Entity], audit_logger: AuditLogger) -> None:
        self._repository = repository
        self._audit = audit_logger

    def register(self, data: Data, author: Author) -> Entity:
        entity = self.create_entity(data)  # the factory method
        self._repository.add(entity)
        self._audit.log(
            AuditRecord(
                action=AuditAction.CREATED,
                entity_type=entity.ENTITY_TYPE,
                entity_id=str(entity.id),
                actor=author.actor,
                actor_type=author.actor_type,
                actor_label=author.label,
                source_ip=author.source_ip,
                new_values=entity.snapshot(),
            )
        )
        return entity

    @abstractmethod
    def create_entity(self, data: Data) -> Entity: ...
```

**A concrete creator** ([`products/application/creators.py:6`](../../backend/modules/products/application/creators.py#L6)):

```python
class ProductCreator(EntityCreator[RegisterProductCommand, Product]):
    def create_entity(self, data: RegisterProductCommand) -> Product:
        return Product.register(data.code, data.name, data.unit_of_measure)
```

**Two creators for two products of the same family**
([`customers/application/creators.py:13`](../../backend/modules/customers/application/creators.py#L13)): each
one creates its own kind of customer, and both share the rule that two customers cannot have the same
document.

```python
class CustomerCreator(EntityCreator[RegisterCustomerCommand, Customer]):
    def _ensure_unique(self, customer: Customer) -> Customer:
        # Only now is the document or NIT in its final format, so it can be compared.
        if self._customers.get_by_tax_id(customer.tax_id) is not None:
            raise DuplicateTaxId()
        return customer


class NaturalPersonCreator(CustomerCreator):
    def create_entity(self, data: RegisterCustomerCommand) -> NaturalPerson:
        return self._ensure_unique(NaturalPerson.register(**_fields(data)))


class LegalEntityCreator(CustomerCreator):
    def create_entity(self, data: RegisterCustomerCommand) -> LegalEntity:
        return self._ensure_unique(LegalEntity.register(**_fields(data)))
```

**A creator with its own dependency** ([`quotations/application/creators.py:32`](../../backend/modules/quotations/application/creators.py#L32)):
the quotation number is taken **inside** the factory method, the last step before saving, because taking it
locks the counter until the request ends (phase 5).

```python
def create_entity(self, data: NewQuotation) -> Quotation:
    return Quotation.request(
        number=self._numbers.next_number(data.now),
        requester=data.requester,
        items=data.items,
        ...
    )
```

The data of the new entity are small immutable classes. Those that carry a secret hide it from logs and
error messages: `NewUser.password_hash` ([`user_accounts/application/creators.py:9`](../../backend/modules/user_accounts/application/creators.py#L9))
and `NewQuotation.access_key` ([`quotations/application/creators.py:11`](../../backend/modules/quotations/application/creators.py#L11))
use `field(repr=False)`.

### Where it is used (the clients)

| Client | Concrete creator | Created in | Used in |
|---|---|---|---|
| `ProductService.register_product` | `ProductCreator` | [`product_service.py:48`](../../backend/modules/products/application/product_service.py#L48) | [`product_service.py:69`](../../backend/modules/products/application/product_service.py#L69) |
| `CustomerService.register_customer` | `NaturalPersonCreator` or `LegalEntityCreator`, chosen by the customer type | [`customer_service.py:89`](../../backend/modules/customers/application/customer_service.py#L89) | [`customer_service.py:121`](../../backend/modules/customers/application/customer_service.py#L121) |
| `QuotationRequestService.request_quotation` (public portal) | `QuotationCreator` | [`quotation_request_service.py:115`](../../backend/modules/quotations/application/quotation_request_service.py#L115) | [`quotation_request_service.py:175`](../../backend/modules/quotations/application/quotation_request_service.py#L175) |
| `WorkOrderService.generate` | `WorkOrderCreator` | [`work_order_service.py:112`](../../backend/modules/work_orders/application/work_order_service.py#L112) | [`work_order_service.py:156`](../../backend/modules/work_orders/application/work_order_service.py#L156) |
| `UserAccountService.create_user` | `UserCreator` | [`user_account_service.py:83`](../../backend/modules/user_accounts/application/user_account_service.py#L83) | [`user_account_service.py:112`](../../backend/modules/user_accounts/application/user_account_service.py#L112) |
| `manage.py create_superadmin` (first account) | `UserCreator` | [`create_superadmin.py:50`](../../backend/modules/user_accounts/infrastructure/management/commands/create_superadmin.py#L50) | same line |

Each client checks the permission **before** calling the creator, and does what is particular to it
afterwards. For example, the user service hashes the password before and emails the credentials
after; the work order service links the customer, marks the quotation and notifies
`WorkOrderGenerated` after.

**One request, step by step** (requesting a quotation in the public portal):

```mermaid
sequenceDiagram
    participant API as Public portal (REST)
    participant S as QuotationRequestService
    participant C as QuotationCreator
    participant Q as Quotation
    participant N as QuotationNumberGenerator
    participant R as QuotationRepository
    participant A as AuditLogger
    API->>S: request_quotation(command, ip)
    S->>S: validate consent, contact, products, prices, dispatch date
    S->>C: register(NewQuotation, Author(ANONYMOUS, ip))
    C->>C: create_entity(data)
    C->>N: next_number(now)
    C->>Q: Quotation.request(...) validates it
    C->>R: add(quotation)
    C->>A: log(CREATED, quotation.snapshot())
    C-->>S: quotation
    S-->>API: preliminary view (DTO)
```

All of it happens in the request's transaction: if saving or auditing fails, nothing is saved.

### Decisions

- **One hierarchy for all the entities**, not one per entity: with one product per hierarchy the
  pattern would add classes without any shared logic (*Speculative Generality*, one of the code smells
  of the course material).
- The entities still **validate themselves** in their creation methods (`Product.register`,
  `Quotation.request`, `WorkOrder.generate`…). Those are not the Factory Method (Refactoring Guru calls
  them *creation methods*): they keep an invalid entity from existing, wherever it is created.
- Rebuilding an entity that is already saved (in the repositories) does not go through the creators:
  it is not a creation and it must not be audited again.
- The other entities (commercial notes, WhatsApp imports, backups, restores, sessions) are created in a
  different way each (another kind of audit, or none) and stay outside this hierarchy.

### How to add a new entity

1. Make it inherit from `AuditedEntity`, with its `ENTITY_TYPE` and its `snapshot()`.
2. Write its concrete creator in `application/creators.py` of its module, with `create_entity()`.
3. Create the creator in the service (as in [`product_service.py:48`](../../backend/modules/products/application/product_service.py#L48))
   and call `register()`.
4. Add it to `CASES` or to the hierarchy test in [`test_design_patterns.py`](../../backend/tests/test_design_patterns.py).

### Tests

In [`backend/tests/test_design_patterns.py`](../../backend/tests/test_design_patterns.py):

| Test | What it proves |
|---|---|
| `test_the_creator_and_the_product_are_abstract` | `EntityCreator` and `AuditedEntity` cannot be created |
| `test_every_creator_and_entity_is_in_the_same_hierarchy` | Every concrete creator defines its own `create_entity` and inherits `register` |
| `test_the_same_logic_saves_and_audits_each_entity` | The same `register` saves and audits each kind of entity, without secrets |
| `test_two_customers_cannot_have_the_same_document` | The shared rule of the customer creators |
| `test_what_could_not_be_saved_is_not_audited` | The order of the steps |
| `test_the_author_can_be_the_public_portal` | Anonymous authors with their IP |
| `test_the_secrets_of_the_new_entities_are_never_printed` | `repr=False` on the hash and the access key |

The services' own tests (products, customers, quotations, work orders, users) and the API tests check
the same through the real screens.

---

## 3. Singleton

### Purpose and why IMSI uses it

The observers (section 4) subscribe to the **event manager** when IMSI starts, and the services notify
their events to it. If there were two managers, an observer subscribed to one would never hear the
events of the other: for example, a work order would be generated but never enter the Odoo export queue.
So there must be **exactly one per process**, and it must be impossible to create another by mistake.

### Participants

| Course material / Refactoring Guru | IMSI | Defined in |
|---|---|---|
| **Singleton** | `EventManager` | [`shared_kernel/infrastructure/events/event_manager.py:23`](../../backend/modules/shared_kernel/infrastructure/events/event_manager.py#L23) |
| `- instance: Singleton` | `_instance` (class attribute) | [`event_manager.py:26`](../../backend/modules/shared_kernel/infrastructure/events/event_manager.py#L26) |
| `- Singleton()` (private constructor) | `__new__` always refuses | [`event_manager.py:31`](../../backend/modules/shared_kernel/infrastructure/events/event_manager.py#L31) |
| `+ getInstance(): Singleton` | `get_instance()` | [`event_manager.py:36`](../../backend/modules/shared_kernel/infrastructure/events/event_manager.py#L36) |
| *(threads)* | `_lock` | [`event_manager.py:27`](../../backend/modules/shared_kernel/infrastructure/events/event_manager.py#L27) |
| **Client** | Each module, when it starts and when its services are built (table below) | |

### Class diagram

```mermaid
classDiagram
    class EventPublisher {
        <<interface>>
        +notify(event)*
    }
    class EventManager {
        -_instance: EventManager$
        -_lock: Lock$
        -_observers: dict
        -__new__()
        +get_instance()$ EventManager
        +subscribe(event_type, observer)
        +unsubscribe(event_type, observer)
        +notify(event)
    }
    EventPublisher <|.. EventManager
    EventManager --> EventManager : _instance
```

### How it is implemented

```python
class EventManager(EventPublisher):
    _instance: ClassVar["EventManager | None"] = None
    _lock: ClassVar[Lock] = Lock()

    def __new__(cls) -> NoReturn:
        """Python has no private constructors: this one always refuses."""
        raise TypeError("Use EventManager.get_instance().")

    @classmethod
    def get_instance(cls) -> "EventManager":
        if cls._instance is None:
            # Checked again with the lock: several threads can get here at the same time.
            with cls._lock:
                if cls._instance is None:
                    instance = object.__new__(cls)
                    instance._observers = {}  # complete before the other threads can see it
                    cls._instance = instance
        return cls._instance
```

- **Private constructor:** Python has none. `EventManager()` raises `TypeError` ([line 31](../../backend/modules/shared_kernel/infrastructure/events/event_manager.py#L31)),
  and only `get_instance()` creates the object, with `object.__new__`.
- **Threads:** each Gunicorn process serves 32 threads at the same time. `get_instance()` checks twice
  (*double-checked locking*, as Refactoring Guru recommends for multithreaded programs): the first check
  avoids the lock once the object exists; the second, inside the lock, stops a second thread that was
  waiting from creating another one. The object is completed **before** it is published in `_instance`.
- **One per process**, not one per server: Gunicorn runs two processes and Celery has its own. Each
  process has its own memory, so each one has its manager, and each one subscribes its observers when it
  starts (section 4). That is what IMSI needs: the events are handled in the process that produced them.

### Where it is used

| Use | Place |
|---|---|
| The modules subscribe their observers when IMSI starts | [`accounting_export/infrastructure/apps.py:16`](../../backend/modules/accounting_export/infrastructure/apps.py#L16), [`authentication/infrastructure/apps.py:18`](../../backend/modules/authentication/infrastructure/apps.py#L18), [`quotations/infrastructure/apps.py:16`](../../backend/modules/quotations/infrastructure/apps.py#L16), [`backups/infrastructure/apps.py:17`](../../backend/modules/backups/infrastructure/apps.py#L17) |
| The services receive it as their `EventPublisher` | [`quotations/infrastructure/dependencies.py:116`](../../backend/modules/quotations/infrastructure/dependencies.py#L116), [`work_orders/infrastructure/dependencies.py:58`](../../backend/modules/work_orders/infrastructure/dependencies.py#L58), [`user_accounts/infrastructure/dependencies.py:51`](../../backend/modules/user_accounts/infrastructure/dependencies.py#L51), [`backups/infrastructure/dependencies.py:60`](../../backend/modules/backups/infrastructure/dependencies.py#L60) |
| A command line tool notifies an event | [`reset_password.py:85`](../../backend/modules/user_accounts/infrastructure/management/commands/reset_password.py#L85) |

The services do not ask for the Singleton themselves: they receive it through their constructor, typed as
the `EventPublisher` port. That keeps the services free of infrastructure (rule 3 of the architecture),
and their tests can give them a fake (`SpyEventPublisher` in [`tests/shared_fakes.py`](../../backend/tests/shared_fakes.py)).

### Decisions

- Refactoring Guru's Python example uses a metaclass; IMSI uses `get_instance()` because it is the
  structure of the course material's diagram (`- instance`, `- Singleton()`, `+ getInstance()`).
- Refactoring Guru warns that a Singleton is hard to replace in tests. That is why the services receive
  it through their constructor; only `apps.py`, `dependencies.py` and one command call `get_instance()`.

### Tests

In [`backend/tests/test_design_patterns.py`](../../backend/tests/test_design_patterns.py):

| Test | What it proves |
|---|---|
| `test_the_event_manager_cannot_be_created_directly` | The "private" constructor |
| `test_it_is_always_the_same_object` | `get_instance()` always returns it |
| `test_many_threads_at_once_get_the_same_object` | 32 threads at once, with a slow creation on purpose: **one** object. Without the lock this test fails (checked on purpose) |

---

## 4. Observer

### Purpose and why IMSI uses it

Some actions must make other modules react, but the module that acts must not depend on them. When a
work order is generated, the Odoo export queue must receive it; when an account is deactivated, its
sessions must be closed; when a quotation is approved, the requester must receive the formal PDF. The
service that generates, deactivates or approves only **announces what happened** (an event); the
observers decide what to do.

### Participants

| Course material / Refactoring Guru | IMSI | Defined in |
|---|---|---|
| **Subject** / *EventManager* | `EventManager`: `subscribe()`, `unsubscribe()`, `notify()` | [`event_manager.py:48`](../../backend/modules/shared_kernel/infrastructure/events/event_manager.py#L48), [`:53`](../../backend/modules/shared_kernel/infrastructure/events/event_manager.py#L53), [`:58`](../../backend/modules/shared_kernel/infrastructure/events/event_manager.py#L58) |
| `registerObserver()` / `unregisterObserver()` / `notify()` | `subscribe()` / `unsubscribe()` / `notify()` | same lines |
| **Publisher** (Refactoring Guru's `Editor`) | The services, through the `EventPublisher` port | [`shared_kernel/ports/outbound/event_publisher.py:6`](../../backend/modules/shared_kernel/ports/outbound/event_publisher.py#L6) |
| *State* that is announced | The domain events (`DomainEvent` and its subclasses) | [`shared_kernel/domain/events.py:12`](../../backend/modules/shared_kernel/domain/events.py#L12) |
| **Observer** (interface) with `update()` | `EventObserver.update(event)` | [`shared_kernel/ports/inbound/event_observer.py:6`](../../backend/modules/shared_kernel/ports/inbound/event_observer.py#L6) |
| **Concrete observers** | Six classes (table below) | `observers.py` of each module |

Refactoring Guru moves the subscriptions out of the publisher into an `EventManager` that the publisher
uses (its `Editor` has an `events: EventManager`); IMSI does the same, with one manager for every
module. The course material's diagram keeps them in the subject: the methods are the same.

### Class diagram

```mermaid
classDiagram
    direction LR
    class EventPublisher {
        <<interface>>
        +notify(event)*
    }
    class EventManager {
        -_observers: dict~type, list~EventObserver~~
        +subscribe(event_type, observer)
        +unsubscribe(event_type, observer)
        +notify(event)
    }
    class EventObserver~Event~ {
        <<interface>>
        +update(event)*
    }
    class DomainEvent { +occurred_at: datetime }
    class EnqueueWorkOrder { +update(WorkOrderGenerated) }
    class WithdrawWorkOrder { +update(WorkOrderCancelled) }
    class CloseUserSessions {
        -reason: TerminationReason
        +update(UserDeactivated | UserPasswordChanged)
    }
    class SendApprovedQuotation { +update(QuotationApproved) }
    class SendRejectionEmail { +update(QuotationRejected) }
    class AlertAdministrators { +update(ScheduledBackupFailed) }
    class WorkOrderService
    class QuotationReviewService
    class UserAccountService
    class BackupService

    EventPublisher <|.. EventManager
    EventManager o--> "*" EventObserver : notifies
    EventObserver <|.. EnqueueWorkOrder
    EventObserver <|.. WithdrawWorkOrder
    EventObserver <|.. CloseUserSessions
    EventObserver <|.. SendApprovedQuotation
    EventObserver <|.. SendRejectionEmail
    EventObserver <|.. AlertAdministrators
    WorkOrderService --> EventPublisher
    QuotationReviewService --> EventPublisher
    UserAccountService --> EventPublisher
    BackupService --> EventPublisher
    EventManager ..> DomainEvent
```

### How it is implemented

**The manager** ([`event_manager.py:48`](../../backend/modules/shared_kernel/infrastructure/events/event_manager.py#L48)):
it keeps a list of observers **per type of event**.

```python
def subscribe(self, event_type: type[DomainEvent], observer: EventObserver) -> None:
    observers = self._observers.setdefault(event_type, [])
    if observer not in observers:  # subscribing twice notifies once
        observers.append(observer)


def unsubscribe(self, event_type: type[DomainEvent], observer: EventObserver) -> None:
    observers = self._observers.get(event_type, [])
    if observer in observers:
        observers.remove(observer)


def notify(self, event: DomainEvent) -> None:
    # A copy: an observer may unsubscribe while it is being notified.
    observers = tuple(self._observers.get(type(event), ()))
    for observer in observers:
        observer.update(event)
```

**The observer interface** ([`event_observer.py:6`](../../backend/modules/shared_kernel/ports/inbound/event_observer.py#L6)):

```python
class EventObserver[Event: DomainEvent](ABC):
    @abstractmethod
    def update(self, event: Event) -> None: ...
```

**A publisher** ([`quotation_review_service.py:229`](../../backend/modules/quotations/application/quotation_review_service.py#L229)):
the service rejects the quotation and announces it. It does not know that an email will be sent.

```python
quotation.reject(reason, now)
self._repository.update(quotation)
self._log(AuditAction.REJECTED, actor, quotation, before, quotation.rejection_reason)
self._events.notify(  # its observer emails the reason (US 2.29.5)
    QuotationRejected(quotation_id=quotation.id, number=quotation.number, occurred_at=now)
)
```

**A concrete observer** ([`quotations/application/observers.py:54`](../../backend/modules/quotations/application/observers.py#L54)):
the event only carries ids, so the observer reads the quotation again.

```python
class SendRejectionEmail(EventObserver[QuotationRejected]):
    def __init__(self, repository: QuotationRepository, notifier: Notifier) -> None:
        self._repository = repository
        self._notifier = notifier

    def update(self, event: QuotationRejected) -> None:
        quotation = _get_or_fail(self._repository, event.quotation_id)
        self._notifier.send(
            EmailMessage(
                to=(quotation.requester.email,),
                subject=f"Industrias Escolares · Su solicitud de cotización {quotation.number}",
                body=_rejected_body(quotation),
            )
        )
```

**The subscription** ([`quotations/infrastructure/apps.py:16`](../../backend/modules/quotations/infrastructure/apps.py#L16)),
when IMSI starts (`AppConfig.ready()`, also in the Celery worker):

```python
events = EventManager.get_instance()
events.subscribe(QuotationApproved, send_approved_quotation())
events.subscribe(QuotationRejected, send_rejection_email())
```

### Every event, its publisher and its observer

| Event (defined in) | Notified by | Observer (defined in) | Subscribed in | What the observer does |
|---|---|---|---|---|
| `WorkOrderGenerated` ([`work_orders/domain/events.py:10`](../../backend/modules/work_orders/domain/events.py#L10)) | `WorkOrderService.generate` ([`work_order_service.py:171`](../../backend/modules/work_orders/application/work_order_service.py#L171)) | `EnqueueWorkOrder` ([`accounting_export/infrastructure/observers.py:13`](../../backend/modules/accounting_export/infrastructure/observers.py#L13)) | [`accounting_export/infrastructure/apps.py:17`](../../backend/modules/accounting_export/infrastructure/apps.py#L17) | Puts the O.T. in the Odoo export queue |
| `WorkOrderCancelled` ([`work_orders/domain/events.py:19`](../../backend/modules/work_orders/domain/events.py#L19)) | `WorkOrderService.cancel` ([`work_order_service.py:209`](../../backend/modules/work_orders/application/work_order_service.py#L209)) | `WithdrawWorkOrder` ([`observers.py:18`](../../backend/modules/accounting_export/infrastructure/observers.py#L18)) | [`accounting_export/infrastructure/apps.py:18`](../../backend/modules/accounting_export/infrastructure/apps.py#L18) | Takes it out of the queue if it was not exported yet |
| `UserDeactivated` ([`user_accounts/domain/events.py:10`](../../backend/modules/user_accounts/domain/events.py#L10)) | `UserAccountService.deactivate_user` ([`user_account_service.py:185`](../../backend/modules/user_accounts/application/user_account_service.py#L185)) | `CloseUserSessions` ([`authentication/infrastructure/observers.py:10`](../../backend/modules/authentication/infrastructure/observers.py#L10)) | [`authentication/infrastructure/apps.py:20`](../../backend/modules/authentication/infrastructure/apps.py#L20) | Closes the account's sessions (FR-01-13) |
| `UserPasswordChanged` ([`user_accounts/domain/events.py:17`](../../backend/modules/user_accounts/domain/events.py#L17)) | `UserAccountService.change_password` ([`user_account_service.py:165`](../../backend/modules/user_accounts/application/user_account_service.py#L165)) and `reset_password` ([`reset_password.py:85`](../../backend/modules/user_accounts/infrastructure/management/commands/reset_password.py#L85)) | `CloseUserSessions` | [`authentication/infrastructure/apps.py:21`](../../backend/modules/authentication/infrastructure/apps.py#L21) | Closes its sessions, with another reason |
| `QuotationApproved` ([`quotations/domain/events.py:11`](../../backend/modules/quotations/domain/events.py#L11)) | `QuotationReviewService.approve_quotation` ([`quotation_review_service.py:208`](../../backend/modules/quotations/application/quotation_review_service.py#L208)) | `SendApprovedQuotation` ([`quotations/application/observers.py:28`](../../backend/modules/quotations/application/observers.py#L28)) | [`quotations/infrastructure/apps.py:17`](../../backend/modules/quotations/infrastructure/apps.py#L17) | Emails the formal quotation as a PDF (US 2.27.3) |
| `QuotationRejected` ([`quotations/domain/events.py:22`](../../backend/modules/quotations/domain/events.py#L22)) | `QuotationReviewService.reject_quotation` ([`quotation_review_service.py:229`](../../backend/modules/quotations/application/quotation_review_service.py#L229)) | `SendRejectionEmail` ([`observers.py:54`](../../backend/modules/quotations/application/observers.py#L54)) | [`quotations/infrastructure/apps.py:18`](../../backend/modules/quotations/infrastructure/apps.py#L18) | Emails the reason (US 2.29.5) |
| `ScheduledBackupFailed` ([`backups/domain/events.py:10`](../../backend/modules/backups/domain/events.py#L10)) | `BackupService.run_if_due`, only the first failure of each 18:00 ([`backup_service.py:178`](../../backend/modules/backups/application/backup_service.py#L178)) | `AlertAdministrators` ([`backups/application/observers.py:19`](../../backend/modules/backups/application/observers.py#L19)) | [`backups/infrastructure/apps.py:17`](../../backend/modules/backups/infrastructure/apps.py#L17) | Emails the Administradores (FR-01-07) |

The observers that only need the ports of their own module are in `application`
(`SendApprovedQuotation`, `SendRejectionEmail`, `AlertAdministrators`); they receive their dependencies in
their constructor, from [`quotations/infrastructure/dependencies.py:122`](../../backend/modules/quotations/infrastructure/dependencies.py#L122)
and [`backups/infrastructure/dependencies.py:65`](../../backend/modules/backups/infrastructure/dependencies.py#L65).
The ones that react to **another module's** events are in `infrastructure`, because they import that
module's events and call their own module's use cases.

### What happens when an event is notified

```mermaid
sequenceDiagram
    participant V as Review screen (REST)
    participant S as QuotationReviewService
    participant M as EventManager
    participant O as SendRejectionEmail
    participant N as CeleryEmailNotifier
    V->>S: reject_quotation(actor, id, reason)
    S->>S: reject, save, audit
    S->>M: notify(QuotationRejected)
    M->>O: update(event)
    O->>O: read the quotation again
    O->>N: send(email)
    N-->>N: waits for the commit
    S-->>V: detail (DTO)
    Note over V,N: if anything fails before the commit, nothing is saved and no email is sent
```

- **Synchronous, in the same transaction.** If an observer fails, the whole operation is undone: a work
  order is never left out of the export queue, and a quotation is never approved without its email.
  Checked by `test_if_an_observer_fails_nothing_is_saved`.
- **The emails leave after the commit** (`CeleryEmailNotifier`): an operation that is undone sends
  nothing. Checked with the real worker and mailbox (test plan, 1 December 2026).
- **Events carry ids, never passwords.** The emails with credentials (new account, changed password) are
  sent by their service, not by an observer.
- The emails of a corrupted backup and of a restore are still sent directly by their services: they
  were not part of this change.

### How to add a new event

1. Define it in `domain/events.py` of its module, inheriting from `DomainEvent`.
2. Notify it from the service with `self._events.notify(...)`.
3. Write its observer, inheriting from `EventObserver`, and subscribe it in `AppConfig.ready()`.
4. Add it to `test_every_event_of_imsi_has_its_observer`.

### Tests

| Test | What it proves |
|---|---|
| `test_each_observer_only_receives_its_type_of_event` | Subscriptions per type of event |
| `test_subscribing_twice_does_not_repeat_the_notification` | No duplicated reactions |
| `test_an_unsubscribed_observer_is_not_notified_any_more` | `unsubscribe()` |
| `test_an_observer_can_unsubscribe_while_it_is_notified` | `notify()` works on a copy (fails without it, checked on purpose) |
| `test_every_event_of_imsi_has_its_observer` | Every event of IMSI and its observer, as subscribed when IMSI starts |
| `test_if_an_observer_fails_nothing_is_saved` | Same transaction |
| `test_without_observers_the_service_sends_no_email` ([`test_review_service.py`](../../backend/tests/quotations/test_review_service.py)) | The service does not know who reacts |

---

## 5. Adapter

### Purpose and why IMSI uses it

Each module declares in its `ports/outbound` the interface it needs, in its own words. Some of those
interfaces are answered by something with a **different interface**: the HTTP API of the AI provider,
or the inbound port of another module. An adapter makes them fit, so the module never depends on the
other side's details.

### Participants

Object adapter, as in Refactoring Guru (the adapter **contains** the service):

| Course material / Refactoring Guru | AI provider | WhatsApp prices | Real dispatches | Odoo export queue | Price history products |
|---|---|---|---|---|---|
| **Client interface** (`Target`) | `LanguageModel` ([`language_model.py:14`](../../backend/modules/shared_kernel/ports/outbound/language_model.py#L14)) | `ImportedPriceHistory` ([`quotations/ports/outbound/ports.py:73`](../../backend/modules/quotations/ports/outbound/ports.py#L73)) | `DispatchSamples` ([`ports.py:108`](../../backend/modules/quotations/ports/outbound/ports.py#L108)) | `QueuedWorkOrders` ([`accounting_export/ports/outbound/ports.py:89`](../../backend/modules/accounting_export/ports/outbound/ports.py#L89)) | `Products` ([`price_history/ports/outbound/ports.py:115`](../../backend/modules/price_history/ports/outbound/ports.py#L115)) |
| **Adapter** | `OpenAICompatibleLanguageModel` ([`openai_compatible.py:87`](../../backend/modules/shared_kernel/infrastructure/llm/openai_compatible.py#L87)) | `WhatsAppPriceHistory` ([`imported_prices.py:12`](../../backend/modules/quotations/infrastructure/pricing/imported_prices.py#L12)) | `WorkOrderDispatchSamples` ([`dispatch_samples.py:10`](../../backend/modules/quotations/infrastructure/persistence/dispatch_samples.py#L10)) | `WorkOrdersForQueue` ([`accounting_export/infrastructure/persistence/repositories.py:142`](../../backend/modules/accounting_export/infrastructure/persistence/repositories.py#L142)) | `CatalogProducts` ([`price_history/infrastructure/persistence/repositories.py:188`](../../backend/modules/price_history/infrastructure/persistence/repositories.py#L188)) |
| **Service** (`Adaptee`) | The HTTP API of the provider (OpenAI-compatible `chat/completions`) | `ConfirmedPriceSamples` ([`price_history_use_cases.py:112`](../../backend/modules/price_history/ports/inbound/price_history_use_cases.py#L112)) | `DispatchHistory` ([`work_order_history.py:27`](../../backend/modules/work_orders/ports/inbound/work_order_history.py#L27)) | `ExportableWorkOrders` ([`exportable_work_orders.py:50`](../../backend/modules/work_orders/ports/inbound/exportable_work_orders.py#L50)) | `ProductCatalog` ([`product_catalog.py:22`](../../backend/modules/products/ports/inbound/product_catalog.py#L22)) |
| **Client** | `ItemProposer`, `AiPriceEstimator`, `AiPriceSampleExtractor` | `ImportedHistoryPriceEstimator`, `AiPriceEstimator` | `MedianDispatchDateEstimator` | `ExportQueueService` | `PriceHistoryService` |
| Connected in | [`llm/__init__.py:14`](../../backend/modules/shared_kernel/infrastructure/llm/__init__.py#L14) | [`quotations/infrastructure/dependencies.py:58`](../../backend/modules/quotations/infrastructure/dependencies.py#L58) | [`dependencies.py:83`](../../backend/modules/quotations/infrastructure/dependencies.py#L83) | [`accounting_export/infrastructure/dependencies.py:22`](../../backend/modules/accounting_export/infrastructure/dependencies.py#L22) | [`price_history/infrastructure/dependencies.py:31`](../../backend/modules/price_history/infrastructure/dependencies.py#L31) |

### Class diagram

```mermaid
classDiagram
    direction LR
    class LanguageModel {
        <<interface>>
        +available: bool
        +complete_json(system, user, max_tokens)* dict
    }
    class OpenAICompatibleLanguageModel {
        -url, api_key, model, timeout
        +available: bool
        +complete_json(system, user, max_tokens) dict
    }
    class ProviderHTTPAPI {
        <<external service>>
        POST /chat/completions
    }
    class ItemProposer
    LanguageModel <|.. OpenAICompatibleLanguageModel
    OpenAICompatibleLanguageModel --> ProviderHTTPAPI : translates to
    ItemProposer --> LanguageModel

    class ImportedPriceHistory {
        <<interface>>
        +unit_prices(product_id, since)* list
        +reference_samples(since, limit)* list~PriceSample~
    }
    class WhatsAppPriceHistory {
        -samples: ConfirmedPriceSamples
    }
    class ConfirmedPriceSamples {
        <<inbound port of price_history>>
        +unit_prices(product_id, since) list
        +references(since, limit) list
    }
    ImportedPriceHistory <|.. WhatsAppPriceHistory
    WhatsAppPriceHistory o--> ConfirmedPriceSamples
```

### How it is implemented

**Between two modules** ([`imported_prices.py:12`](../../backend/modules/quotations/infrastructure/pricing/imported_prices.py#L12)):
the quotations module wants `PriceSample` objects; the price history module answers with its own type,
with other names (`product_name` instead of `description`).

```python
class WhatsAppPriceHistory(ImportedPriceHistory):
    def __init__(self, samples: ConfirmedPriceSamples) -> None:
        self._samples = samples

    def unit_prices(self, product_id: UUID, since: date) -> list[Decimal]:
        return self._samples.unit_prices(product_id, since)

    def reference_samples(self, since: date, limit: int) -> list[PriceSample]:
        return [
            PriceSample(
                product_id=r.product_id,
                product_code=r.product_code,
                description=r.product_name,  # the translation
                unit_of_measure="",
                quantity=r.quantity,
                unit_price=r.unit_price,
            )
            for r in self._samples.references(since, limit)
        ]
```

**With an external service** ([`openai_compatible.py:112`](../../backend/modules/shared_kernel/infrastructure/llm/openai_compatible.py#L112)):
the rest of IMSI only calls `complete_json(system, user)`. The adapter turns it into the provider's
HTTP request, and its answer or its errors back into a `dict` or a `LanguageModelError`.

```python
def complete_json(self, system: str, user: str, max_tokens: int = 1500) -> dict[str, Any]:
    body = {
        "model": self._model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "temperature": 0.1,
        "max_tokens": max_tokens,
        "response_format": {"type": "json_object"},
    }
    ...
    choice = payload["choices"][0]
    return parse_json_object(choice["message"]["content"])
```

It also protects the API key: HTTPS only (except a model on the same computer), no redirects, and the
request is never logged.

### Decisions

- Changing the AI provider or the model is a change of `.env`
  (`LLM_BASE_URL`, `LLM_MODEL`, `LLM_API_KEY`) while it is OpenAI-compatible; another kind of API only
  needs another adapter of `LanguageModel`.
- The adapters between modules keep rule 4 of the architecture: a module only reaches another one
  through its inbound port, and never needs to know its types.
- The same structure is used by other classes of IMSI (for example `AdministratorsAsRecipients` and
  `AuthSessionCloser` in the backups module); this document presents the five above.

### Tests

[`tests/quotations/test_ai.py`](../../backend/tests/quotations/test_ai.py) (the adapter against a fake
HTTP API: request, answer, errors, the session header) and
[`tests/test_llm_security.py`](../../backend/tests/test_llm_security.py) (no redirects, HTTPS only).
The module adapters are covered by the API tests of each module: for example, the WhatsApp prices in
`test_whatsapp_samples_only_fill_products_without_approved_prices`
([`test_import.py:186`](../../backend/tests/price_history/test_import.py#L186)).

---

## 6. Proxy

### Purpose and why IMSI uses it

The public portal recalculates the estimate each time the requester changes a quantity. Asking the AI
each time would be slow (seconds) and would cost money. A **caching proxy** stands in front of the AI
estimator with the **same interface**: it answers what it already knows and only asks the AI for the
rest.

### Participants

| Course material / Refactoring Guru | IMSI | Defined in |
|---|---|---|
| **Service interface** | `PriceEstimator` | [`quotations/ports/outbound/ports.py:89`](../../backend/modules/quotations/ports/outbound/ports.py#L89) |
| **Service** | `AiPriceEstimator` | [`quotations/application/estimators.py:119`](../../backend/modules/quotations/application/estimators.py#L119) |
| **Proxy** | `CachedPriceEstimator` | [`quotations/infrastructure/pricing/cached_estimator.py:20`](../../backend/modules/quotations/infrastructure/pricing/cached_estimator.py#L20) |
| Reference to the service | `self._inner` | [`cached_estimator.py:25`](../../backend/modules/quotations/infrastructure/pricing/cached_estimator.py#L25) |
| **Client** | `FallbackPriceEstimator`, the last estimator it tries | [`quotations/infrastructure/dependencies.py:70`](../../backend/modules/quotations/infrastructure/dependencies.py#L70) |

### Class diagram

```mermaid
classDiagram
    class PriceEstimator {
        <<interface>>
        +estimate(requests)* dict
    }
    class AiPriceEstimator {
        +estimate(requests) dict
    }
    class CachedPriceEstimator {
        -inner: PriceEstimator
        -ttl: int
        -prefix: str
        +estimate(requests) dict
    }
    class FallbackPriceEstimator
    PriceEstimator <|.. AiPriceEstimator
    PriceEstimator <|.. CachedPriceEstimator
    CachedPriceEstimator o--> PriceEstimator : inner (the AI)
    FallbackPriceEstimator --> PriceEstimator
```

### How it is implemented

[`cached_estimator.py:32`](../../backend/modules/quotations/infrastructure/pricing/cached_estimator.py#L32):

```python
def estimate(self, requests: list[PriceRequest]) -> dict[UUID, PriceEstimate]:
    result: dict[UUID, PriceEstimate] = {}
    missing: list[PriceRequest] = []
    cached = cache.get_many([self._key(pid) for pid, _ in requests])  # Redis
    for product_id, quantity in requests:
        value = cached.get(self._key(product_id))
        if value is None:
            missing.append((product_id, quantity))
        elif value != _NONE:
            low, high, source = value
            result[product_id] = PriceEstimate(...)
    if missing:
        found = self._inner.estimate(missing)  # only the rest
        result.update(found)
        cache.set_many({...}, self._ttl)  # also "no estimate", as _NONE
    return result
```

Where it is connected ([`dependencies.py:59`](../../backend/modules/quotations/infrastructure/dependencies.py#L59)):

```python
ai = AiPriceEstimator(language_model(), history, product_catalog(), ...)
return FallbackPriceEstimator(
    [
        StatisticalPriceEstimator(history, settings.PRICE_LOOKBACK_DAYS),
        ImportedHistoryPriceEstimator(imported),
        CachedPriceEstimator(
            ai, settings.AI_PRICE_CACHE_SECONDS, prefix=f"ai-price:{settings.LLM_MODEL}"
        ),
    ]
)
```

### Decisions and limits

- **Proxy, not Decorator:** it does not add behaviour for the client; it controls when the real service
  is used. In Refactoring Guru's own example (`CachedYouTubeClass`) the service is also passed in the
  constructor, as here.
- It keeps results for `AI_PRICE_CACHE_SECONDS` (6 hours by default), also the products the AI could not
  price, so it does not ask again for them. Errors are **not** kept: the next request tries again.
- The key includes the model, so a change of model does not reuse old answers.
- **Known limit:** the key is the product, not the quantity: an estimate made for 10 units can be reused
  for 500 for six hours (not changed, user decision of December 2026).

### Tests

`test_cached_estimator_asks_once_per_product` ([`test_ai.py:116`](../../backend/tests/quotations/test_ai.py#L116)):
two estimates of the same products call the AI once, and "no estimate" is cached too.

---

## 7. Facade

### Purpose and why IMSI uses it

The home dashboard needs data of six modules (quotations, work orders, export queue, backups, WhatsApp
prices and the activity log), and each section only if the user's role may see it. Without a facade,
the screen's view would have to know all of them and repeat the permissions. The facade offers **one
simple interface** and hides that subsystem.

### Participants

| Course material / Refactoring Guru | IMSI | Defined in |
|---|---|---|
| **Facade** | `ReportsService` | [`reports/application/reports_service.py:44`](../../backend/modules/reports/application/reports_service.py#L44) |
| Its simple interface | `HomeDashboard.dashboard()` and `WeeklyReports` | [`reports/ports/inbound/reports.py:105`](../../backend/modules/reports/ports/inbound/reports.py#L105), [`:110`](../../backend/modules/reports/ports/inbound/reports.py#L110) |
| **Subsystem** (does not know the facade) | The inbound ports `QuotationIndicators`, `WorkOrderIndicators`, `WorkOrderManagement`, `BackupIndicators`, `PriceHistoryIndicators`, `AuditLog`, `AdministratorDirectory`, plus `Notifier` and `ReportPdfRenderer` | received by its `__init__` ([`reports_service.py:45`](../../backend/modules/reports/application/reports_service.py#L45)) |
| **Clients** | `DashboardView`, `WeeklyReportView`, `WeeklyReportPdfView` and the Monday task | [`reports/infrastructure/api/views.py:94`](../../backend/modules/reports/infrastructure/api/views.py#L94), [`:107`](../../backend/modules/reports/infrastructure/api/views.py#L107), [`:124`](../../backend/modules/reports/infrastructure/api/views.py#L124); [`tasks.py:11`](../../backend/modules/reports/infrastructure/tasks.py#L11) |
| Created in | `reports_service()` | [`reports/infrastructure/dependencies.py:24`](../../backend/modules/reports/infrastructure/dependencies.py#L24) |

### Class diagram

```mermaid
classDiagram
    direction LR
    class DashboardView
    class WeeklyReportView
    class HomeDashboard {
        <<interface>>
        +dashboard(actor)* DashboardView
    }
    class WeeklyReports {
        <<interface>>
        +weekly_report(actor, day)*
        +weekly_report_pdf(actor, day)*
        +send_last_week()*
    }
    class ReportsService
    class QuotationIndicators { <<subsystem>> }
    class WorkOrderIndicators { <<subsystem>> }
    class WorkOrderManagement { <<subsystem>> }
    class BackupIndicators { <<subsystem>> }
    class PriceHistoryIndicators { <<subsystem>> }
    class AuditLog { <<subsystem>> }
    HomeDashboard <|.. ReportsService
    WeeklyReports <|.. ReportsService
    DashboardView --> HomeDashboard
    WeeklyReportView --> WeeklyReports
    ReportsService --> QuotationIndicators
    ReportsService --> WorkOrderIndicators
    ReportsService --> WorkOrderManagement
    ReportsService --> BackupIndicators
    ReportsService --> PriceHistoryIndicators
    ReportsService --> AuditLog
```

### How it is implemented

The client makes **one call** ([`views.py:103`](../../backend/modules/reports/infrastructure/api/views.py#L103)):

```python
DashboardSerializer(home_dashboard().dashboard(get_current_actor(request))).data
```

The facade asks each part of the subsystem, only for what the role may see
([`reports_service.py:72`](../../backend/modules/reports/application/reports_service.py#L72)):

```python
def dashboard(self, actor: Actor) -> DashboardView:
    can = actor.has_permission
    if can(Permission.QUOTATION_MANAGE):
        pending_quotations = self._quotations.pending_review_count()
        received = self._quotations.received_between(now - timedelta(days=7), now)
    if can(Permission.WORK_ORDER_MANAGE):
        counts = self._work_orders.counts(today)
        available = self._management.available_quotations(actor, None, PageRequest(1, NEXT_TASKS))
    if can(Permission.BACKUP_MANAGE):
        status = self._backups.status()
    ...
    return DashboardView(...)
```

| Call to the subsystem | Line |
|---|---|
| `self._quotations.pending_review_count()` | [`reports_service.py:80`](../../backend/modules/reports/application/reports_service.py#L80) |
| `self._work_orders.counts(today)` | [`reports_service.py:91`](../../backend/modules/reports/application/reports_service.py#L91) |
| `self._management.available_quotations(...)` | [`reports_service.py:93`](../../backend/modules/reports/application/reports_service.py#L93) |
| `self._backups.status()` | [`reports_service.py:118`](../../backend/modules/reports/application/reports_service.py#L118) |
| `self._audit_log.search(...)` | [`reports_service.py:141`](../../backend/modules/reports/application/reports_service.py#L141) |
| `self._price_history.pending_review_count()` | [`reports_service.py:157`](../../backend/modules/reports/application/reports_service.py#L157) |
| `self._pdf.render(report)` (weekly report) | [`reports_service.py:176`](../../backend/modules/reports/application/reports_service.py#L176) |

### Decisions

- The facade adds no business rules of its own and has no tables: the subsystem keeps them.
- The modules of the subsystem do not know that the facade exists; they only offer their inbound ports
  (rule 4 of the architecture).
- Refactoring Guru warns that a facade can grow into a class that knows everything: this one is limited
  to the dashboard and the weekly report.

### Tests

[`tests/reports/test_reports.py`](../../backend/tests/reports/test_reports.py):
`test_admin_dashboard_and_weekly_report` (line 43), `test_operator_sees_only_work_order_sections`
(line 66) and `test_monday_email_goes_to_the_administrators_with_the_pdf` (line 76).

---

## 8. How to check them

```powershell
docker compose exec backend pytest tests/test_design_patterns.py -v
```

```powershell
docker compose exec backend lint-imports
```

```powershell
python docs/design-patterns/check_references.py
```

The last command is run by hand (it is not part of the CI). [`references.lock.json`](references.lock.json)
keeps the exact text of every line this document links to, as it was when a person checked that the link was right.
If the code moves, the command says where each line is now, or that it changed. Then:

1. Correct the line numbers in this document (and the text, if the code changed).
2. Read every corrected link: it must point to what its row describes.
3. Save the new lines: `python docs/design-patterns/check_references.py --update`.
