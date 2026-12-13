from dataclasses import dataclass, field
from datetime import date, datetime

from modules.quotations.domain.quotation import Quotation, QuotationItem, RequesterContact
from modules.quotations.ports.outbound.ports import QuotationNumberGenerator, QuotationRepository
from modules.shared_kernel.application.entity_creator import EntityCreator
from modules.shared_kernel.ports.outbound.audit_logger import AuditLogger


@dataclass(frozen=True, slots=True)
class NewQuotation:
    requester: RequesterContact
    items: list[QuotationItem]
    now: datetime
    access_key: str = field(repr=False)  # it gives access to the quotation: never in a log
    suggested_dispatch_date: date | None
    validity_days: int


class QuotationCreator(EntityCreator[NewQuotation, Quotation]):
    """Concrete creator (Factory Method, NFR-05-01)."""

    def __init__(
        self,
        repository: QuotationRepository,
        audit_logger: AuditLogger,
        numbers: QuotationNumberGenerator,
    ) -> None:
        super().__init__(repository, audit_logger)
        self._numbers = numbers

    def create_entity(self, data: NewQuotation) -> Quotation:
        return Quotation.request(
            # The last step before saving: from here until the end, the other requests wait.
            number=self._numbers.next_number(data.now),
            requester=data.requester,
            items=data.items,
            now=data.now,
            access_key=data.access_key,
            suggested_dispatch_date=data.suggested_dispatch_date,
            validity_days=data.validity_days,
        )
