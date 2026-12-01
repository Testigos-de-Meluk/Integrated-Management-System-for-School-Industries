from django.apps import AppConfig


class QuotationsConfig(AppConfig):
    name = "modules.quotations.infrastructure"
    label = "quotations"
    verbose_name = "Quotations"

    def ready(self) -> None:
        """Subscribes to its own approval event (Observer pattern, NFR-05-01; US 2.27.3).

        The bus runs the handler inside the request's transaction, so the email is sent in the
        same commit as the approval.
        """
        from modules.quotations.domain.events import QuotationApproved
        from modules.shared_kernel.infrastructure.events.in_process_event_bus import event_bus

        from .dependencies import quotation_review

        event_bus.subscribe(
            QuotationApproved,
            lambda event: quotation_review().notify_approval(event.quotation_id),
        )
