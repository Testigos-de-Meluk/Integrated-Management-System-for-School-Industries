"""DTOs of the Backups API: shape and types only."""

from rest_framework import serializers

from modules.backups.ports.inbound.backup_use_cases import (
    BACKUP_KINDS,
    BACKUP_TYPES,
    INTEGRITY_STATUSES,
    RESTORE_STATUSES,
)
from modules.shared_kernel.infrastructure.api.pagination import PageQuerySerializer, page_serializer


class BackupSerializer(serializers.Serializer):
    id = serializers.UUIDField(read_only=True)
    file_name = serializers.CharField(read_only=True)
    created_at = serializers.DateTimeField(read_only=True)
    size_mb = serializers.FloatField(read_only=True)
    backup_type = serializers.ChoiceField(choices=BACKUP_TYPES, read_only=True)
    kind = serializers.ChoiceField(choices=BACKUP_KINDS, read_only=True)
    base_file_name = serializers.CharField(read_only=True, allow_null=True)
    integrity_status = serializers.ChoiceField(choices=INTEGRITY_STATUSES, read_only=True)
    last_verified_at = serializers.DateTimeField(read_only=True, allow_null=True)
    created_by_name = serializers.CharField(read_only=True)


BackupPageSerializer = page_serializer("BackupPage", BackupSerializer)


class BackupQuerySerializer(PageQuerySerializer):
    created_from = serializers.DateField(required=False)
    created_to = serializers.DateField(required=False)
    min_size_mb = serializers.FloatField(required=False, min_value=0)
    max_size_mb = serializers.FloatField(required=False, min_value=0)
    backup_type = serializers.ChoiceField(choices=BACKUP_TYPES, required=False)
    integrity_status = serializers.ChoiceField(choices=INTEGRITY_STATUSES, required=False)


class RestoreSerializer(serializers.Serializer):
    id = serializers.UUIDField(read_only=True)
    backup_id = serializers.UUIDField(read_only=True)
    backup_file_name = serializers.CharField(read_only=True)
    status = serializers.ChoiceField(choices=RESTORE_STATUSES, read_only=True)
    verification_message = serializers.CharField(read_only=True)
    failure_detail = serializers.CharField(read_only=True)
    requested_by_name = serializers.CharField(read_only=True)
    started_at = serializers.DateTimeField(read_only=True)
    verified_at = serializers.DateTimeField(read_only=True, allow_null=True)
    verification_expires_at = serializers.DateTimeField(read_only=True, allow_null=True)
    finished_at = serializers.DateTimeField(read_only=True, allow_null=True)
    with_safety_backup = serializers.BooleanField(read_only=True, allow_null=True)
    safety_backup_file_name = serializers.CharField(read_only=True)
    can_confirm = serializers.BooleanField(read_only=True)
    can_cancel = serializers.BooleanField(read_only=True)


class StartRestoreSerializer(serializers.Serializer):
    backup_id = serializers.UUIDField()


class ConfirmRestoreSerializer(serializers.Serializer):
    confirmation = serializers.CharField(allow_blank=True, max_length=50)
    with_safety_backup = serializers.BooleanField(default=True)
