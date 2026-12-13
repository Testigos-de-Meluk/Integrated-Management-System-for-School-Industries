"""What IMSI needs to keep working with millions of rows (NFR-07-02, found in phase 5).

The times are measured by ``load/run.py queries``; these tests only protect what makes them short.
"""

from importlib import import_module
from uuid import uuid4

import pytest
from django.apps import apps
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from modules.quotations.application.estimators import StatisticalPriceEstimator
from modules.quotations.application.quotation_request_service import QuotationRequestService
from modules.quotations.infrastructure.models import QuotationModel
from modules.quotations.infrastructure.persistence.repositories import DjangoQuotationRepository
from modules.quotations.ports.inbound.quotation_review import QuotationFilters
from modules.shared_kernel.domain.pagination import PageRequest
from modules.shared_kernel.infrastructure.audit.reader import DjangoAuditReader
from modules.shared_kernel.ports.outbound.audit_reader import AuditQuery
from modules.work_orders.infrastructure.models import WorkOrderModel
from modules.work_orders.infrastructure.persistence.repositories import DjangoWorkOrderRepository
from modules.work_orders.ports.inbound.work_order_management import WorkOrderFilters

from .quotations.fakes import (
    FakeCatalog,
    FakePdf,
    FixedHistory,
    MemoryRepository,
    NoDispatch,
    Numbers,
)
from .quotations.test_service import command
from .shared_fakes import SpyAuditLogger, SpyNotifier

pytestmark = pytest.mark.django_db

PAGE = PageRequest(1, 20)


def quotations(**filters):
    return lambda: DjangoQuotationRepository().search(QuotationFilters(**filters), PAGE)


SEARCHES = {
    "requester": ("quotation_requester_text_idx", quotations(contact="laura")),
    "product": ("quotation_item_text_idx", quotations(product="silla")),
    "quotations": ("quotation_list_idx", quotations()),
    "available quotations": (
        "quotation_available_idx",
        lambda: DjangoQuotationRepository().search_available(None, PAGE),
    ),
    "work orders": (
        "work_order_list_idx",
        lambda: DjangoWorkOrderRepository().search(WorkOrderFilters(), PAGE),
    ),
    "activity log": (
        "audit_text_idx",
        lambda: DjangoAuditReader().search(AuditQuery(text="silla"), PAGE),
    ),
}


@pytest.mark.parametrize(("index", "search"), SEARCHES.values(), ids=SEARCHES)
def test_the_real_search_can_use_its_index(index, search):
    """An index on a slightly different expression would never be used, without any error."""
    with CaptureQueriesContext(connection) as queries:
        search()
    plans = []
    with connection.cursor() as cursor:
        # With so few rows PostgreSQL prefers to read them all: only possible plans matter here.
        cursor.execute("SET LOCAL enable_seqscan = off")
        cursor.execute("SET LOCAL enable_sort = off")
        cursor.execute("SET LOCAL enable_nestloop = off")  # it would look for each item by its id
        if index.endswith("text_idx"):  # text indexes are only read as bitmaps
            cursor.execute("SET LOCAL enable_indexscan = off")
            cursor.execute("SET LOCAL enable_indexonlyscan = off")
        for query in queries.captured_queries:
            if query["sql"].startswith("SELECT"):
                cursor.execute("EXPLAIN " + query["sql"].replace("%", "%%"), [])
                plans += [row[0] for row in cursor.fetchall()]

    assert any(index in line for line in plans), "\n".join(plans)


def test_the_migration_marks_the_quotations_that_already_have_an_order():
    """It also runs when a backup from before the column existed is restored."""
    now = timezone.now()
    ordered, annulled, without_order = (
        QuotationModel.objects.create(
            quotation_number=f"COT-20261130-0000{number}",
            issued_at=now,
            valid_until=now.date(),
            status="APPROVED",
        ).pk
        for number in (1, 2, 3)
    )
    for number, (quotation_id, status) in enumerate(
        [(ordered, "CANCELLED"), (ordered, "PENDING"), (annulled, "CANCELLED")]
    ):
        WorkOrderModel.objects.create(
            order_number=f"OT-20261130-0000{number}",
            quotation_id=quotation_id,
            customer_id=uuid4(),
            agreed_delivery_date=now.date(),
            status=status,
            created_at=now,
        )
    migration = import_module("modules.work_orders.infrastructure.migrations.0005_volume")

    migration.mark_quotations(apps, None)

    marked = QuotationModel.objects.filter(has_active_work_order=True)
    assert [quotation.pk for quotation in marked] == [ordered]


def test_the_number_is_taken_last():
    """Taking it locks the counter until the request ends: the other requests wait meanwhile."""
    steps = []

    class Dispatch(NoDispatch):
        def suggest(self, items, today):
            steps.append("dispatch date")

    class CountedNumbers(Numbers):
        def next_number(self, issued_at):
            steps.append("number")
            return super().next_number(issued_at)

    service = QuotationRequestService(
        repository=MemoryRepository(),
        numbers=CountedNumbers(),
        catalog=FakeCatalog(),
        price_estimator=StatisticalPriceEstimator(FixedHistory()),
        dispatch_estimator=Dispatch(),
        documents=FakePdf(),
        notifier=SpyNotifier(),
        audit_logger=SpyAuditLogger(),
    )

    service.request_quotation(command(), "10.0.0.1")

    assert steps == ["dispatch date", "number"]
