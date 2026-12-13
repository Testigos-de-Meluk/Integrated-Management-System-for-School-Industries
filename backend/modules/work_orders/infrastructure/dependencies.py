"""Composition root of the Work Orders module."""

from functools import lru_cache

from modules.customers.infrastructure.dependencies import customer_directory
from modules.products.infrastructure.dependencies import product_catalog
from modules.quotations.infrastructure.dependencies import approved_quotations
from modules.shared_kernel.infrastructure.audit.database_audit_logger import DatabaseAuditLogger
from modules.shared_kernel.infrastructure.events.event_manager import EventManager
from modules.work_orders.application.exportable_work_orders_service import (
    ExportableWorkOrdersService,
)
from modules.work_orders.application.work_order_history_service import WorkOrderHistoryService
from modules.work_orders.application.work_order_indicators_service import (
    WorkOrderIndicatorsService,
)
from modules.work_orders.application.work_order_service import WorkOrderService
from modules.work_orders.ports.inbound.exportable_work_orders import ExportableWorkOrders
from modules.work_orders.ports.inbound.work_order_history import (
    CustomerWorkOrders,
    DispatchHistory,
)
from modules.work_orders.ports.inbound.work_order_indicators import WorkOrderIndicators
from modules.work_orders.ports.inbound.work_order_management import WorkOrderManagement

from .persistence.indicators import DjangoWorkOrderStatistics
from .persistence.repositories import DjangoWorkOrderNumberGenerator, DjangoWorkOrderRepository


@lru_cache(maxsize=1)
def work_order_history() -> WorkOrderHistoryService:
    """For other modules: dispatch samples (quotations) and a customer's O.T.s (customers)."""
    return WorkOrderHistoryService(DjangoWorkOrderRepository())


def dispatch_history() -> DispatchHistory:
    return work_order_history()


def customer_work_orders() -> CustomerWorkOrders:
    return work_order_history()


@lru_cache(maxsize=1)
def exportable_work_orders() -> ExportableWorkOrders:
    """For the accounting export module (Odoo export queue and batches)."""
    return ExportableWorkOrdersService(DjangoWorkOrderRepository(), DatabaseAuditLogger())


@lru_cache(maxsize=1)
def work_order_management() -> WorkOrderManagement:
    return WorkOrderService(
        repository=DjangoWorkOrderRepository(),
        numbers=DjangoWorkOrderNumberGenerator(),
        quotations=approved_quotations(),  # inbound port of the quotations module
        customers=customer_directory(),  # inbound port of the customers module
        catalog=product_catalog(),  # inbound port of the products module
        events=EventManager.get_instance(),
        audit_logger=DatabaseAuditLogger(),
    )


@lru_cache(maxsize=1)
def work_order_indicators() -> WorkOrderIndicators:
    """For the reports module (home dashboard and weekly report)."""
    return WorkOrderIndicatorsService(DjangoWorkOrderStatistics())
