"""DTOs of the Backups API: shape and types only."""

from rest_framework import serializers

from modules.backups.ports.inbound.backup_use_cases import (
    BACKUP_KINDS,
    BACKUP_TYPES,
    INTEGRITY_STATUSES,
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
