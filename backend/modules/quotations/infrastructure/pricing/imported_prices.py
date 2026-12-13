"""Adapter of ``ImportedPriceHistory``: confirmed WhatsApp samples, read through the price history
module's inbound port (FR-02-24)."""

from datetime import date
from decimal import Decimal
from uuid import UUID

from modules.price_history.ports.inbound.price_history_use_cases import ConfirmedPriceSamples
from modules.quotations.ports.outbound.ports import ImportedPriceHistory, PriceSample


class WhatsAppPriceHistory(ImportedPriceHistory):
    """Adapter pattern. Client interface: ``ImportedPriceHistory``. Service:
    ``ConfirmedPriceSamples``, whose samples it translates (``product_name`` → ``description``)."""

    def __init__(self, samples: ConfirmedPriceSamples) -> None:
        self._samples = samples

    def unit_prices(self, product_id: UUID, since: date) -> list[Decimal]:
        return self._samples.unit_prices(product_id, since)

    def reference_samples(self, since: date, limit: int) -> list[PriceSample]:
        return [
            PriceSample(
                product_id=r.product_id,
                product_code=r.product_code,
                description=r.product_name,
                unit_of_measure="",
                quantity=r.quantity,
                unit_price=r.unit_price,
            )
            for r in self._samples.references(since, limit)
        ]
