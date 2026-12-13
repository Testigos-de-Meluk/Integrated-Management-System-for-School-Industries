"""Celery tasks of the Backups module (scheduled in ``CELERY_BEAT_SCHEDULE``)."""

import logging
from uuid import UUID

from celery import shared_task

from modules.shared_kernel.infrastructure import maintenance

from .dependencies import restore_runner, scheduled_backups

logger = logging.getLogger(__name__)


@shared_task(acks_late=False)  # never re-run a backup because a worker restarted mid-way
def run_backup_if_due() -> str:
    if maintenance.is_on():
        return "skipped: maintenance"  # a restore is running; the next check catches up
    result = scheduled_backups().run_if_due()
    if result.error:
        logger.warning("Scheduled backup failed: %s", result.error)
    return "ran" if result.ran else "not due"


@shared_task(acks_late=False)
def verify_all_backups() -> str:
    result = scheduled_backups().verify_all()
    return f"{result.verified} verified, {result.corrupted} corrupted"


@shared_task(acks_late=False)
def verify_restore(process_id: str) -> None:
    """FR-01-09: the isolated test of a backup before restoring it."""
    restore_runner().run_verification(UUID(process_id))


@shared_task(acks_late=False)  # a restore must never run twice by itself
def run_restore(process_id: str) -> None:
    restore_runner().run_restore(UUID(process_id))
