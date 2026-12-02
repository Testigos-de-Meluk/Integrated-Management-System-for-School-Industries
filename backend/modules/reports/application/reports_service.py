"""Home dashboard and weekly report (implements ``HomeDashboard`` and ``WeeklyReports``).

Facade pattern: one call to ``ReportsService`` (the facade) gathers the data of several modules (the
subsystem), which do not know that it exists.

It only reads: every figure comes from another module's inbound port, and each section of the
dashboard is filled only if the user's role has the matching permission.
"""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta

from modules.backups.ports.inbound.backup_use_cases import BackupIndicators
from modules.price_history.ports.inbound.price_history_use_cases import PriceHistoryIndicators
from modules.quotations.ports.inbound.quotation_indicators import QuotationIndicators
from modules.reports.domain.weeks import ReportWeek, requested_week, week_of
from modules.reports.ports.inbound.reports import (
    ActivityView,
    BackupStatus,
    DashboardView,
    HomeDashboard,
    ReportFile,
    TaskView,
    TopProduct,
    WeekCard,
    WeeklyReports,
    WeeklyReportView,
)
from modules.reports.ports.outbound.ports import ReportPdfRenderer
from modules.shared_kernel.domain.document_numbers import business_date
from modules.shared_kernel.domain.notifications import Attachment, EmailMessage
from modules.shared_kernel.domain.pagination import PageRequest
from modules.shared_kernel.domain.security import Actor, Permission
from modules.shared_kernel.ports.inbound.audit_log import AuditFilters, AuditLog
from modules.shared_kernel.ports.outbound.notifier import Notifier
from modules.user_accounts.ports.inbound.administrator_directory import AdministratorDirectory
from modules.work_orders.ports.inbound.work_order_indicators import WorkOrderIndicators
from modules.work_orders.ports.inbound.work_order_management import WorkOrderManagement

NEXT_TASKS = 5
RECENT_ACTIVITY = 5


