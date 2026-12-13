"""The structure and the behaviour of the Singleton, Observer and Factory Method of NFR-05-01."""

import time
from dataclasses import dataclass
from threading import Barrier, Lock, Thread
from uuid import uuid4

import pytest

from modules.accounting_export.infrastructure.observers import EnqueueWorkOrder, WithdrawWorkOrder
from modules.authentication.domain.session import TerminationReason
from modules.authentication.infrastructure.observers import CloseUserSessions
from modules.backups.application.observers import AlertAdministrators
from modules.backups.domain.events import ScheduledBackupFailed
from modules.customers.application.creators import LegalEntityCreator, NaturalPersonCreator
from modules.customers.domain.customer import LegalEntity, NaturalPerson
from modules.customers.domain.exceptions import DuplicateTaxId
from modules.customers.ports.inbound.customer_use_cases import RegisterCustomerCommand
from modules.products.application.creators import ProductCreator
from modules.products.domain.product import Product
from modules.products.ports.inbound.product_use_cases import RegisterProductCommand
from modules.quotations.application.creators import NewQuotation, QuotationCreator
from modules.quotations.application.observers import SendApprovedQuotation, SendRejectionEmail
from modules.quotations.domain.events import QuotationApproved, QuotationRejected
from modules.quotations.domain.quotation import Quotation
from modules.quotations.infrastructure.models import QuotationModel
from modules.shared_kernel.application.entity_creator import Author, EntityCreator
from modules.shared_kernel.domain.audit import ActorType, AuditAction
from modules.shared_kernel.domain.entities import AuditedEntity
from modules.shared_kernel.domain.events import DomainEvent
from modules.shared_kernel.domain.exceptions import ConflictError
from modules.shared_kernel.domain.security import Actor, RoleType
from modules.shared_kernel.infrastructure.events.event_manager import EventManager
from modules.shared_kernel.ports.inbound.event_observer import EventObserver
from modules.user_accounts.application.creators import NewUser, UserCreator
from modules.user_accounts.domain.events import UserDeactivated, UserPasswordChanged
from modules.user_accounts.domain.user import User
from modules.work_orders.application.creators import WorkOrderCreator
from modules.work_orders.domain.events import WorkOrderCancelled, WorkOrderGenerated
from modules.work_orders.domain.work_order import WorkOrder

from .shared_fakes import SpyAuditLogger
from .work_orders.test_api import (  # noqa: F401 (fixtures)
    LATER,
    admin,
    approved_quotation,
    catalog,
)

ADMIN = Actor.for_role(RoleType.ADMIN, user_id=uuid4(), display_name="Ana Admin")

# --- Singleton ------------------------------------------------------------------------------------


def test_the_event_manager_cannot_be_created_directly():
    with pytest.raises(TypeError, match="get_instance"):
        EventManager()


def test_it_is_always_the_same_object():
    assert EventManager.get_instance() is EventManager.get_instance()


