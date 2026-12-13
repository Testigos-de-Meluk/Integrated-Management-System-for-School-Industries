"""Guided restore of a backup (FR-01-09, US 1.13, US 1.14; step 6b decisions).

    VERIFYING ──sandbox ok──▶ VERIFIED ──"RESTAURAR"──▶ CONFIRMED ──▶ COMPLETED
        │                        │                          │
        ▼                        ▼                          ▼
    VERIFICATION_FAILED      CANCELLED                    FAILED (production left intact)

* The backup is first loaded into a temporary, isolated database (the sandbox); production is
  never touched by the test.
* A successful test allows confirming for ``VERIFICATION_VALID_MINUTES``; later it must be
  verified again.
* Confirming requires typing ``CONFIRMATION_WORD`` and choosing whether to back up the current
  state first (checked by default in the screen).
* Only one restore can be in progress at a time.
"""

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import StrEnum
from uuid import UUID, uuid4

from modules.shared_kernel.domain.exceptions import ConflictError, ValidationError

VERIFICATION_VALID_MINUTES = 30
CONFIRMATION_WORD = "RESTAURAR"
VERIFIED_MESSAGE = "Verificación exitosa. El respaldo es íntegro y apto para restauración"
FAILED_MESSAGE = "Error en la verificación del respaldo. Restauración cancelada"


class RestoreStatus(StrEnum):
    VERIFYING = "VERIFYING"  # "Verificando"
    VERIFIED = "VERIFIED"  # "Verificación exitosa"
    VERIFICATION_FAILED = "VERIFICATION_FAILED"  # "Verificación fallida"
    CONFIRMED = "CONFIRMED"  # "Restaurando"
    COMPLETED = "COMPLETED"  # "Restaurada"
    FAILED = "FAILED"  # "Restauración fallida" (production intact)
    CANCELLED = "CANCELLED"  # "Cancelada"


ACTIVE_STATUSES = frozenset(
    {RestoreStatus.VERIFYING, RestoreStatus.VERIFIED, RestoreStatus.CONFIRMED}
)


class RestoreNotAllowed(ConflictError):
    code = "RESTORE_NOT_ALLOWED"


class VerificationExpired(ConflictError):
    default_message = (
        f"La verificación tiene más de {VERIFICATION_VALID_MINUTES} minutos. "
        "Vuelva a verificar el respaldo antes de restaurarlo."
    )
    code = "RESTORE_VERIFICATION_EXPIRED"


@dataclass(eq=False, slots=True)
class RestoreProcess:
    backup_id: UUID
    backup_file_name: str
    requested_by_id: UUID | None
    requested_by_name: str
    requested_by_role: str  # RoleType value, to act on their behalf in the background
    started_at: datetime
    status: RestoreStatus = RestoreStatus.VERIFYING
    verification_success: bool | None = None
    verification_message: str = ""
    verified_at: datetime | None = None
    confirmed_at: datetime | None = None
    finished_at: datetime | None = None
    with_safety_backup: bool | None = None
    safety_backup_file_name: str = ""
    failure_detail: str = ""
    id: UUID = field(default_factory=uuid4)

    @property
    def is_active(self) -> bool:
        return self.status in ACTIVE_STATUSES

    def verification_expires_at(self) -> datetime | None:
        if self.verified_at is None:
            return None
        return self.verified_at + timedelta(minutes=VERIFICATION_VALID_MINUTES)

    def record_verification(self, success: bool, detail: str, now: datetime) -> None:
        if self.status is not RestoreStatus.VERIFYING:
            raise RestoreNotAllowed("La verificación de este proceso ya terminó.")
        self.verification_success = success
        self.verified_at = now
        if success:
            self.status = RestoreStatus.VERIFIED
            self.verification_message = VERIFIED_MESSAGE
        else:
            self.status = RestoreStatus.VERIFICATION_FAILED
            self.verification_message = FAILED_MESSAGE
            self.failure_detail = detail
            self.finished_at = now

    def confirm(self, typed_word: str, with_safety_backup: bool, now: datetime) -> None:
        """US 1.14.2: only after a successful sandbox test that is still recent."""
        if self.status is not RestoreStatus.VERIFIED:
            raise RestoreNotAllowed(
                "Solo se puede confirmar un respaldo cuya verificación fue exitosa."
            )
        if (typed_word or "").strip() != CONFIRMATION_WORD:
            raise ValidationError.for_field(
                "confirmation", f"Escriba {CONFIRMATION_WORD} para confirmar la restauración."
            )
        if now > self.verification_expires_at():
            raise VerificationExpired()
        self.status = RestoreStatus.CONFIRMED
        self.with_safety_backup = with_safety_backup
        self.confirmed_at = now

    def cancel(self, now: datetime) -> None:
        """US 1.14.3: production stays intact. Possible until the restore is confirmed."""
        if self.status not in (RestoreStatus.VERIFYING, RestoreStatus.VERIFIED):
            raise RestoreNotAllowed("Este proceso de restauración ya no se puede cancelar.")
        self.status = RestoreStatus.CANCELLED
        self.finished_at = now

    def complete(self, now: datetime) -> None:
        self.status = RestoreStatus.COMPLETED
        self.finished_at = now

    def fail(self, detail: str, now: datetime) -> None:
        self.status = RestoreStatus.FAILED
        self.failure_detail = detail
        self.finished_at = now
