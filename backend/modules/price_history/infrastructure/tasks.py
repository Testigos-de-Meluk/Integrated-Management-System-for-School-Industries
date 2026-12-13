"""Celery tasks of the Price History module."""

from datetime import date
from uuid import UUID

from celery import shared_task

from modules.price_history.ports.outbound.ports import FragmentData

from .dependencies import extraction_runner


@shared_task(acks_late=False)
def extract_price_samples(batch_id: str, fragments: list[list]) -> None:
    """US 2.42.2: the AI extracts candidate samples from the anonymized fragments."""
    extraction_runner().run_extraction(
        UUID(batch_id),
        [FragmentData(int(i), date.fromisoformat(day), str(text)) for i, day, text in fragments],
    )
