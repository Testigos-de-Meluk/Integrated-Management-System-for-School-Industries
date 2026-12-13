"""Outbound port with the read-only queries the dashboard and the weekly report need."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from uuid import UUID


@dataclass(frozen=True, slots=True)
class PendingRow:
    id: UUID
    number: str
    requester: str
    issued_at: datetime
    status: str


@dataclass(frozen=True, slots=True)
class DecidedRow:
    issued_at: datetime
    decided_at: datetime
    approved: bool
    final_total: Decimal | None


@dataclass(frozen=True, slots=True)
class ProductRow:
    code: str
    description: str
    quotations: int
    units: int


class QuotationStatistics(ABC):
    @abstractmethod
    def pending_review_count(self) -> int: ...

    @abstractmethod
    def received_between(self, start: datetime, end: datetime) -> int: ...

    @abstractmethod
    def still_pending_of_received(self, start: datetime, end: datetime) -> int: ...

    @abstractmethod
    def oldest_pending(self, limit: int) -> list[PendingRow]: ...

    @abstractmethod
    def decided_between(self, start: datetime, end: datetime) -> list[DecidedRow]:
        """Approved (``approved_at``) or rejected (``rejected_at``) in the range."""

    @abstractmethod
    def top_products(self, start: datetime, end: datetime, limit: int) -> list[ProductRow]:
        """Most quoted products among the quotations received in the range."""
