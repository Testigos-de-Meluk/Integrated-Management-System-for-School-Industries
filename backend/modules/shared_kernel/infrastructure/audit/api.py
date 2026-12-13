"""REST controllers of the activity log ("Bitácora de actividad"), mounted at /api/audit-log/.

Read-only: there is no endpoint to change or delete an entry (NFR-08-01). ``AUDIT_LOG_VIEW``.
"""

from functools import lru_cache
from uuid import UUID

from django.http import HttpResponse
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import serializers
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from modules.shared_kernel.application.audit_log_service import AuditLogService
from modules.shared_kernel.domain.pagination import PageRequest
from modules.shared_kernel.infrastructure.api.actor import get_current_actor
from modules.shared_kernel.infrastructure.api.pagination import (
    PageQuerySerializer,
    page_payload,
    page_serializer,
)
from modules.shared_kernel.ports.inbound.audit_log import AuditFilters, AuditLog

from .database_audit_logger import DatabaseAuditLogger
from .reader import AccountNames, DjangoAuditReader, XlsxAuditSpreadsheet

TAG = ["audit-log"]


@lru_cache(maxsize=1)
def audit_log() -> AuditLog:
    # Lazy: the user accounts module imports the shared kernel at load time.
    from modules.user_accounts.infrastructure.dependencies import account_names

    return AuditLogService(
        DjangoAuditReader(),
        AccountNames(account_names()),  # inbound port of the user accounts module
        XlsxAuditSpreadsheet(),
        DatabaseAuditLogger(),
    )


XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


class EntrySerializer(serializers.Serializer):
    id = serializers.UUIDField(read_only=True)
    occurred_at = serializers.DateTimeField(read_only=True)
    actor_type = serializers.CharField(read_only=True)
    actor_type_label = serializers.CharField(read_only=True)
    user_id = serializers.UUIDField(read_only=True, allow_null=True)
    actor_name = serializers.CharField(read_only=True)
    targeted_account = serializers.BooleanField(read_only=True)
    action = serializers.CharField(read_only=True)
    action_label = serializers.CharField(read_only=True)
    entity_type = serializers.CharField(read_only=True)
    entity_label = serializers.CharField(read_only=True)
    entity_id = serializers.CharField(read_only=True)
    reference = serializers.CharField(read_only=True)
    reason = serializers.CharField(read_only=True)
    result = serializers.CharField(read_only=True)
    result_label = serializers.CharField(read_only=True)


class DetailSerializer(serializers.Serializer):
    entry = EntrySerializer(read_only=True)
    source_ip = serializers.CharField(read_only=True, allow_null=True)
    actor_label = serializers.CharField(read_only=True)
    old_values = serializers.JSONField(read_only=True, allow_null=True)
    new_values = serializers.JSONField(read_only=True, allow_null=True)


class OptionSerializer(serializers.Serializer):
    value = serializers.CharField(read_only=True)
    label = serializers.CharField(read_only=True)


class OptionsSerializer(serializers.Serializer):
    actions = OptionSerializer(many=True, read_only=True)
    entity_types = OptionSerializer(many=True, read_only=True)
    users = OptionSerializer(many=True, read_only=True)


EntryPageSerializer = page_serializer("AuditEntryPage", EntrySerializer)


class FilterSerializer(serializers.Serializer):
    occurred_from = serializers.DateField(required=False)
    occurred_to = serializers.DateField(required=False)
    user_id = serializers.UUIDField(required=False)
    action = serializers.CharField(required=False, allow_blank=True, max_length=20)
    entity_type = serializers.CharField(required=False, allow_blank=True, max_length=60)
    result = serializers.CharField(required=False, allow_blank=True, max_length=10)
    text = serializers.CharField(required=False, allow_blank=True, max_length=100)


class QuerySerializer(PageQuerySerializer, FilterSerializer):
    pass


def _filters(data: dict) -> AuditFilters:
    return AuditFilters(
        occurred_from=data.get("occurred_from"),
        occurred_to=data.get("occurred_to"),
        user_id=data.get("user_id"),
        action=data.get("action") or None,
        entity_type=data.get("entity_type") or None,
        result=data.get("result") or None,
        text=data.get("text") or None,
    )


class AuditEntriesView(APIView):
    @extend_schema(
        tags=TAG,
        operation_id="audit_log_list",
        summary="Activity log with filters, newest first (NFR-08-01)",
        parameters=[QuerySerializer],
        responses=EntryPageSerializer,
    )
    def get(self, request: Request) -> Response:
        query = QuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        data = query.validated_data
        page = audit_log().search(
            get_current_actor(request),
            _filters(data),
            PageRequest(page=data["page"], size=data["page_size"]),
        )
        return Response(page_payload(page, EntrySerializer))


class AuditEntryView(APIView):
    @extend_schema(
        tags=TAG,
        operation_id="audit_log_get",
        summary="One entry with previous and new values",
        responses=DetailSerializer,
    )
    def get(self, request: Request, entry_id: UUID) -> Response:
        detail = audit_log().detail(get_current_actor(request), entry_id)
        return Response(DetailSerializer(detail).data)


class AuditOptionsView(APIView):
    @extend_schema(
        tags=TAG,
        operation_id="audit_log_options",
        summary="Values for the filters (actions, entities, users that appear in the log)",
        responses=OptionsSerializer,
    )
    def get(self, request: Request) -> Response:
        return Response(
            OptionsSerializer(audit_log().filter_options(get_current_actor(request))).data
        )


class AuditExportView(APIView):
    @extend_schema(
        tags=TAG,
        operation_id="audit_log_export",
        summary="Excel of the filtered entries (max 5000); the export itself is audited",
        parameters=[FilterSerializer],
        responses={(200, XLSX): OpenApiResponse(OpenApiTypes.BINARY, description="Archivo .xlsx")},
    )
    def get(self, request: Request) -> HttpResponse:
        query = FilterSerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        export = audit_log().export(get_current_actor(request), _filters(query.validated_data))
        response = HttpResponse(export.content, content_type=export.content_type)
        response["Content-Disposition"] = f'attachment; filename="{export.file_name}"'
        response["X-Export-Rows"] = str(export.rows)
        response["X-Export-Truncated"] = "true" if export.truncated else "false"
        return response
