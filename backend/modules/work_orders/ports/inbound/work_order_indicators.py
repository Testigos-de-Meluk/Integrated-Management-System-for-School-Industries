"""Inbound port used by the reports module (home dashboard and weekly report). No ``Actor``."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date, datetime
from uuid import UUID


@dataclass(frozen=True, slots=True)
class WorkOrderCounts:
    pending_export: int  # "Pendiente"
    to_reconcile: int  # "Registrada en Odoo", waiting for the real dispatch date
    overdue: int  # agreed delivery date already passed and not dispatched


@dataclass(frozen=True, slots=True)
class OverdueOrderView:
    id: UUID
    number: str
    customer_name: str
    agreed_delivery_date: date
    status: str


@dataclass(frozen=True, slots=True)
class WorkOrderWeek:
    generated: int
    exported: int
    dispatched: int
    on_time: int  # dispatched on or before the agreed date
    late: int
    cancelled: int


class WorkOrderIndicators(ABC):
    @abstractmethod
    def counts(self, today: date) -> WorkOrderCounts: ...

    @abstractmethod
    def overdue(self, today: date, limit: int) -> list[OverdueOrderView]:
        """Oldest agreed date first."""

    @abstractmethod
    def week(
        self, start: datetime, end: datetime, first_day: date, last_day: date
    ) -> WorkOrderWeek:
        """Timestamps in [start, end); dispatch dates in [first_day, last_day]."""
