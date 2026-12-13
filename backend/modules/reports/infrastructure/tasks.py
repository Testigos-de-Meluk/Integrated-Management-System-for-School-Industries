"""Celery tasks of the Reports module (scheduled in ``CELERY_BEAT_SCHEDULE``)."""

from celery import shared_task

from .dependencies import weekly_reports


@shared_task(acks_late=False)
def send_weekly_report() -> int:
    """Mondays 07:00 (Bogotá): last week's report to the active Administradores."""
    return weekly_reports().send_last_week()
