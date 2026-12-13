"""Django ORM models of the Backups module.

They are persistence details: repositories in ``persistence/`` map them to and from domain
entities, so they never leave the infrastructure layer. Users are referenced by plain UUIDs.
"""

import uuid

from django.db import models


class BackupFileModel(models.Model):
    """BACKUP_FILE of the data model (step 6a)."""

    class Kind(models.TextChoices):
        FULL = "FULL", "Completo"
        DIFFERENTIAL = "DIFFERENTIAL", "Diferencial"

    class Type(models.TextChoices):
        DAILY = "DAILY", "Diario"
        WEEKLY = "WEEKLY", "Semanal"
        MONTHLY = "MONTHLY", "Mensual"

    class Integrity(models.TextChoices):
        VALID = "VALID", "Íntegro"
        CORRUPTED = "CORRUPTED", "Corrupto"
        NOT_VERIFIED = "NOT_VERIFIED", "Sin verificar"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    file_name = models.CharField(max_length=100, unique=True)
    created_at = models.DateTimeField()
    size_bytes = models.BigIntegerField()
    backup_type = models.CharField(max_length=10, choices=Type.choices, default=Type.DAILY)
    kind = models.CharField(max_length=15, choices=Kind.choices)
    # The full backup a differential depends on. PROTECT: retention never deletes a needed base.
    base_backup = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.PROTECT, related_name="differentials"
    )
    sha256_hash = models.CharField(max_length=64)
    integrity_status = models.CharField(
        max_length=15, choices=Integrity.choices, default=Integrity.NOT_VERIFIED
    )
    storage_path = models.CharField(max_length=255)
    encrypted = models.BooleanField(default=True)  # always AES-256-GCM
    last_verified_at = models.DateTimeField(null=True, blank=True)
    created_by_id = models.UUIDField(null=True, blank=True)  # None: the scheduled backup
    created_by_name = models.CharField(max_length=150, blank=True, default="")

    class Meta:
        db_table = "backup_file"
        indexes = [
            models.Index(fields=["-created_at"], name="backup_created_idx"),
            models.Index(fields=["kind", "-created_at"], name="backup_kind_created_idx"),
        ]

    def __str__(self) -> str:
        return self.file_name


class RestoreProcessModel(models.Model):
    """RESTORE_PROCESS of the data model (step 6b). Kept across restores, like the inventory."""

    class Status(models.TextChoices):
        VERIFYING = "VERIFYING", "Verificando"
        VERIFIED = "VERIFIED", "Verificación exitosa"
        VERIFICATION_FAILED = "VERIFICATION_FAILED", "Verificación fallida"
        CONFIRMED = "CONFIRMED", "Restaurando"
        COMPLETED = "COMPLETED", "Restaurada"
        FAILED = "FAILED", "Restauración fallida"
        CANCELLED = "CANCELLED", "Cancelada"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    # Plain UUID + name snapshot: the backup may be purged later, the history stays.
    backup_id = models.UUIDField()
    backup_file_name = models.CharField(max_length=100)
    requested_by_id = models.UUIDField(null=True, blank=True)
    requested_by_name = models.CharField(max_length=150, blank=True, default="")
    requested_by_role = models.CharField(max_length=10)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.VERIFYING)
    verification_success = models.BooleanField(null=True, blank=True)
    verification_message = models.CharField(max_length=200, blank=True, default="")
    failure_detail = models.TextField(blank=True, default="")
    started_at = models.DateTimeField()
    verified_at = models.DateTimeField(null=True, blank=True)
    confirmed_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    with_safety_backup = models.BooleanField(null=True, blank=True)
    safety_backup_file_name = models.CharField(max_length=100, blank=True, default="")

    class Meta:
        db_table = "restore_process"
        indexes = [models.Index(fields=["-started_at"], name="restore_started_idx")]

    def __str__(self) -> str:
        return f"{self.backup_file_name} ({self.status})"
