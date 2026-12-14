"""``seed_demo``: the demo data set of the laptop backup copy (``docker-compose.fallback.yml``)."""

import pytest
from django.core.management import CommandError, call_command
from django.test import override_settings

from modules.accounting_export.infrastructure.models import ExportBatchModel
from modules.customers.infrastructure.models import CustomerModel
from modules.products.infrastructure.models import ProductModel
from modules.quotations.infrastructure.models import QuotationModel
from modules.work_orders.infrastructure.models import WorkOrderModel

pytestmark = pytest.mark.django_db


@override_settings(EMAIL_HOST="mailpit")
def test_it_loads_a_whole_flow_through_the_use_cases():
    call_command("seed_demo")

    assert ProductModel.objects.count() == 12
    assert CustomerModel.objects.count() == 5
    statuses = list(QuotationModel.objects.values_list("status", flat=True))
    assert sorted(statuses) == sorted(["APPROVED"] * 5 + ["REJECTED"] + ["PENDING_REVIEW"] * 2)
    orders = list(WorkOrderModel.objects.values_list("status", flat=True))
    assert sorted(orders) == ["PENDING", "RECONCILED", "RECONCILED", "REGISTERED_IN_ACCOUNTING"]
    assert ExportBatchModel.objects.count() == 1

    with pytest.raises(CommandError, match="ya tiene productos"):
        call_command("seed_demo")


@override_settings(EMAIL_HOST="smtp.gmail.com")
def test_it_refuses_when_emails_would_really_leave():
    with pytest.raises(CommandError, match="Mailpit"):
        call_command("seed_demo")
    assert ProductModel.objects.count() == 0
