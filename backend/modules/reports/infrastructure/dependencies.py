"""Composition root of the Reports module. It only wires other modules' inbound ports."""

from functools import lru_cache

from modules.backups.infrastructure.dependencies import backup_indicators
from modules.price_history.infrastructure.dependencies import price_history_indicators
from modules.quotations.infrastructure.dependencies import quotation_indicators
from modules.reports.application.reports_service import ReportsService
from modules.reports.ports.inbound.reports import HomeDashboard, WeeklyReports
from modules.shared_kernel.infrastructure.audit.api import audit_log
from modules.shared_kernel.infrastructure.notifications.celery_email_notifier import (
    CeleryEmailNotifier,
)
from modules.user_accounts.infrastructure.dependencies import administrator_directory
from modules.work_orders.infrastructure.dependencies import (
    work_order_indicators,
    work_order_management,
)

from .pdf import ReportLabWeeklyReport


@lru_cache(maxsize=1)
def reports_service() -> ReportsService:
    return ReportsService(
        quotations=quotation_indicators(),
        work_orders=work_order_indicators(),
        work_order_management=work_order_management(),
        backups=backup_indicators(),
        price_history=price_history_indicators(),
        audit_log=audit_log(),
        administrators=administrator_directory(),
        notifier=CeleryEmailNotifier(),
        pdf=ReportLabWeeklyReport(),
    )


def home_dashboard() -> HomeDashboard:
    return reports_service()


def weekly_reports() -> WeeklyReports:
    return reports_service()
