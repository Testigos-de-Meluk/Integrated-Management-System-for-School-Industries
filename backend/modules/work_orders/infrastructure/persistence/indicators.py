"""PostgreSQL adapter of ``WorkOrderStatistics`` (read-only queries for the reports module)."""

from datetime import date, datetime

from django.db.models import F

from modules.work_orders.infrastructure.models import WorkOrderModel
from modules.work_orders.ports.inbound.work_order_indicators import (
    OverdueOrderView,
    WorkOrderCounts,
    WorkOrderWeek,
)
from modules.work_orders.ports.outbound.statistics import WorkOrderStatistics

Status = WorkOrderModel.Status
_OPEN = [Status.PENDING, Status.REGISTERED_IN_ACCOUNTING]


class DjangoWorkOrderStatistics(WorkOrderStatistics):
    def counts(self, today: date) -> WorkOrderCounts:
        orders = WorkOrderModel.objects
        return WorkOrderCounts(
            pending_export=orders.filter(status=Status.PENDING).count(),
            to_reconcile=orders.filter(status=Status.REGISTERED_IN_ACCOUNTING).count(),
            overdue=orders.filter(status__in=_OPEN, agreed_delivery_date__lt=today).count(),
        )

    def overdue(self, today: date, limit: int) -> list[OverdueOrderView]:
        models = WorkOrderModel.objects.filter(
            status__in=_OPEN, agreed_delivery_date__lt=today
        ).order_by("agreed_delivery_date", "order_number")[:limit]
        return [
            OverdueOrderView(
                m.id, m.order_number, m.customer_name, m.agreed_delivery_date, m.status
            )
            for m in models
        ]

    def week(
        self, start: datetime, end: datetime, first_day: date, last_day: date
    ) -> WorkOrderWeek:
        orders = WorkOrderModel.objects
        dispatched = orders.filter(
            status=Status.RECONCILED,
            actual_dispatch_date__gte=first_day,
            actual_dispatch_date__lte=last_day,
        )
        on_time = dispatched.filter(actual_dispatch_date__lte=F("agreed_delivery_date")).count()
        total = dispatched.count()
        return WorkOrderWeek(
            generated=orders.filter(created_at__gte=start, created_at__lt=end).count(),
            exported=orders.filter(registered_at__gte=start, registered_at__lt=end).count(),
            dispatched=total,
            on_time=on_time,
            late=total - on_time,
            cancelled=orders.filter(cancelled_at__gte=start, cancelled_at__lt=end).count(),
        )
