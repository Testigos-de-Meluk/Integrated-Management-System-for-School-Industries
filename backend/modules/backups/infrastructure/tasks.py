"""Celery tasks of the Backups module (scheduled in ``CELERY_BEAT_SCHEDULE``)."""

import logging

from celery import shared_task

from .dependencies import scheduled_backups

logger = logging.getLogger(__name__)


@shared_task(acks_late=False)  # never re-run a backup because a worker restarted mid-way
def run_backup_if_due() -> str:
    result = scheduled_backups().run_if_due()
    if result.error:
        logger.warning("Scheduled backup failed: %s", result.error)
    return "ran" if result.ran else "not due"


@shared_task(acks_late=False)
def verify_all_backups() -> str:
    result = scheduled_backups().verify_all()
    return f"{result.verified} verified, {result.corrupted} corrupted"
