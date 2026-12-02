from dataclasses import dataclass
from datetime import date, datetime
from uuid import UUID

from modules.customers.ports.inbound.customer_directory import CustomerSummary
from modules.quotations.ports.inbound.approved_quotations import ApprovedQuotationView
from modules.shared_kernel.application.entity_creator import EntityCreator
from modules.shared_kernel.domain.document_numbers import business_date
from modules.shared_kernel.ports.outbound.audit_logger import AuditLogger
from modules.work_orders.domain.work_order import WorkOrder, WorkOrderCustomer, WorkOrderItem
from modules.work_orders.ports.outbound.ports import WorkOrderNumberGenerator, WorkOrderRepository


@dataclass(frozen=True, slots=True)
class NewWorkOrder:
    quotation: ApprovedQuotationView
    customer: CustomerSummary
    agreed_delivery_date: date | None  # None = the date of the quotation
    now: datetime
    by_id: UUID | None
    by_name: str


class WorkOrderCreator(EntityCreator[NewWorkOrder, WorkOrder]):
    """Concrete creator (Factory Method, NFR-05-01)."""

    def __init__(
        self,
        repository: WorkOrderRepository,
        audit_logger: AuditLogger,
        numbers: WorkOrderNumberGenerator,
    ) -> None:
        super().__init__(repository, audit_logger)
        self._numbers = numbers

    def create_entity(self, data: NewWorkOrder) -> WorkOrder:
        quotation, customer = data.quotation, data.customer
        return WorkOrder.generate(
            number=self._numbers.next_number(data.now),
            quotation_id=quotation.id,
            quotation_number=quotation.number,
            quotation_approved_at=quotation.approved_at,
            customer=WorkOrderCustomer(customer.id, customer.tax_id, customer.name),
            items=[
                WorkOrderItem(
                    i.product_id, i.product_code, i.description, i.unit_of_measure, i.quantity
                )
                for i in quotation.items
            ],
            agreed_delivery_date=data.agreed_delivery_date or quotation.dispatch_date,
            today=business_date(data.now),
            now=data.now,
            by_id=data.by_id,
            by_name=data.by_name,
        )
