from django.apps import AppConfig


class BackupsConfig(AppConfig):
    name = "modules.backups.infrastructure"
    label = "backups"
    verbose_name = "Backups"

    def ready(self) -> None:
        """Subscribes its own alert (Observer pattern, NFR-05-01). Celery runs this too: the
        scheduled backup notifies its failure from the worker."""
        from modules.backups.domain.events import ScheduledBackupFailed
        from modules.shared_kernel.infrastructure.events.event_manager import EventManager

        from .dependencies import alert_administrators

        EventManager.get_instance().subscribe(ScheduledBackupFailed, alert_administrators())
