"""Composition root of the Price History module."""

from functools import lru_cache

from modules.price_history.application.price_history_service import PriceHistoryService
from modules.price_history.ports.inbound.price_history_use_cases import (
    ConfirmedPriceSamples,
    ExtractionRunner,
    PriceHistoryImport,
    PriceHistoryIndicators,
)
from modules.products.infrastructure.dependencies import product_catalog
from modules.shared_kernel.infrastructure.audit.database_audit_logger import DatabaseAuditLogger
from modules.shared_kernel.infrastructure.llm import language_model

from .extraction import AiPriceSampleExtractor, CeleryExtractionJobs
from .persistence.repositories import (
    CatalogProducts,
    DjangoImportRepository,
    DjangoSampleRepository,
)


@lru_cache(maxsize=1)
def price_history_service() -> PriceHistoryService:
    return PriceHistoryService(
        imports=DjangoImportRepository(),
        samples=DjangoSampleRepository(),
        extractor=AiPriceSampleExtractor(language_model()),
        jobs=CeleryExtractionJobs(),
        products=CatalogProducts(product_catalog()),  # inbound port of the products module
        audit_logger=DatabaseAuditLogger(),
    )


def price_history_import() -> PriceHistoryImport:
    """The "Historial de precios" screen."""
    return price_history_service()


def extraction_runner() -> ExtractionRunner:
    return price_history_service()


def confirmed_price_samples() -> ConfirmedPriceSamples:
    """For the quotations module's price estimator."""
    return price_history_service()


def price_history_indicators() -> PriceHistoryIndicators:
    """For the reports module (home dashboard)."""
    return price_history_service()
