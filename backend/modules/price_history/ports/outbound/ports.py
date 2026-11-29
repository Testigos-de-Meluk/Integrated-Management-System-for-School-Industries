"""Outbound ports of the Price History module."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from uuid import UUID

from modules.price_history.domain.samples import HistoricalPriceSample, PriceImportBatch
from modules.shared_kernel.domain.pagination import Page, PageRequest


class ExtractionError(Exception):
    """The AI could not extract the samples; ``str()`` is a Spanish message."""


@dataclass(frozen=True, slots=True)
class FragmentData:
    """An anonymized piece of chat around a price (plain values: it travels through Celery)."""

    index: int
    observed_on: date
    text: str


@dataclass(frozen=True, slots=True)
class ExtractedSample:
    fragment_index: int
    product_text: str
    quantity: object  # validated by the domain
    unit_price: object


class PriceSampleExtractor(ABC):
    @property
    @abstractmethod
    def available(self) -> bool: ...

    @abstractmethod
    def extract(self, fragments: list[FragmentData]) -> list[ExtractedSample]:
        """Raises ``ExtractionError``."""


class ExtractionJobs(ABC):
    @abstractmethod
    def extract_later(self, batch_id: UUID, fragments: list[FragmentData]) -> None: ...


class ImportRepository(ABC):
    @abstractmethod
    def add(self, batch: PriceImportBatch) -> None: ...

    @abstractmethod
    def update(self, batch: PriceImportBatch) -> None: ...

    @abstractmethod
    def get(self, batch_id: UUID) -> PriceImportBatch | None: ...

    @abstractmethod
    def by_hash(self, file_sha256: str) -> PriceImportBatch | None:
        """An earlier import of the same file that did not fail."""

    @abstractmethod
    def latest(self, page_request: PageRequest) -> Page[PriceImportBatch]: ...


@dataclass(frozen=True, slots=True)
class SampleCounts:
    pending: int = 0
    confirmed: int = 0
    discarded: int = 0


class SampleRepository(ABC):
    @abstractmethod
    def add_many(self, samples: list[HistoricalPriceSample]) -> None: ...

    @abstractmethod
    def update(self, sample: HistoricalPriceSample) -> None: ...

    @abstractmethod
    def get(self, sample_id: UUID) -> HistoricalPriceSample | None: ...

    @abstractmethod
    def existing_keys(self, keys: set[str]) -> set[str]: ...

    @abstractmethod
    def of_batch(
        self, batch_id: UUID, status: str | None, page_request: PageRequest
    ) -> Page[HistoricalPriceSample]:
        """Oldest message first."""

    @abstractmethod
    def counts(self, batch_ids: list[UUID]) -> dict[UUID, SampleCounts]: ...

    @abstractmethod
    def pending_total(self) -> int: ...

    @abstractmethod
    def confirmed_unit_prices(self, product_id: UUID, since: date) -> list[Decimal]: ...

    @abstractmethod
    def confirmed_references(self, since: date, limit: int) -> list[HistoricalPriceSample]:
        """Newest first, at most one per product."""


@dataclass(frozen=True, slots=True)
class ProductInfo:
    id: UUID
    code: str
    name: str
    unit_of_measure: str


class Products(ABC):
    @abstractmethod
    def active_by_ids(self, product_ids: list[UUID]) -> dict[UUID, ProductInfo]: ...
