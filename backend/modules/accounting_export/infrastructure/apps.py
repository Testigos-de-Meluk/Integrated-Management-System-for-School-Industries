from django.apps import AppConfig


class AccountingExportConfig(AppConfig):
    name = "modules.accounting_export.infrastructure"
    label = "accounting_export"
    verbose_name = "Accounting Export"

    def ready(self) -> None:
        """Subscribes to the work order events (Observer pattern, NFR-05-01; FR-02-16)."""
        from modules.shared_kernel.infrastructure.events.event_manager import EventManager
        from modules.work_orders.domain.events import WorkOrderCancelled, WorkOrderGenerated

        from .observers import EnqueueWorkOrder, WithdrawWorkOrder

        events = EventManager.get_instance()
        events.subscribe(WorkOrderGenerated, EnqueueWorkOrder())
        events.subscribe(WorkOrderCancelled, WithdrawWorkOrder())