class ReportsService(HomeDashboard, WeeklyReports):
    def __init__(
        self,
        *,
        quotations: QuotationIndicators,
        work_orders: WorkOrderIndicators,
        work_order_management: WorkOrderManagement,
        backups: BackupIndicators,
        price_history: PriceHistoryIndicators,
        audit_log: AuditLog,
        administrators: AdministratorDirectory,
        notifier: Notifier,
        pdf: ReportPdfRenderer,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._quotations = quotations
        self._work_orders = work_orders
        self._management = work_order_management
        self._backups = backups
        self._price_history = price_history
        self._audit_log = audit_log
        self._administrators = administrators
        self._notifier = notifier
        self._pdf = pdf
        self._now = clock

    # --- Home dashboard ------------------------------------------------------------------------

    def dashboard(self, actor: Actor) -> DashboardView:
        now = self._now()
        today = business_date(now)
        can = actor.has_permission
        tasks: list[TaskView] = []

        pending_quotations = received = None
        if can(Permission.QUOTATION_MANAGE):
            pending_quotations = self._quotations.pending_review_count()
            received = self._quotations.received_between(now - timedelta(days=7), now)
            tasks += [
                TaskView(
                    "REVIEW_QUOTATION", q.id, q.number, q.requester, business_date(q.issued_at)
                )
                for q in self._quotations.oldest_pending(NEXT_TASKS)
            ]

        approved_without_order = to_reconcile = overdue = pending_export = None
        if can(Permission.WORK_ORDER_MANAGE):
            counts = self._work_orders.counts(today)
            to_reconcile, overdue = counts.to_reconcile, counts.overdue
            available = self._management.available_quotations(
                actor, None, PageRequest(1, NEXT_TASKS)
            )
            approved_without_order = available.total
            tasks += [
                TaskView(
                    "GENERATE_WORK_ORDER",
                    q.id,
                    q.number,
                    q.customer_name or q.requester_institution or q.requester_name,
                    business_date(q.approved_at),
                )
                for q in available.items
            ]
            tasks += [
                TaskView(
                    "OVERDUE_WORK_ORDER", o.id, o.number, o.customer_name, o.agreed_delivery_date
                )
                for o in self._work_orders.overdue(today, NEXT_TASKS)
            ]
            if can(Permission.EXPORT_QUEUE_MANAGE):
                pending_export = counts.pending_export

        backup = None
        if can(Permission.BACKUP_MANAGE):
            status = self._backups.status()
            backup = BackupStatus(
                status.latest_file_name,
                status.latest_created_at,
                status.latest_integrity,
                status.corrupted,
            )

        week = None
        if can(Permission.REPORT_VIEW):
            this_week = week_of(today)
            summary = self._quotations.week(this_week.start, this_week.end)
            week = WeekCard(
                this_week.first_day,
                this_week.last_day,
                summary.received,
                summary.approved,
                summary.rejected,
                summary.still_pending,
            )

        activity = None
        if can(Permission.AUDIT_LOG_VIEW):
            page = self._audit_log.search(actor, AuditFilters(), PageRequest(1, RECENT_ACTIVITY))
            activity = tuple(
                ActivityView(
                    e.id, e.occurred_at, e.actor_name, e.action_label, e.entity_label, e.reference
                )
                for e in page.items
            )

        return DashboardView(
            pending_quotations=pending_quotations,
            received_last_7_days=received,
            approved_without_order=approved_without_order,
            pending_export=pending_export,
            to_reconcile=to_reconcile,
            overdue=overdue,
            pending_price_samples=(
                self._price_history.pending_review_count()
                if can(Permission.PRICE_HISTORY_IMPORT)
                else None
            ),
            backup=backup,
            next_tasks=tuple(sorted(tasks, key=lambda t: (t.since, t.reference))[:NEXT_TASKS]),
            week=week,
            activity=activity,
        )

    # --- Weekly report -------------------------------------------------------------------------

    def weekly_report(self, actor: Actor, day) -> WeeklyReportView:
        actor.require(Permission.REPORT_VIEW)
        return self._report(requested_week(day, business_date(self._now())))

    def weekly_report_pdf(self, actor: Actor, day) -> ReportFile:
        actor.require(Permission.REPORT_VIEW)
        report = self._report(requested_week(day, business_date(self._now())))
        return ReportFile(_file_name(report), self._pdf.render(report))

    def send_last_week(self) -> int:
        recipients = tuple(self._administrators.administrator_emails())
        if not recipients:
            return 0
        report = self._report(week_of(business_date(self._now())).previous)
        period = f"{report.first_day:%d/%m/%Y} al {report.last_day:%d/%m/%Y}"
        self._notifier.send(
            EmailMessage(
                to=recipients,
                subject=f"Informe semanal de IMSI: {period}",
                body=(
                    f"Informe de la semana del {period}.\n\n"
                    f"Cotizaciones recibidas: {report.received}\n"
                    f"Aprobadas: {report.approved} · Rechazadas: {report.rejected} · "
                    f"Pendientes: {report.still_pending}\n"
                    f"O.T. generadas: {report.work_orders_generated} · Despachadas: "
                    f"{report.work_orders_dispatched} (a tiempo: {report.dispatched_on_time})\n\n"
                    "El detalle está en el PDF adjunto y en IMSI → Inicio → «Ver informe»."
                ),
                attachments=(Attachment(_file_name(report), self._pdf.render(report)),),
            )
        )
        return len(recipients)

    def _report(self, week: ReportWeek) -> WeeklyReportView:
        quotations = self._quotations.week(week.start, week.end)
        orders = self._work_orders.week(week.start, week.end, week.first_day, week.last_day)
        decided = quotations.approved + quotations.rejected
        return WeeklyReportView(
            first_day=week.first_day,
            last_day=week.last_day,
            received=quotations.received,
            approved=quotations.approved,
            rejected=quotations.rejected,
            still_pending=quotations.still_pending,
            approval_rate=round(100 * quotations.approved / decided, 1) if decided else None,
            approved_total=quotations.approved_total,
            average_response_business_days=quotations.average_response_business_days,
            work_orders_generated=orders.generated,
            work_orders_exported=orders.exported,
            work_orders_dispatched=orders.dispatched,
            dispatched_on_time=orders.on_time,
            dispatched_late=orders.late,
            work_orders_cancelled=orders.cancelled,
            top_products=tuple(
                TopProduct(p.code, p.description, p.quotations, p.units)
                for p in quotations.top_products
            ),
        )


def _file_name(report: WeeklyReportView) -> str:
    return f"IMSI-informe-semanal-{report.first_day:%Y%m%d}.pdf"
