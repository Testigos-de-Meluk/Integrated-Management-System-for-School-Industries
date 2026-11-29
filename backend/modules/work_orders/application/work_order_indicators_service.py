"""Implements ``WorkOrderIndicators`` over the ``WorkOrderStatistics`` outbound port."""

from datetime import date, datetime

from modules.work_orders.ports.inbound.work_order_indicators import (
    OverdueOrderView,
    WorkOrderCounts,
    WorkOrderIndicators,
    WorkOrderWeek,
)
from modules.work_orders.ports.outbound.statistics import WorkOrderStatistics


class WorkOrderIndicatorsService(WorkOrderIndicators):
    def __init__(self, statistics: WorkOrderStatistics) -> None:
        self._statistics = statistics

    def counts(self, today: date) -> WorkOrderCounts:
        return self._statistics.counts(today)

    def overdue(self, today: date, limit: int) -> list[OverdueOrderView]:
        return self._statistics.overdue(today, limit)

    def week(
        self, start: datetime, end: datetime, first_day: date, last_day: date
    ) -> WorkOrderWeek:
        return self._statistics.week(start, end, first_day, last_day)
