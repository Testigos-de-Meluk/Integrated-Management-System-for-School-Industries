"""Inbound ports of the Reports module.

* ``HomeDashboard``: the home screen of every user; each section appears only with its permission.
* ``WeeklyReports``: the weekly report (``REPORT_VIEW``: Administrador, Superadministrador), its
  PDF and the Monday 07:00 email to the Administradores (system, no ``Actor``).
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from modules.shared_kernel.domain.security import Actor


@dataclass(frozen=True, slots=True)
class TaskView:
    kind: str  # REVIEW_QUOTATION / GENERATE_WORK_ORDER / OVERDUE_WORK_ORDER
    id: UUID
    reference: str
    detail: str
    since: date  # how old it is (request, approval or agreed delivery date)


@dataclass(frozen=True, slots=True)
class BackupStatus:
    latest_file_name: str | None
    latest_created_at: datetime | None
    latest_integrity: str | None
    corrupted: int


@dataclass(frozen=True, slots=True)
class WeekCard:
    first_day: date
    last_day: date
    received: int
    approved: int
    rejected: int
    pending: int


@dataclass(frozen=True, slots=True)
class ActivityView:
    id: UUID
    occurred_at: datetime
    actor_name: str
    action_label: str
    entity_label: str
    reference: str


@dataclass(frozen=True, slots=True)
class DashboardView:
    """``None`` = the user's role does not see that section."""

    pending_quotations: int | None
    received_last_7_days: int | None
    approved_without_order: int | None
    pending_export: int | None
    to_reconcile: int | None
    overdue: int | None
    pending_price_samples: int | None
    backup: BackupStatus | None
    next_tasks: tuple[TaskView, ...]
    week: WeekCard | None
    activity: tuple[ActivityView, ...] | None


@dataclass(frozen=True, slots=True)
class TopProduct:
    code: str
    description: str
    quotations: int
    units: int


@dataclass(frozen=True, slots=True)
class WeeklyReportView:
    first_day: date
    last_day: date
    received: int
    approved: int
    rejected: int
    still_pending: int
    approval_rate: float | None  # approved / (approved + rejected), percent
    approved_total: Decimal
    average_response_business_days: float | None
    work_orders_generated: int
    work_orders_exported: int
    work_orders_dispatched: int
    dispatched_on_time: int
    dispatched_late: int
    work_orders_cancelled: int
    top_products: tuple[TopProduct, ...]


@dataclass(frozen=True, slots=True)
class ReportFile:
    file_name: str
    content: bytes


class HomeDashboard(ABC):
    @abstractmethod
    def dashboard(self, actor: Actor) -> DashboardView: ...


class WeeklyReports(ABC):
    @abstractmethod
    def weekly_report(self, actor: Actor, day: date | None) -> WeeklyReportView:
        """The Monday–Sunday week that contains ``day`` (this week by default)."""

    @abstractmethod
    def weekly_report_pdf(self, actor: Actor, day: date | None) -> ReportFile: ...

    @abstractmethod
    def send_last_week(self) -> int:
        """Emails last week's report (PDF attached) to the active Administradores; returns how
        many recipients. Celery Beat, Mondays 07:00."""
