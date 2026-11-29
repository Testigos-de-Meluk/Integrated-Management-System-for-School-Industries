"""Inbound ports of the Price History module (FR-02-24, US 2.42, US 2.43).

* ``PriceHistoryImport``: the "Historial de precios" screen, ``PRICE_HISTORY_IMPORT``.
* ``ExtractionRunner``: the background extraction (Celery), no ``Actor``.
* ``ConfirmedPriceSamples``: used by the quotations module's price estimator, no ``Actor``.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from modules.price_history.ports.outbound.ports import FragmentData
from modules.shared_kernel.domain.pagination import Page, PageRequest
from modules.shared_kernel.domain.security import Actor

IMPORT_STATUSES = ("PROCESSING", "READY_FOR_REVIEW", "COMPLETED", "FAILED")
SAMPLE_STATUSES = ("PENDING_REVIEW", "CONFIRMED", "DISCARDED")
DATE_ORDERS = ("DMY", "MDY")


@dataclass(frozen=True, slots=True)
class UploadCommand:
    file_name: str
    content: bytes
    date_order: str | None = None  # "DMY" / "MDY", only when the chat's dates are ambiguous


@dataclass(frozen=True, slots=True)
class ImportView:
    id: UUID
    file_name: str
    chat_format: str
    status: str
    failure_detail: str
    uploaded_at: datetime
    uploaded_by_name: str
    fragments: int
    pending: int
    confirmed: int
    discarded: int


@dataclass(frozen=True, slots=True)
class SampleView:
    id: UUID
    batch_id: UUID
    observed_on: date
    extracted_product_text: str
    quantity: int
    unit_price: Decimal
    status: str
    product_id: UUID | None
    product_code: str
    product_name: str
    reviewed_by_name: str
    reviewed_at: datetime | None


@dataclass(frozen=True, slots=True)
class ReviewCommand:
    product_id: UUID | None
    quantity: int
    unit_price: Decimal


class PriceHistoryImport(ABC):
    @abstractmethod
    def upload(self, actor: Actor, command: UploadCommand) -> ImportView:
        """US 2.42: parses and anonymizes the chat at once (the file is never stored) and
        extracts the samples in the background."""

    @abstractmethod
    def list_imports(self, actor: Actor, page_request: PageRequest) -> Page[ImportView]: ...

    @abstractmethod
    def get_import(self, actor: Actor, batch_id: UUID) -> ImportView: ...

    @abstractmethod
    def list_samples(
        self, actor: Actor, batch_id: UUID, status: str | None, page_request: PageRequest
    ) -> Page[SampleView]: ...

    @abstractmethod
    def save_sample(self, actor: Actor, sample_id: UUID, command: ReviewCommand) -> SampleView:
        """Corrects product, quantity or price without confirming."""

    @abstractmethod
    def confirm_sample(self, actor: Actor, sample_id: UUID, command: ReviewCommand) -> SampleView:
        """US 2.43.2–4: requires an active catalog product."""

    @abstractmethod
    def discard_sample(self, actor: Actor, sample_id: UUID) -> SampleView: ...


class ExtractionRunner(ABC):
    @abstractmethod
    def run_extraction(self, batch_id: UUID, fragments: list[FragmentData]) -> None: ...


@dataclass(frozen=True, slots=True)
class ReferencePrice:
    product_id: UUID
    product_code: str
    product_name: str
    quantity: int
    unit_price: Decimal
    observed_on: date


class ConfirmedPriceSamples(ABC):
    @abstractmethod
    def unit_prices(self, product_id: UUID, since: date) -> list[Decimal]:
        """Confirmed WhatsApp unit prices of one product since ``since``."""

    @abstractmethod
    def references(self, since: date, limit: int) -> list[ReferencePrice]:
        """Recent confirmed samples, at most one per product (AI references)."""


class PriceHistoryIndicators(ABC):
    @abstractmethod
    def pending_review_count(self) -> int:
        """Samples waiting for review (home dashboard). No ``Actor``."""
