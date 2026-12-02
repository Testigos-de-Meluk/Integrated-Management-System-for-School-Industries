from django.apps import AppConfig


class QuotationsConfig(AppConfig):
    name = "modules.quotations.infrastructure"
    label = "quotations"
    verbose_name = "Quotations"

    def ready(self) -> None:
        """Subscribes its own email observers (Observer pattern, NFR-05-01)."""
        from modules.quotations.domain.events import QuotationApproved, QuotationRejected
        from modules.shared_kernel.infrastructure.events.event_manager import EventManager

        from .dependencies import send_approved_quotation, send_rejection_email

        events = EventManager.get_instance()
        events.subscribe(QuotationApproved, send_approved_quotation())
        events.subscribe(QuotationRejected, send_rejection_email())
