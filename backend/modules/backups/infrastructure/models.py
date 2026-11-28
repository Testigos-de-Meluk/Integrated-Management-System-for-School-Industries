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
