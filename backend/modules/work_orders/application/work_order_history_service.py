"""Implements the history ports other modules read (``DispatchHistory``, ``CustomerWorkOrders``)."""

from datetime import date
from uuid import UUID

from modules.shared_kernel.domain.document_numbers import business_date
from modules.shared_kernel.domain.pagination import Page, PageRequest
from modules.work_orders.ports.inbound.work_order_history import (
    CustomerWorkOrders,
    CustomerWorkOrderView,
    DispatchHistory,
    DispatchSample,
)
from modules.work_orders.ports.outbound.ports import WorkOrderRepository


class WorkOrderHistoryService(DispatchHistory, CustomerWorkOrders):
    def __init__(self, repository: WorkOrderRepository) -> None:
        self._repository = repository

    def samples(self, product_ids: list[UUID], dispatched_since: date) -> list[DispatchSample]:
        if not product_ids:
            return []
        return [
            DispatchSample(d.product_id, d.quantity, business_date(d.approved_at), d.dispatched_on)
            for d in self._repository.dispatches_since(dispatched_since, product_ids)
        ]

    def work_orders_of(
        self, customer_id: UUID, page_request: PageRequest
    ) -> Page[CustomerWorkOrderView]:
        page = self._repository.for_customer(customer_id, page_request)
        views = [
            CustomerWorkOrderView(
                o.id,
                o.number,
                o.quotation_number,
                o.created_at,
                o.agreed_delivery_date,
                o.status.value,
            )
            for o in page.items
        ]
        return Page(views, page.total, page.request)
