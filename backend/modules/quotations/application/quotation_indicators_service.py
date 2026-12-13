"""Implements ``QuotationIndicators`` over the ``QuotationStatistics`` outbound port."""

from datetime import datetime
from decimal import Decimal

from modules.quotations.ports.inbound.quotation_indicators import (
    PendingQuotationView,
    QuotationIndicators,
    QuotationWeek,
    TopProductView,
)
from modules.quotations.ports.outbound.statistics import QuotationStatistics
from modules.shared_kernel.domain.business_days import business_days_between
from modules.shared_kernel.domain.document_numbers import business_date

TOP_PRODUCTS = 5


class QuotationIndicatorsService(QuotationIndicators):
    def __init__(self, statistics: QuotationStatistics) -> None:
        self._statistics = statistics

    def pending_review_count(self) -> int:
        return self._statistics.pending_review_count()

    def received_between(self, start: datetime, end: datetime) -> int:
        return self._statistics.received_between(start, end)

    def oldest_pending(self, limit: int) -> list[PendingQuotationView]:
        return [
            PendingQuotationView(r.id, r.number, r.requester, r.issued_at, r.status)
            for r in self._statistics.oldest_pending(limit)
        ]

    def week(self, start: datetime, end: datetime) -> QuotationWeek:
        decided = self._statistics.decided_between(start, end)
        approved = [d for d in decided if d.approved]
        response_days = [
            business_days_between(business_date(d.issued_at), business_date(d.decided_at))
            for d in decided
        ]
        return QuotationWeek(
            received=self._statistics.received_between(start, end),
            approved=len(approved),
            rejected=len(decided) - len(approved),
            still_pending=self._statistics.still_pending_of_received(start, end),
            approved_total=sum((d.final_total or Decimal(0) for d in approved), Decimal(0)),
            average_response_business_days=(
                round(sum(response_days) / len(response_days), 1) if response_days else None
            ),
            top_products=tuple(
                TopProductView(p.code, p.description, p.quotations, p.units)
                for p in self._statistics.top_products(start, end, TOP_PRODUCTS)
            ),
        )
