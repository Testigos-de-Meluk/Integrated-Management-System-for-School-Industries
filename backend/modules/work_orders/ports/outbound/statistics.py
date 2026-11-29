"""Outbound port with the read-only queries the reports module needs."""

from abc import ABC, abstractmethod
from datetime import date, datetime

from modules.work_orders.ports.inbound.work_order_indicators import (
    OverdueOrderView,
    WorkOrderCounts,
    WorkOrderWeek,
)


class WorkOrderStatistics(ABC):
    @abstractmethod
    def counts(self, today: date) -> WorkOrderCounts: ...

    @abstractmethod
    def overdue(self, today: date, limit: int) -> list[OverdueOrderView]: ...

    @abstractmethod
    def week(
        self, start: datetime, end: datetime, first_day: date, last_day: date
    ) -> WorkOrderWeek: ...
