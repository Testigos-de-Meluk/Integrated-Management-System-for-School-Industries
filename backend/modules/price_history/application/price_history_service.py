"""WhatsApp price history use cases (implements the three inbound ports).

Upload (in the request): read the file in memory (.txt, .md or the .zip of an iPhone export) →
parse the chat → anonymize → keep only fragments around a price → store the batch (with the file's
SHA-256, never the file) → extract in the background. Extraction: the AI reads the fragments, each
sample is validated, cleaned of names once more and de-duplicated against every earlier import.
"""

import hashlib
import io
import zipfile
from collections.abc import Callable
from datetime import UTC, date, datetime
from decimal import Decimal
from uuid import UUID

from modules.price_history.domain.anonymizer import anonymize, anonymize_text
from modules.price_history.domain.chat import DateOrder, parse_chat
from modules.price_history.domain.fragments import build_fragments
from modules.price_history.domain.samples import (
    HistoricalPriceSample,
    ImportStatus,
    PriceImportBatch,
)
from modules.price_history.ports.inbound.price_history_use_cases import (
    DATE_ORDERS,
    SAMPLE_STATUSES,
    ConfirmedPriceSamples,
    ExtractionRunner,
    ImportView,
    PriceHistoryImport,
    PriceHistoryIndicators,
    ReferencePrice,
    ReviewCommand,
    SampleView,
    UploadCommand,
)
from modules.price_history.ports.outbound.ports import (
    ExtractionError,
    ExtractionJobs,
    FragmentData,
    ImportRepository,
    PriceSampleExtractor,
    Products,
    SampleCounts,
    SampleRepository,
)
from modules.shared_kernel.domain.audit import ActorType, AuditAction, AuditRecord, OperationResult
from modules.shared_kernel.domain.exceptions import (
    ConflictError,
    NotFoundError,
    ServiceUnavailableError,
    ValidationError,
)
from modules.shared_kernel.domain.pagination import Page, PageRequest
from modules.shared_kernel.domain.security import Actor, Permission
from modules.shared_kernel.ports.outbound.audit_logger import AuditLogger

MAX_FILE_BYTES = 5 * 1024 * 1024
ALLOWED_EXTENSIONS = (".txt", ".md", ".zip")


class ImportNotFound(NotFoundError):
    default_message = "La importación no existe."


class SampleNotFound(NotFoundError):
    default_message = "La muestra no existe."


class AlreadyImported(ConflictError):
    code = "ALREADY_IMPORTED"

    def __init__(self, when: datetime) -> None:
        super().__init__(f"Este archivo ya se importó el {when:%d/%m/%Y}.")


def _invalid_file(message: str) -> ValidationError:
    return ValidationError.for_field("file", message)


def read_chat_text(file_name: str, content: bytes) -> tuple[str, str]:
    """(name of the chat file, its text). An iPhone .zip is opened in memory: only its .txt."""
    name = file_name.lower()
    if not name.endswith(ALLOWED_EXTENSIONS):
        raise _invalid_file("Suba el chat exportado en formato .txt, .md o .zip.")
    if not content:
        raise _invalid_file("El archivo está vacío.")
    if len(content) > MAX_FILE_BYTES:
        raise _invalid_file("El archivo supera el máximo de 5 MB.")
    if name.endswith(".zip"):
        try:
            with zipfile.ZipFile(io.BytesIO(content)) as archive:
                chats = [i for i in archive.infolist() if i.filename.lower().endswith(".txt")]
                if not chats or chats[0].file_size > MAX_FILE_BYTES:
                    raise _invalid_file("El .zip no contiene el chat (.txt) o es demasiado grande.")
                content, file_name = archive.read(chats[0]), chats[0].filename
        except zipfile.BadZipFile as error:
            raise _invalid_file("El .zip está dañado.") from error
    for encoding in ("utf-8-sig", "cp1252"):
        try:
            return file_name, content.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise _invalid_file("No se pudo leer el texto del archivo.")


