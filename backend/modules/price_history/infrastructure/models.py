"""Django ORM models of the Price History module (PRICE_IMPORT_BATCH, HISTORICAL_PRICE_SAMPLE).

The chat file itself is never stored: only its SHA-256 (to refuse importing it twice). Products
and users are referenced by plain UUIDs plus snapshots.
"""

import uuid

from django.db import models
from django.db.models import Q


class PriceImportBatchModel(models.Model):
    class Status(models.TextChoices):
        PROCESSING = "PROCESSING", "Procesando"
        READY_FOR_REVIEW = "READY_FOR_REVIEW", "Lista para revisión"
        COMPLETED = "COMPLETED", "Revisada"
        FAILED = "FAILED", "Falló"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    file_name = models.CharField(max_length=150)
    chat_format = models.CharField(max_length=5)
    file_sha256 = models.CharField(max_length=64, db_index=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PROCESSING)
    fragments = models.PositiveIntegerField(default=0)
    failure_detail = models.TextField(blank=True, default="")
    uploaded_at = models.DateTimeField()
    uploaded_by_id = models.UUIDField(null=True, blank=True)
    uploaded_by_name = models.CharField(max_length=150, blank=True, default="")
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "price_import_batch"
        indexes = [models.Index(fields=["-uploaded_at"], name="price_import_uploaded_idx")]

    def __str__(self) -> str:
        return self.file_name


class HistoricalPriceSampleModel(models.Model):
    class Status(models.TextChoices):
        PENDING_REVIEW = "PENDING_REVIEW", "Pendiente de revisión"
        CONFIRMED = "CONFIRMED", "Confirmada"
        DISCARDED = "DISCARDED", "Descartada"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    batch = models.ForeignKey(
        PriceImportBatchModel, on_delete=models.PROTECT, related_name="samples"
    )
    observed_on = models.DateField()
    extracted_product_text = models.CharField(max_length=200)
    quantity = models.PositiveIntegerField()
    unit_price = models.DecimalField(max_digits=12, decimal_places=0)  # whole COP, VAT included
    currency = models.CharField(max_length=3, default="COP")
    dedupe_key = models.CharField(max_length=64, unique=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING_REVIEW)
    product_id = models.UUIDField(null=True, blank=True)  # products module, set on review
    product_code = models.CharField(max_length=30, blank=True, default="")
    product_name = models.CharField(max_length=150, blank=True, default="")
    reviewed_by_name = models.CharField(max_length=150, blank=True, default="")
    reviewed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "historical_price_sample"
        constraints = [
            models.CheckConstraint(condition=Q(quantity__gt=0), name="price_sample_quantity"),
            models.CheckConstraint(
                condition=~Q(status="CONFIRMED") | Q(product_id__isnull=False),
                name="price_sample_confirmed_has_product",
            ),
        ]
        indexes = [
            models.Index(
                fields=["product_id", "status", "-observed_on"], name="price_sample_product_idx"
            ),
            models.Index(fields=["batch", "observed_on"], name="price_sample_batch_idx"),
        ]

    def __str__(self) -> str:
        return f"{self.extracted_product_text} ({self.status})"
