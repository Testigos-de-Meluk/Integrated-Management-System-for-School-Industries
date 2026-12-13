"""Import, extraction and review through the API (fake AI), and the price estimator chain."""

from datetime import UTC, date, datetime
from decimal import Decimal
from uuid import uuid4

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from modules.price_history.infrastructure.dependencies import price_history_service
from modules.price_history.ports.outbound.ports import (
    ExtractedSample,
    ExtractionError,
    ExtractionJobs,
    PriceSampleExtractor,
)
from modules.quotations.application.estimators import (
    FallbackPriceEstimator,
    ImportedHistoryPriceEstimator,
    StatisticalPriceEstimator,
)
from modules.quotations.domain.pricing import PriceSource
from modules.quotations.ports.outbound.ports import ImportedPriceHistory, PriceHistory
from modules.shared_kernel.domain.security import RoleType
from modules.shared_kernel.infrastructure.models import AuditEntryModel

from .test_chat import ANDROID_TXT, IOS_TXT

IMPORTS = "/api/price-history/imports/"


class FakeExtractor(PriceSampleExtractor):
    def __init__(self):
        self.received = []
        self.fail = False

    @property
    def available(self):
        return True

    def extract(self, fragments):
        if self.fail:
            raise ExtractionError("La IA no pudo leer el chat en este momento.")
        self.received.extend(fragments)
        return [
            ExtractedSample(f.index, "Silla escolar polipropileno, Sr. Tomás Rey", 40, "185000")
            for f in fragments
        ] + [ExtractedSample(99, "fragmento inexistente", 1, 1000)]


class ImmediateJobs(ExtractionJobs):
    def __init__(self, service):
        self.service = service

    def extract_later(self, batch_id, fragments):
        self.service.run_extraction(batch_id, fragments)


@pytest.fixture
def ai(monkeypatch):
    service = price_history_service()
    extractor = FakeExtractor()
    monkeypatch.setattr(service, "_extractor", extractor)
    monkeypatch.setattr(service, "_jobs", ImmediateJobs(service))
    return extractor


@pytest.fixture
def admin(logged_in_client):
    return logged_in_client(RoleType.ADMIN)


@pytest.fixture
def chair(admin):
    return admin.post(
        "/api/products/",
        {"code": "SIL-777", "name": "Silla escolar", "unit_of_measure": "Unidad"},
        "json",
    ).json()


def upload(client, content: str, name="chat.txt", **extra):
    return client.post(
        IMPORTS,
        {"file": SimpleUploadedFile(name, content.encode()), **extra},
        format="multipart",
    )


@pytest.mark.django_db
def test_upload_extract_review_and_duplicates(admin, ai, chair):
    asked = upload(admin, IOS_TXT)
    assert asked.status_code == 400 and asked.json()["code"] == "DATE_ORDER_REQUIRED"

    created = upload(admin, IOS_TXT, date_order="MDY")
    assert created.status_code == 201
    batch = created.json()
    assert batch["fragments"] == 1

    # Only anonymized fragments reached the AI.
    assert "Lucía" not in ai.received[0].text and "Empresa:" in ai.received[0].text
    current = admin.get(f"{IMPORTS}{batch['id']}/").json()
    assert current["status"] == "READY_FOR_REVIEW" and current["pending"] == 1
    samples = admin.get(f"{IMPORTS}{batch['id']}/samples/").json()["results"]
    sample = samples[0]
    assert sample["observed_on"] == "2026-03-05" and sample["unit_price"] == "185000"
    assert "Tomás" not in sample["extracted_product_text"]  # names removed from the AI answer too

    no_product = admin.post(
        f"/api/price-history/samples/{sample['id']}/confirm/",
        {"product_id": None, "quantity": 40, "unit_price": 180000},
        "json",
    )
    assert no_product.status_code == 400
    confirmed = admin.post(
        f"/api/price-history/samples/{sample['id']}/confirm/",
        {"product_id": chair["id"], "quantity": 40, "unit_price": 180000},
        "json",
    ).json()
    assert confirmed["status"] == "CONFIRMED" and confirmed["unit_price"] == "180000"
    assert admin.get(f"{IMPORTS}{batch['id']}/").json()["status"] == "COMPLETED"
    assert AuditEntryModel.objects.filter(entity_type="HistoricalPriceSample").exists()

    # The same file again is refused; the estimator now finds the confirmed price.
    again = upload(admin, IOS_TXT, date_order="MDY")
    assert again.status_code == 409 and again.json()["code"] == "ALREADY_IMPORTED"
    since = date(2025, 1, 1)
    assert price_history_service().unit_prices(chair["id"], since) == [Decimal(180000)]


