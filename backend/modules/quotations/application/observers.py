"""Observers that email the requester when their quotation is approved or rejected (NFR-05-01).

The events only carry the quotation's id, so they read it again. They run in the same transaction
as the decision, and the ``Notifier`` sends the email only after it commits.
"""

from uuid import UUID

from modules.quotations.domain.events import QuotationApproved, QuotationRejected
from modules.quotations.domain.exceptions import QuotationNotFound
from modules.quotations.domain.quotation import Quotation
from modules.quotations.ports.outbound.ports import (
    QuotationDocumentGenerator,
    QuotationRepository,
)
from modules.shared_kernel.domain.notifications import Attachment, EmailMessage
from modules.shared_kernel.ports.inbound.event_observer import EventObserver
from modules.shared_kernel.ports.outbound.notifier import Notifier


def _get_or_fail(repository: QuotationRepository, quotation_id: UUID) -> Quotation:
    quotation = repository.get(quotation_id)
    if quotation is None:  # never silently skip the email: the decision is rolled back
        raise QuotationNotFound()
    return quotation


class SendApprovedQuotation(EventObserver[QuotationApproved]):
    """US 2.27.3: the formal quotation, as a PDF."""

    def __init__(
        self,
        repository: QuotationRepository,
        documents: QuotationDocumentGenerator,
        notifier: Notifier,
    ) -> None:
        self._repository = repository
        self._documents = documents
        self._notifier = notifier

    def update(self, event: QuotationApproved) -> None:
        quotation = _get_or_fail(self._repository, event.quotation_id)
        pdf = self._documents.formal_pdf(quotation)
        self._notifier.send(
            EmailMessage(
                to=(quotation.requester.email,),
                subject=f"Industrias Escolares · Cotización {quotation.number} aprobada",
                body=_approved_body(quotation),
                attachments=(Attachment(f"{quotation.number}.pdf", pdf),),
            )
        )


class SendRejectionEmail(EventObserver[QuotationRejected]):
    """US 2.29.5: the reason of the rejection."""

    def __init__(self, repository: QuotationRepository, notifier: Notifier) -> None:
        self._repository = repository
        self._notifier = notifier

    def update(self, event: QuotationRejected) -> None:
        quotation = _get_or_fail(self._repository, event.quotation_id)
        self._notifier.send(
            EmailMessage(
                to=(quotation.requester.email,),
                subject=f"Industrias Escolares · Su solicitud de cotización {quotation.number}",
                body=_rejected_body(quotation),
            )
        )


def _approved_body(quotation: Quotation) -> str:
    dispatch = quotation.estimated_dispatch_date
    terms = (
        f"\nCondiciones comerciales:\n{quotation.commercial_terms}\n"
        if quotation.commercial_terms
        else ""
    )
    return f"""Hola, {quotation.requester.full_name}:

Su cotización {quotation.number} fue aprobada. Adjuntamos la cotización formal con los precios
definitivos, válida hasta el {quotation.valid_until:%d/%m/%Y}.

Fecha de despacho: {dispatch:%d/%m/%Y}
{terms}
Si tiene preguntas, responda a este correo.

Industrias Escolares
"""


def _rejected_body(quotation: Quotation) -> str:
    return f"""Hola, {quotation.requester.full_name}:

Revisamos su solicitud de cotización {quotation.number} y no es posible atenderla en esta
ocasión, por el siguiente motivo:

{quotation.rejection_reason}

Puede enviarnos una nueva solicitud cuando lo desee.

Industrias Escolares
"""