def test_many_threads_at_once_get_the_same_object():
    built = []

    class SlowManager(EventManager):
        """Not created yet, and slow to create, so all the threads arrive meanwhile."""

        _instance = None
        _lock = Lock()

        def __setattr__(self, name, value):
            built.append(self)
            time.sleep(0.05)
            super().__setattr__(name, value)

    threads_number = 32  # the threads of one Gunicorn process
    barrier, received = Barrier(threads_number), []

    def ask():
        barrier.wait()
        received.append(SlowManager.get_instance())

    threads = [Thread(target=ask) for _ in range(threads_number)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert len(built) == 1
    assert len(received) == threads_number and len({id(m) for m in received}) == 1


# --- Observer -------------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True, kw_only=True)
class SomethingHappened(DomainEvent):
    pass


@dataclass(frozen=True, slots=True, kw_only=True)
class SomethingElseHappened(DomainEvent):
    pass


class Spy(EventObserver[DomainEvent]):
    def __init__(self):
        self.events = []

    def update(self, event):
        self.events.append(event)


@pytest.fixture
def manager():
    """A new one: the real one is shared by the whole process."""

    class TestManager(EventManager):
        _instance = None
        _lock = Lock()

    return TestManager.get_instance()


def test_each_observer_only_receives_its_type_of_event(manager):
    one, two = Spy(), Spy()
    manager.subscribe(SomethingHappened, one)
    manager.subscribe(SomethingHappened, two)
    manager.subscribe(SomethingElseHappened, two)
    first, second = SomethingHappened(), SomethingElseHappened()

    manager.notify(first)
    manager.notify(second)

    assert one.events == [first]
    assert two.events == [first, second]


def test_subscribing_twice_does_not_repeat_the_notification(manager):
    spy = Spy()
    manager.subscribe(SomethingHappened, spy)
    manager.subscribe(SomethingHappened, spy)

    manager.notify(SomethingHappened())

    assert len(spy.events) == 1


def test_an_unsubscribed_observer_is_not_notified_any_more(manager):
    spy = Spy()
    manager.subscribe(SomethingHappened, spy)
    manager.unsubscribe(SomethingHappened, spy)
    manager.unsubscribe(SomethingHappened, spy)  # again: nothing happens
    manager.unsubscribe(SomethingElseHappened, spy)

    manager.notify(SomethingHappened())

    assert spy.events == []


def test_an_observer_can_unsubscribe_while_it_is_notified(manager):
    class Once(Spy):
        def update(self, event):
            super().update(event)
            manager.unsubscribe(type(event), self)

    once, always = Once(), Spy()
    manager.subscribe(SomethingHappened, once)
    manager.subscribe(SomethingHappened, always)

    manager.notify(SomethingHappened())
    manager.notify(SomethingHappened())

    assert (len(once.events), len(always.events)) == (1, 2)


def test_every_event_of_imsi_has_its_observer():
    """As each module subscribes them when IMSI starts."""
    observers = EventManager.get_instance()._observers

    assert {event: [type(o) for o in found] for event, found in observers.items()} == {
        WorkOrderGenerated: [EnqueueWorkOrder],
        WorkOrderCancelled: [WithdrawWorkOrder],
        UserDeactivated: [CloseUserSessions],
        UserPasswordChanged: [CloseUserSessions],
        QuotationApproved: [SendApprovedQuotation],
        QuotationRejected: [SendRejectionEmail],
        ScheduledBackupFailed: [AlertAdministrators],
    }
    reasons = [observers[e][0]._reason for e in (UserDeactivated, UserPasswordChanged)]
    assert reasons == [TerminationReason.ACCOUNT_DEACTIVATED, TerminationReason.PASSWORD_CHANGED]


@pytest.mark.django_db
def test_if_an_observer_fails_nothing_is_saved(admin, catalog, monkeypatch):  # noqa: F811
    """They run in the same transaction: a quotation is never approved without its email."""

    def fail(self, event):
        raise ConflictError("No fue posible preparar el correo.")

    monkeypatch.setattr(SendApprovedQuotation, "update", fail)

    with pytest.raises(AssertionError):  # its own check: the approval did not answer 200
        approved_quotation(admin, catalog)

    assert QuotationModel.objects.get().status == "PENDING_REVIEW"


# --- Factory Method -------------------------------------------------------------------------------


class Memory:
    """Any repository: the creator only needs ``add``."""

    def __init__(self):
        self.saved = []

    def add(self, entity):
        self.saved.append(entity)

    def get_by_tax_id(self, tax_id):
        return next((c for c in self.saved if c.tax_id == tax_id), None)


def customer(customer_type, tax_id):
    return RegisterCustomerCommand(
        customer_type=customer_type,
        tax_id=tax_id,
        name="Cliente de prueba",
        address="Calle 1 # 2-3",
        primary_phone="3000000000",
        email="cliente@example.com",
    )


CASES = {
    "product": (
        ProductCreator,
        Product,
        "Product",
        RegisterProductCommand(code="SIL-001", name="Silla", unit_of_measure="Unidad"),
    ),
    "natural person": (
        NaturalPersonCreator,
        NaturalPerson,
        "Customer",
        customer("NATURAL_PERSON", "1.020.304.050"),
    ),
    "legal entity": (
        LegalEntityCreator,
        LegalEntity,
        "Customer",
        customer("LEGAL_ENTITY", "800197268-4"),
    ),
    "user": (
        UserCreator,
        User,
        "User",
        NewUser("Marta Ruiz", "marta@example.com", "Secretaria", RoleType.OPERATOR, "a-hash"),
    ),
}


def test_the_creator_and_the_product_are_abstract():
    with pytest.raises(TypeError):
        EntityCreator(Memory(), SpyAuditLogger())
    with pytest.raises(TypeError):
        AuditedEntity()


@pytest.mark.parametrize(
    ("creator", "entity"),
    [(c, e) for c, e, *_ in CASES.values()]
    + [(QuotationCreator, Quotation), (WorkOrderCreator, WorkOrder)],
)
def test_every_creator_and_entity_is_in_the_same_hierarchy(creator, entity):
    assert issubclass(creator, EntityCreator) and issubclass(entity, AuditedEntity)
    assert "create_entity" in vars(creator)  # its own factory method…
    assert "register" not in vars(creator)  # …with the logic of the base creator


@pytest.mark.parametrize(("creator", "entity", "name", "data"), CASES.values(), ids=CASES)
def test_the_same_logic_saves_and_audits_each_entity(creator, entity, name, data):
    repository, audit = Memory(), SpyAuditLogger()

    created = creator(repository, audit).register(data, Author(ADMIN))

    assert type(created) is entity
    assert repository.saved == [created]
    (record,) = audit.records
    assert (record.action, record.entity_type) == (AuditAction.CREATED, name)
    assert (record.entity_id, record.actor) == (str(created.id), ADMIN)
    assert record.new_values == created.snapshot()
    assert "a-hash" not in str(record)  # secrets are never audited


def test_two_customers_cannot_have_the_same_document():
    repository, audit = Memory(), SpyAuditLogger()
    creator = NaturalPersonCreator(repository, audit)
    creator.register(customer("NATURAL_PERSON", "1.020.304.050"), Author(ADMIN))

    with pytest.raises(DuplicateTaxId):  # the same one, written in another way
        creator.register(customer("NATURAL_PERSON", "1020304050"), Author(ADMIN))

    assert len(repository.saved) == len(audit.records) == 1


def test_what_could_not_be_saved_is_not_audited():
    class Full(Memory):
        def add(self, entity):
            raise ConflictError("No se pudo guardar.")

    audit = SpyAuditLogger()
    with pytest.raises(ConflictError):
        ProductCreator(Full(), audit).register(CASES["product"][3], Author(ADMIN))

    assert audit.records == []


def test_the_author_can_be_the_public_portal():
    audit = SpyAuditLogger()
    author = Author(actor_type=ActorType.ANONYMOUS, label="portal", source_ip="10.0.0.1")

    ProductCreator(Memory(), audit).register(CASES["product"][3], author)

    (record,) = audit.records
    assert record.actor is None and record.resolved_actor_type is ActorType.ANONYMOUS
    assert (record.resolved_actor_label, record.resolved_source_ip) == ("portal", "10.0.0.1")


def test_the_secrets_of_the_new_entities_are_never_printed():
    user = CASES["user"][3]
    quotation = NewQuotation(
        requester=None,
        items=[],
        now=None,
        access_key="a-secret-key",
        suggested_dispatch_date=None,
        validity_days=15,
    )
    assert "a-hash" not in repr(user)
    assert "a-secret-key" not in repr(quotation)
