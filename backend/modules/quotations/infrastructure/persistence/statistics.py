"""PostgreSQL adapter of ``QuotationStatistics`` (read-only queries for the reports module)."""

from datetime import datetime

from django.db.models import Count, Q, Sum

from modules.quotations.infrastructure.models import QuotationItemModel, QuotationModel
from modules.quotations.ports.outbound.statistics import (
    DecidedRow,
    PendingRow,
    ProductRow,
    QuotationStatistics,
)

_PENDING = [QuotationModel.Status.PENDING_REVIEW, QuotationModel.Status.MODIFIED]


class DjangoQuotationStatistics(QuotationStatistics):
    def pending_review_count(self) -> int:
        return QuotationModel.objects.filter(status__in=_PENDING).count()

    def received_between(self, start: datetime, end: datetime) -> int:
        return QuotationModel.objects.filter(issued_at__gte=start, issued_at__lt=end).count()

    def still_pending_of_received(self, start: datetime, end: datetime) -> int:
        return QuotationModel.objects.filter(
            issued_at__gte=start, issued_at__lt=end, status__in=_PENDING
        ).count()

    def oldest_pending(self, limit: int) -> list[PendingRow]:
        models = QuotationModel.objects.filter(status__in=_PENDING).order_by("issued_at")[:limit]
        return [
            PendingRow(
                m.id,
                m.quotation_number,
                m.requester_institution or m.requester_full_name,
                m.issued_at,
                m.status,
            )
            for m in models
        ]

    def decided_between(self, start: datetime, end: datetime) -> list[DecidedRow]:
        models = QuotationModel.objects.filter(
            Q(status=QuotationModel.Status.APPROVED, approved_at__gte=start, approved_at__lt=end)
            | Q(status=QuotationModel.Status.REJECTED, rejected_at__gte=start, rejected_at__lt=end)
        )
        return [
            DecidedRow(
                m.issued_at,
                m.approved_at if m.status == QuotationModel.Status.APPROVED else m.rejected_at,
                m.status == QuotationModel.Status.APPROVED,
                m.final_total,
            )
            for m in models
        ]

    def top_products(self, start: datetime, end: datetime, limit: int) -> list[ProductRow]:
        rows = (
            QuotationItemModel.objects.filter(
                quotation__issued_at__gte=start, quotation__issued_at__lt=end
            )
            .values("product_code", "description")
            .annotate(quotations=Count("quotation", distinct=True), units=Sum("quantity"))
            .order_by("-quotations", "-units", "product_code")[:limit]
        )
        return [
            ProductRow(r["product_code"], r["description"], r["quotations"], r["units"] or 0)
            for r in rows
        ]