class PriceHistoryService(
    PriceHistoryImport, ExtractionRunner, ConfirmedPriceSamples, PriceHistoryIndicators
):
    def __init__(
        self,
        *,
        imports: ImportRepository,
        samples: SampleRepository,
        extractor: PriceSampleExtractor,
        jobs: ExtractionJobs,
        products: Products,
        audit_logger: AuditLogger,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._imports = imports
        self._samples = samples
        self._extractor = extractor
        self._jobs = jobs
        self._products = products
        self._audit = audit_logger
        self._now = clock

    # --- Screen --------------------------------------------------------------------------------

    def upload(self, actor: Actor, command: UploadCommand) -> ImportView:
        actor.require(Permission.PRICE_HISTORY_IMPORT)
        if not self._extractor.available:
            raise ServiceUnavailableError(
                "La importación necesita la IA y no está configurada en este momento."
            )
        if command.date_order and command.date_order not in DATE_ORDERS:
            raise ValidationError.for_field("date_order", "Formato de fecha no válido.")
        fingerprint = hashlib.sha256(command.content).hexdigest()
        earlier = self._imports.by_hash(fingerprint)
        if earlier is not None:
            raise AlreadyImported(earlier.uploaded_at)
        chat_file, text = read_chat_text(command.file_name, command.content)
        order = DateOrder(command.date_order) if command.date_order else None
        messages = anonymize(parse_chat(chat_file, text, order))
        del text  # the original is not kept anywhere (Law 1581, US 2.42.5)
        fragments = build_fragments(messages)

        now = self._now()
        batch = PriceImportBatch(
            file_name=command.file_name[:150],
            chat_format="MD" if chat_file.lower().endswith(".md") else "TXT",
            file_sha256=fingerprint,
            uploaded_at=now,
            uploaded_by_id=actor.user_id,
            uploaded_by_name=actor.display_name or actor.role.value,
            fragments=len(fragments),
        )
        if not fragments:
            batch.extracted(0, now)
        self._imports.add(batch)
        self._log(AuditAction.CREATED, actor, batch, f"{len(messages)} mensajes leídos")
        if fragments:
            self._jobs.extract_later(
                batch.id, [FragmentData(f.index, f.observed_on, f.text) for f in fragments]
            )
        return self._view(batch)

    def list_imports(self, actor: Actor, page_request: PageRequest) -> Page[ImportView]:
        actor.require(Permission.PRICE_HISTORY_IMPORT)
        page = self._imports.latest(page_request)
        counts = self._samples.counts([b.id for b in page.items])
        return Page([self._view(b, counts.get(b.id)) for b in page.items], page.total, page.request)

    def get_import(self, actor: Actor, batch_id: UUID) -> ImportView:
        actor.require(Permission.PRICE_HISTORY_IMPORT)
        batch = self._batch(batch_id)
        return self._view(batch, self._samples.counts([batch.id]).get(batch.id))

    def list_samples(
        self, actor: Actor, batch_id: UUID, status: str | None, page_request: PageRequest
    ) -> Page[SampleView]:
        actor.require(Permission.PRICE_HISTORY_IMPORT)
        self._batch(batch_id)
        if status and status not in SAMPLE_STATUSES:
            raise ValidationError.for_field("status", "Estado no válido.")
        page = self._samples.of_batch(batch_id, status or None, page_request)
        return Page([_sample_view(s) for s in page.items], page.total, page.request)

    def save_sample(self, actor: Actor, sample_id: UUID, command: ReviewCommand) -> SampleView:
        return self._review(actor, sample_id, command, confirm=False)

    def confirm_sample(self, actor: Actor, sample_id: UUID, command: ReviewCommand) -> SampleView:
        return self._review(actor, sample_id, command, confirm=True)

    def discard_sample(self, actor: Actor, sample_id: UUID) -> SampleView:
        actor.require(Permission.PRICE_HISTORY_IMPORT)
        sample = self._sample(sample_id)
        sample.discard(actor.display_name or actor.role.value, self._now())
        self._samples.update(sample)
        self._log_sample(AuditAction.STATUS_CHANGED, actor, sample)
        self._close_batch_if_reviewed(sample.batch_id)
        return _sample_view(sample)

    # --- Background ----------------------------------------------------------------------------

    def run_extraction(self, batch_id: UUID, fragments: list[FragmentData]) -> None:
        batch = self._imports.get(batch_id)
        if batch is None or batch.status is not ImportStatus.PROCESSING:
            return
        now = self._now()
        try:
            extracted = self._extractor.extract(fragments)
        except ExtractionError as error:
            batch.failed(str(error), now)
            self._imports.update(batch)
            self._log(AuditAction.STATUS_CHANGED, None, batch, str(error), OperationResult.FAILURE)
            return
        by_index = {f.index: f for f in fragments}
        candidates: dict[str, HistoricalPriceSample] = {}
        for item in extracted:
            fragment = by_index.get(item.fragment_index)
            if fragment is None:
                continue
            try:
                sample = HistoricalPriceSample.extracted(
                    batch.id,
                    fragment.observed_on,
                    anonymize_text(str(item.product_text or ""), set()),
                    item.quantity,
                    item.unit_price,
                )
            except ValidationError:
                continue  # unusable line of the AI answer (US 2.42.4: it never creates a sample)
            candidates.setdefault(sample.dedupe_key, sample)
        already = self._samples.existing_keys(set(candidates))
        new = [s for key, s in candidates.items() if key not in already]
        self._samples.add_many(new)
        batch.extracted(len(new), self._now())
        self._imports.update(batch)
        self._log(
            AuditAction.STATUS_CHANGED,
            None,
            batch,
            f"{len(new)} muestras nuevas, {len(candidates) - len(new)} repetidas",
        )

    def pending_review_count(self) -> int:
        return self._samples.pending_total()

    # --- For the price estimator (quotations) --------------------------------------------------

    def unit_prices(self, product_id: UUID, since: date) -> list[Decimal]:
        return self._samples.confirmed_unit_prices(product_id, since)

    def references(self, since: date, limit: int) -> list[ReferencePrice]:
        return [
            ReferencePrice(
                s.product_id,
                s.product_code,
                s.product_name,
                s.quantity,
                s.unit_price,
                s.observed_on,
            )
            for s in self._samples.confirmed_references(since, limit)
            if s.product_id is not None
        ]

    # --- Helpers -------------------------------------------------------------------------------

    def _review(
        self, actor: Actor, sample_id: UUID, command: ReviewCommand, *, confirm: bool
    ) -> SampleView:
        actor.require(Permission.PRICE_HISTORY_IMPORT)
        sample = self._sample(sample_id)
        product = None
        if command.product_id is not None:
            info = self._products.active_by_ids([command.product_id]).get(command.product_id)
            if info is None:
                raise ValidationError.for_field(
                    "product_id", "Elija un producto activo del catálogo."
                )
            product = (info.id, info.code, info.name)
        sample.review(
            product=product,
            quantity=command.quantity,
            unit_price=command.unit_price,
            confirm=confirm,
            by_name=actor.display_name or actor.role.value,
            now=self._now(),
        )
        self._samples.update(sample)
        self._log_sample(
            AuditAction.STATUS_CHANGED if confirm else AuditAction.UPDATED, actor, sample
        )
        if confirm:
            self._close_batch_if_reviewed(sample.batch_id)
        return _sample_view(sample)

    def _close_batch_if_reviewed(self, batch_id: UUID) -> None:
        batch = self._imports.get(batch_id)
        counts = self._samples.counts([batch_id]).get(batch_id, SampleCounts())
        if (
            batch is not None
            and batch.status is ImportStatus.READY_FOR_REVIEW
            and counts.pending == 0
        ):
            batch.status = ImportStatus.COMPLETED
            self._imports.update(batch)

    def _batch(self, batch_id: UUID) -> PriceImportBatch:
        batch = self._imports.get(batch_id)
        if batch is None:
            raise ImportNotFound()
        return batch

    def _sample(self, sample_id: UUID) -> HistoricalPriceSample:
        sample = self._samples.get(sample_id)
        if sample is None:
            raise SampleNotFound()
        return sample

    @staticmethod
    def _view(batch: PriceImportBatch, counts: SampleCounts | None = None) -> ImportView:
        counts = counts or SampleCounts()
        return ImportView(
            id=batch.id,
            file_name=batch.file_name,
            chat_format=batch.chat_format,
            status=batch.status.value,
            failure_detail=batch.failure_detail,
            uploaded_at=batch.uploaded_at,
            uploaded_by_name=batch.uploaded_by_name,
            fragments=batch.fragments,
            pending=counts.pending,
            confirmed=counts.confirmed,
            discarded=counts.discarded,
        )

    def _log(
        self,
        action: AuditAction,
        actor: Actor | None,
        batch: PriceImportBatch,
        reason: str,
        result: OperationResult = OperationResult.SUCCESS,
    ) -> None:
        self._audit.log(
            AuditRecord(
                action=action,
                entity_type="PriceImportBatch",
                entity_id=str(batch.id),
                actor=actor,
                actor_type=None if actor else ActorType.SYSTEM,
                actor_label=None if actor else "importación de precios",
                new_values={
                    "file_name": batch.file_name,
                    "status": batch.status.value,
                    "fragments": batch.fragments,
                },
                reason=reason,
                result=result,
            )
        )

    def _log_sample(self, action: AuditAction, actor: Actor, sample: HistoricalPriceSample) -> None:
        self._audit.log(
            AuditRecord(
                action=action,
                entity_type="HistoricalPriceSample",
                entity_id=str(sample.id),
                actor=actor,
                new_values={
                    "status": sample.status.value,
                    "product": sample.product_code or None,
                    "quantity": sample.quantity,
                    "unit_price": str(sample.unit_price),
                    "observed_on": sample.observed_on.isoformat(),
                },
            )
        )


def _sample_view(sample: HistoricalPriceSample) -> SampleView:
    return SampleView(
        id=sample.id,
        batch_id=sample.batch_id,
        observed_on=sample.observed_on,
        extracted_product_text=sample.extracted_product_text,
        quantity=sample.quantity,
        unit_price=sample.unit_price,
        status=sample.status.value,
        product_id=sample.product_id,
        product_code=sample.product_code,
        product_name=sample.product_name,
        reviewed_by_name=sample.reviewed_by_name,
        reviewed_at=sample.reviewed_at,
    )
