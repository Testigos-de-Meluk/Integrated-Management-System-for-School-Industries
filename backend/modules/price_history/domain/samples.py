"""WhatsApp price imports and the samples extracted from them (FR-02-24, US 2.42, US 2.43).

A sample is a unit price (VAT included, like the approved quotations) read from a chat. It stays
"Pendiente de revisión" until a person matches it to a catalog product and confirms it (they may
correct quantity and price first), or discards it. Only confirmed samples feed the estimator, and
only for products without enough approved quotations. Samples never change the catalog.
"""

import hashlib
import unicodedata
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from enum import StrEnum
from uuid import UUID, uuid4

from modules.shared_kernel.domain.exceptions import ConflictError, ValidationError

MAX_QUANTITY = 100_000
MAX_UNIT_PRICE = Decimal(100_000_000)
PRODUCT_TEXT_MAX = 200


class ImportStatus(StrEnum):
    PROCESSING = "PROCESSING"  # "Procesando"
    READY_FOR_REVIEW = "READY_FOR_REVIEW"  # "Lista para revisión"
    COMPLETED = "COMPLETED"  # "Revisada"
    FAILED = "FAILED"  # "Falló"


class SampleStatus(StrEnum):
    PENDING_REVIEW = "PENDING_REVIEW"  # "Pendiente de revisión"
    CONFIRMED = "CONFIRMED"  # "Confirmada"
    DISCARDED = "DISCARDED"  # "Descartada"


class SampleNotPending(ConflictError):
    default_message = "Esta muestra ya fue revisada."
    code = "SAMPLE_ALREADY_REVIEWED"


def clean_quantity(value: object) -> int:
    try:
        quantity = int(value)
    except (TypeError, ValueError) as error:
        raise ValidationError.for_field(
            "quantity", "La cantidad debe ser un número entero."
        ) from error
    if not 0 < quantity <= MAX_QUANTITY:
        raise ValidationError.for_field(
            "quantity", f"La cantidad debe estar entre 1 y {MAX_QUANTITY:,}.".replace(",", ".")
        )
    return quantity


def clean_unit_price(value: object) -> Decimal:
    try:
        price = Decimal(str(value))
    except (InvalidOperation, ValueError) as error:
        raise ValidationError.for_field("unit_price", "El precio no es válido.") from error
    if not price.is_finite() or price <= 0 or price > MAX_UNIT_PRICE:
        raise ValidationError.for_field("unit_price", "El precio unitario debe ser mayor que 0.")
    return price.quantize(Decimal(1))  # whole pesos


def normalized_text(text: str) -> str:
    plain = unicodedata.normalize("NFKD", text.lower())
    return " ".join("".join(c for c in plain if not unicodedata.combining(c)).split())


def sample_key(observed_on: date, product_text: str, quantity: int, unit_price: Decimal) -> str:
    """Identity used to skip samples already imported from an earlier export of the same chat."""
    raw = f"{observed_on.isoformat()}|{normalized_text(product_text)}|{quantity}|{unit_price}"
    return hashlib.sha256(raw.encode()).hexdigest()


@dataclass(eq=False, slots=True)
class PriceImportBatch:
    file_name: str
    chat_format: str  # TXT / MD
    file_sha256: str  # only the fingerprint: the file itself is never stored (Law 1581)
    uploaded_at: datetime
    uploaded_by_id: UUID | None
    uploaded_by_name: str
    status: ImportStatus = ImportStatus.PROCESSING
    fragments: int = 0
    failure_detail: str = ""
    finished_at: datetime | None = None
    id: UUID = field(default_factory=uuid4)

    def extracted(self, samples: int, now: datetime) -> None:
        self.status = ImportStatus.READY_FOR_REVIEW if samples else ImportStatus.COMPLETED
        self.finished_at = now

    def failed(self, detail: str, now: datetime) -> None:
        self.status = ImportStatus.FAILED
        self.failure_detail = detail
        self.finished_at = now


@dataclass(eq=False, slots=True)
class HistoricalPriceSample:
    batch_id: UUID
    observed_on: date
    extracted_product_text: str
    quantity: int
    unit_price: Decimal
    dedupe_key: str
    status: SampleStatus = SampleStatus.PENDING_REVIEW
    product_id: UUID | None = None
    product_code: str = ""  # snapshot of the matched product
    product_name: str = ""
    reviewed_by_name: str = ""
    reviewed_at: datetime | None = None
    currency: str = "COP"
    id: UUID = field(default_factory=uuid4)

    @classmethod
    def extracted(
        cls, batch_id: UUID, observed_on: date, product_text: str, quantity, unit_price
    ) -> "HistoricalPriceSample":
        text = " ".join(str(product_text or "").split())[:PRODUCT_TEXT_MAX]
        if not text:
            raise ValidationError.for_field("product_text", "Falta el producto.")
        quantity = clean_quantity(quantity)
        price = clean_unit_price(unit_price)
        return cls(
            batch_id=batch_id,
            observed_on=observed_on,
            extracted_product_text=text,
            quantity=quantity,
            unit_price=price,
            dedupe_key=sample_key(observed_on, text, quantity, price),
        )

    def _require_pending(self) -> None:
        if self.status is not SampleStatus.PENDING_REVIEW:
            raise SampleNotPending()

    def review(
        self,
        *,
        product: tuple[UUID, str, str] | None,
        quantity: object,
        unit_price: object,
        confirm: bool,
        by_name: str,
        now: datetime,
    ) -> None:
        """Corrects the sample and, if ``confirm``, confirms it (US 2.43.2: a product is
        required). ``product`` = (id, code, name) of an active catalog product."""
        self._require_pending()
        quantity = clean_quantity(quantity)
        price = clean_unit_price(unit_price)
        if confirm and product is None:
            raise ValidationError.for_field(
                "product_id", "Asocie la muestra a un producto del catálogo antes de confirmarla."
            )
        self.quantity, self.unit_price = quantity, price
        if product is not None:
            self.product_id, self.product_code, self.product_name = product
        if confirm:
            self.status = SampleStatus.CONFIRMED
            self.reviewed_by_name = by_name
            self.reviewed_at = now

    def discard(self, by_name: str, now: datetime) -> None:
        self._require_pending()
        self.status = SampleStatus.DISCARDED
        self.reviewed_by_name = by_name
        self.reviewed_at = now
