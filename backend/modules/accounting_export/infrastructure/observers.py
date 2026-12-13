"""Observers of the work order events (NFR-05-01, FR-02-16).

They run inside the request's transaction: if enqueueing fails, the O.T. generation is rolled back
too, so no O.T. is ever left out of the queue.
"""

from modules.shared_kernel.ports.inbound.event_observer import EventObserver
from modules.work_orders.domain.events import WorkOrderCancelled, WorkOrderGenerated

from .dependencies import export_queue_feed


class EnqueueWorkOrder(EventObserver[WorkOrderGenerated]):
    def update(self, event: WorkOrderGenerated) -> None:
        export_queue_feed().enqueue(event.work_order_id)


class WithdrawWorkOrder(EventObserver[WorkOrderCancelled]):
    def update(self, event: WorkOrderCancelled) -> None:
        export_queue_feed().withdraw(event.work_order_id)
