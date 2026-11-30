"""A refused request saves nothing, although it had already written something (NFR-04-02).

Found by the load test: two people generated the O.T. of the same quotation at the same time.
"""

import pytest

from modules.accounting_export.infrastructure.models import ExportBatchModel, QueueEntryModel
from modules.quotations.infrastructure.models import QuotationModel
from modules.shared_kernel.infrastructure.models import AuditEntryModel
from modules.work_orders.infrastructure.models import WorkOrderCounterModel, WorkOrderModel
from modules.work_orders.infrastructure.persistence.repositories import DjangoWorkOrderRepository

from .work_orders.test_api import (  # noqa: F401 (fixtures)
    BASE,
    admin,
    approved_quotation,
    catalog,
    customer,
    operator,
)

pytestmark = pytest.mark.django_db


def test_the_second_order_of_a_quotation_leaves_nothing(
    admin,  # noqa: F811
    operator,  # noqa: F811
    catalog,  # noqa: F811
    customer,  # noqa: F811
    monkeypatch,
):
    quotation_id = approved_quotation(admin, catalog)
    body = {"quotation_id": quotation_id, "customer_id": customer["id"]}
    assert operator.post(BASE, body, "json").status_code == 201
    # As when both start at the same time: the second one sees neither the O.T. nor its customer.
    QuotationModel.objects.filter(pk=quotation_id).update(customer_id=None)
    monkeypatch.setattr(DjangoWorkOrderRepository, "active_for_quotation", lambda *_: None)
    entries = AuditEntryModel.objects.count()

    refused = operator.post(BASE, body, "json")

    assert refused.status_code == 409
    assert refused.json()["code"] == "ACTIVE_WORK_ORDER_EXISTS"
    assert WorkOrderCounterModel.objects.get().last_number == 1
    assert QuotationModel.objects.get(pk=quotation_id).customer_id is None
    assert AuditEntryModel.objects.count() == entries


def test_a_refused_export_does_not_mark_the_orders_as_registered(
    admin,  # noqa: F811
    operator,  # noqa: F811
    catalog,  # noqa: F811
    customer,  # noqa: F811
):
    quotation_id = approved_quotation(admin, catalog)
    body = {"quotation_id": quotation_id, "customer_id": customer["id"]}
    order_id = operator.post(BASE, body, "json").json()["id"]
    # The O.T. is marked first, and only then is its missing queue entry noticed.
    QueueEntryModel.objects.all().delete()

    refused = operator.post(
        "/api/accounting-export/batches/", {"work_order_ids": [order_id]}, "json"
    )

    assert refused.status_code == 409
    assert refused.json()["code"] == "EXPORT_QUEUE_OUT_OF_SYNC"
    assert WorkOrderModel.objects.get(pk=order_id).status == "PENDING"
    assert not ExportBatchModel.objects.exists()
