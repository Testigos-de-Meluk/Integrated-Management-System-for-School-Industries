"""Observer that alerts the Administradores when the scheduled backup fails (NFR-05-01)."""

from modules.backups.domain.backup import local
from modules.backups.domain.events import ScheduledBackupFailed
from modules.backups.ports.outbound.ports import AlertRecipients
from modules.shared_kernel.domain.notifications import EmailMessage
from modules.shared_kernel.ports.inbound.event_observer import EventObserver
from modules.shared_kernel.ports.outbound.notifier import Notifier


def email_administrators(
    recipients: AlertRecipients, notifier: Notifier, subject: str, body: str
) -> None:
    to = tuple(recipients.administrator_emails())
    if to:
        notifier.send(EmailMessage(to=to, subject=subject, body=body))


class AlertAdministrators(EventObserver[ScheduledBackupFailed]):
    def __init__(self, recipients: AlertRecipients, notifier: Notifier) -> None:
        self._recipients = recipients
        self._notifier = notifier

    def update(self, event: ScheduledBackupFailed) -> None:
        day = f"{local(event.slot):%d/%m/%Y}"
        email_administrators(
            self._recipients,
            self._notifier,
            f"Fallo en la ejecución del respaldo automático del {day}",
            f"Fallo en la ejecución del respaldo automático del {day}.\n\n"
            "El respaldo no aparece en el inventario. Revise el sistema y, cuando esté "
            "disponible, genere uno con «Respaldar ahora» en el módulo de Respaldos.",
        )