@pytest.mark.django_db
def test_a_newer_export_does_not_duplicate_samples_and_failures_are_kept(admin, ai):
    first = upload(admin, ANDROID_TXT).json()
    newer = upload(admin, ANDROID_TXT + "26/4/26, 9:00 - Tú: gracias\n").json()
    assert admin.get(f"{IMPORTS}{first['id']}/").json()["pending"] == 1
    assert admin.get(f"{IMPORTS}{newer['id']}/").json()["status"] == "COMPLETED"  # 0 new

    ai.fail = True
    failed = upload(admin, ANDROID_TXT.replace("230.000", "240.000")).json()
    detail = admin.get(f"{IMPORTS}{failed['id']}/").json()
    assert detail["status"] == "FAILED" and "IA" in detail["failure_detail"]


@pytest.mark.django_db
def test_discard_and_permissions(logged_in_client, admin, ai):
    batch = upload(admin, ANDROID_TXT).json()
    sample = admin.get(f"{IMPORTS}{batch['id']}/samples/").json()["results"][0]
    discarded = admin.post(f"/api/price-history/samples/{sample['id']}/discard/").json()
    assert discarded["status"] == "DISCARDED"
    again = admin.post(f"/api/price-history/samples/{sample['id']}/discard/")
    assert again.status_code == 409

    operator = logged_in_client(RoleType.OPERATOR)
    assert operator.get(IMPORTS).status_code == 403
    assert upload(operator, ANDROID_TXT).status_code == 403


@pytest.mark.django_db
def test_upload_is_refused_without_ai(admin):
    response = upload(admin, ANDROID_TXT)  # tests never configure a real AI provider
    assert response.status_code == 503


# --- Estimator chain (quotations) --------------------------------------------------------------


class NoApprovedPrices(PriceHistory):
    def approved_unit_prices(self, product_id, since):
        return []

    def reference_samples(self, since, limit):
        return []


class WhatsApp(ImportedPriceHistory):
    def __init__(self, prices):
        self.prices = prices

    def unit_prices(self, product_id, since):
        return self.prices.get(product_id, [])

    def reference_samples(self, since, limit):
        return []


def test_whatsapp_samples_only_fill_products_without_approved_prices():
    with_history, whatsapp_only, nothing = uuid4(), uuid4(), uuid4()

    class Approved(NoApprovedPrices):
        def approved_unit_prices(self, product_id, since):
            return [Decimal(100000)] if product_id == with_history else []

    now = lambda: datetime(2026, 11, 28, tzinfo=UTC)  # noqa: E731
    imported = WhatsApp(
        {with_history: [Decimal(1)], whatsapp_only: [Decimal(180000), Decimal(190000)]}
    )
    chain = FallbackPriceEstimator(
        [
            StatisticalPriceEstimator(Approved(), clock=now),
            ImportedHistoryPriceEstimator(imported, clock=now),
        ]
    )

    result = chain.estimate([(with_history, 1), (whatsapp_only, 1), (nothing, 1)])

    # WhatsApp is ignored when the product has approved prices.
    assert result[with_history].source is PriceSource.HISTORY
    assert result[whatsapp_only].source is PriceSource.WHATSAPP
    assert result[whatsapp_only].range.min == Decimal(180000)
    assert nothing not in result
