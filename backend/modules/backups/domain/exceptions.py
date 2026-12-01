from modules.shared_kernel.domain.exceptions import ConflictError, NotFoundError


class BackupNotFound(NotFoundError):
    default_message = "El respaldo no existe."


class BackupInProgress(ConflictError):
    default_message = "Ya hay un respaldo en ejecución. Espere a que termine e inténtelo de nuevo."
    code = "BACKUP_IN_PROGRESS"


class BackupCorrupted(ConflictError):
    default_message = (
        "El respaldo está corrupto: su firma SHA-256 no coincide con la registrada. "
        "No se puede descargar ni restaurar."
    )
    code = "BACKUP_CORRUPTED"


class BackupFailed(ConflictError):
    """Returned (not raised) by the manual backup so its audit entry is kept."""

    code = "BACKUP_FAILED"

    def __init__(self, detail: str) -> None:
        super().__init__(f"No fue posible generar el respaldo: {detail}")
