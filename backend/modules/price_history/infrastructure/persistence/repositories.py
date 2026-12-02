"""PostgreSQL adapters of the Price History module and the adapter of the products module."""

from datetime import date
from decimal import Decimal
from uuid import UUID

from django.db.models import Count, Q

from modules.price_history.domain.samples import (
    HistoricalPriceSample,
    ImportStatus,
    PriceImportBatch,
    SampleStatus,
)
from modules.price_history.infrastructure.models import (
    HistoricalPriceSampleModel,
    PriceImportBatchModel,
)
from modules.price_history.ports.outbound.ports import (
    ImportRepository,
    ProductInfo,
    Products,
    SampleCounts,
    SampleRepository,
)
from modules.products.ports.inbound.product_catalog import ProductCatalog
from modules.shared_kernel.domain.pagination import Page, PageRequest

_BATCH_FIELDS = (
    "file_name",
    "chat_format",
    "file_sha256",
    "fragments",
    "failure_detail",
    "uploaded_at",
    "uploaded_by_id",
    "uploaded_by_name",
    "finished_at",
)
_SAMPLE_FIELDS = (
    "batch_id",
    "observed_on",
    "extracted_product_text",
    "quantity",
    "unit_price",
    "currency",
    "dedupe_key",
    "product_id",
    "product_code",
    "product_name",
    "reviewed_by_name",
    "reviewed_at",
)


def _batch(model: PriceImportBatchModel) -> PriceImportBatch:
    return PriceImportBatch(
        id=model.id,
        status=ImportStatus(model.status),
        **{name: getattr(model, name) for name in _BATCH_FIELDS},
    )


def _sample(model: HistoricalPriceSampleModel) -> HistoricalPriceSample:
    return HistoricalPriceSample(
        id=model.id,
        status=SampleStatus(model.status),
        **{name: getattr(model, name) for name in _SAMPLE_FIELDS},
    )


class DjangoImportRepository(ImportRepository):
    def add(self, batch: PriceImportBatch) -> None:
        PriceImportBatchModel.objects.create(
            id=batch.id,
            status=batch.status.value,
            **{name: getattr(batch, name) for name in _BATCH_FIELDS},
        )

    def update(self, batch: PriceImportBatch) -> None:
        PriceImportBatchModel.objects.filter(pk=batch.id).update(
            status=batch.status.value,
            **{name: getattr(batch, name) for name in _BATCH_FIELDS},
        )

    def get(self, batch_id: UUID) -> PriceImportBatch | None:
        model = PriceImportBatchModel.objects.filter(pk=batch_id).first()
        return _batch(model) if model else None

    def by_hash(self, file_sha256: str) -> PriceImportBatch | None:
        model = (
            PriceImportBatchModel.objects.filter(file_sha256=file_sha256)
            .exclude(status=PriceImportBatchModel.Status.FAILED)
            .first()
        )
        return _batch(model) if model else None

    def latest(self, page_request: PageRequest) -> Page[PriceImportBatch]:
        queryset = PriceImportBatchModel.objects.order_by("-uploaded_at")
        total = queryset.count()
        start = page_request.offset
        models = queryset[start : start + page_request.size]
        return Page([_batch(m) for m in models], total, page_request)


class DjangoSampleRepository(SampleRepository):
    def add_many(self, samples: list[HistoricalPriceSample]) -> None:
        HistoricalPriceSampleModel.objects.bulk_create(
            [
                HistoricalPriceSampleModel(
                    id=s.id, status=s.status.value, **{n: getattr(s, n) for n in _SAMPLE_FIELDS}
                )
                for s in samples
            ]
        )

    def update(self, sample: HistoricalPriceSample) -> None:
        HistoricalPriceSampleModel.objects.filter(pk=sample.id).update(
            status=sample.status.value, **{n: getattr(sample, n) for n in _SAMPLE_FIELDS}
        )

    def get(self, sample_id: UUID) -> HistoricalPriceSample | None:
        model = HistoricalPriceSampleModel.objects.filter(pk=sample_id).first()
        return _sample(model) if model else None

    def existing_keys(self, keys: set[str]) -> set[str]:
        return set(
            HistoricalPriceSampleModel.objects.filter(dedupe_key__in=keys).values_list(
                "dedupe_key", flat=True
            )
        )

    def of_batch(
        self, batch_id: UUID, status: str | None, page_request: PageRequest
    ) -> Page[HistoricalPriceSample]:
        queryset = HistoricalPriceSampleModel.objects.filter(batch_id=batch_id)
        if status:
            queryset = queryset.filter(status=status)
        total = queryset.count()
        start = page_request.offset
        models = queryset.order_by("observed_on", "extracted_product_text")[
            start : start + page_request.size
        ]
        return Page([_sample(m) for m in models], total, page_request)

    def counts(self, batch_ids: list[UUID]) -> dict[UUID, SampleCounts]:
        status = HistoricalPriceSampleModel.Status
        rows = (
            HistoricalPriceSampleModel.objects.filter(batch_id__in=batch_ids)
            .values("batch_id")
            .annotate(
                pending=Count("id", filter=Q(status=status.PENDING_REVIEW)),
                confirmed=Count("id", filter=Q(status=status.CONFIRMED)),
                discarded=Count("id", filter=Q(status=status.DISCARDED)),
            )
        )
        return {
            r["batch_id"]: SampleCounts(r["pending"], r["confirmed"], r["discarded"]) for r in rows
        }

    def pending_total(self) -> int:
        return HistoricalPriceSampleModel.objects.filter(
            status=HistoricalPriceSampleModel.Status.PENDING_REVIEW
        ).count()

    def confirmed_unit_prices(self, product_id: UUID, since: date) -> list[Decimal]:
        return list(
            HistoricalPriceSampleModel.objects.filter(
                product_id=product_id,
                status=HistoricalPriceSampleModel.Status.CONFIRMED,
                observed_on__gte=since,
            )
            .order_by("-observed_on")
            .values_list("unit_price", flat=True)
        )

    def confirmed_references(self, since: date, limit: int) -> list[HistoricalPriceSample]:
        models = (
            HistoricalPriceSampleModel.objects.filter(
                status=HistoricalPriceSampleModel.Status.CONFIRMED, observed_on__gte=since
            )
            .order_by("product_id", "-observed_on")
            .distinct("product_id")[:limit]
        )
        return [_sample(m) for m in models]


class CatalogProducts(Products):
    """Adapter pattern. Client interface: ``Products``. Service: ``ProductCatalog``, the inbound
    port of the products module."""

    def __init__(self, catalog: ProductCatalog) -> None:
        self._catalog = catalog

    def active_by_ids(self, product_ids: list[UUID]) -> dict[UUID, ProductInfo]:
        return {
            pid: ProductInfo(item.id, item.code, item.name, item.unit_of_measure)
            for pid, item in self._catalog.selectable_by_ids(product_ids).items()
        }
