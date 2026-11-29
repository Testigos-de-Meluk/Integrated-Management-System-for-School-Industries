"""Inbound port used by the reports module (home dashboard and weekly report). No ``Actor``: the
reports module checks the permissions of whoever looks at them."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from uuid import UUID


@dataclass(frozen=True, slots=True)
class PendingQuotationView:
    id: UUID
    number: str
    requester: str  # institution, or the requester's name
    issued_at: datetime
    status: str


@dataclass(frozen=True, slots=True)
class TopProductView:
    code: str
    description: str
    quotations: int
    units: int


@dataclass(frozen=True, slots=True)
class QuotationWeek:
    received: int
    approved: int
    rejected: int
    still_pending: int  # of the ones received that week
    approved_total: Decimal  # VAT included
    average_response_business_days: float | None
    top_products: tuple[TopProductView, ...]


class QuotationIndicators(ABC):
    @abstractmethod
    def pending_review_count(self) -> int:
        """Pendiente de revisión + Modificada."""

    @abstractmethod
    def received_between(self, start: datetime, end: datetime) -> int: ...

    @abstractmethod
    def oldest_pending(self, limit: int) -> list[PendingQuotationView]: ...

    @abstractmethod
    def week(self, start: datetime, end: datetime) -> QuotationWeek:
        """``end`` exclusive."""
