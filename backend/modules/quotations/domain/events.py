"""Domain events of the Quotations module (Observer pattern, NFR-05-01)."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from modules.shared_kernel.domain.events import DomainEvent


@dataclass(frozen=True, slots=True, kw_only=True)
class QuotationApproved(DomainEvent):
    """Its observer emails the formal quotation. The export queue does not observe it: it is fed
    by ``WorkOrderGenerated`` (step 5 decision)."""

    quotation_id: UUID
    number: str
    customer_id: UUID | None
    approved_at: datetime


@dataclass(frozen=True, slots=True, kw_only=True)
class QuotationRejected(DomainEvent):
    """Its observer emails the reason to the requester."""

    quotation_id: UUID
    number: str
