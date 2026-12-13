"""REST controllers of the Backups module, mounted at /api/backups/ (BACKUP_MANAGE)."""

from uuid import UUID

from django.http import HttpResponse
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from modules.backups.infrastructure.dependencies import backup_inventory, backup_restore
from modules.backups.ports.inbound.backup_use_cases import BackupFilters
from modules.shared_kernel.domain.pagination import PageRequest
from modules.shared_kernel.infrastructure.api.actor import get_current_actor
from modules.shared_kernel.infrastructure.api.exceptions import error_response
from modules.shared_kernel.infrastructure.api.pagination import page_payload

from .serializers import (
    BackupPageSerializer,
    BackupQuerySerializer,
    BackupSerializer,
    ConfirmRestoreSerializer,
    RestoreSerializer,
    StartRestoreSerializer,
)

TAG = ["backups"]


class BackupsView(APIView):
    @extend_schema(
        tags=TAG,
        operation_id="backups_list",
        summary="Backup inventory with filters, newest first (FR-01-08, US 1.10, US 1.11)",
        parameters=[BackupQuerySerializer],
        responses=BackupPageSerializer,
    )
    def get(self, request: Request) -> Response:
        query = BackupQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        data = query.validated_data
        filters = BackupFilters(
            created_from=data.get("created_from"),
            created_to=data.get("created_to"),
            min_size_mb=data.get("min_size_mb"),
            max_size_mb=data.get("max_size_mb"),
            backup_type=data.get("backup_type"),
            integrity_status=data.get("integrity_status"),
        )
        page = backup_inventory().list_backups(
            get_current_actor(request),
            filters,
            PageRequest(page=data["page"], size=data["page_size"]),
        )
        return Response(page_payload(page, BackupSerializer))

    @extend_schema(
        tags=TAG,
        operation_id="backups_create",
        summary='"Respaldar ahora": runs a backup at once (US 1.24)',
        request=None,
        responses={201: BackupSerializer},
    )
    def post(self, request: Request) -> Response:
        result = backup_inventory().backup_now(get_current_actor(request))
        if result.error is not None:
            return error_response(result.error)  # not raised: the failure's audit must be kept
        return Response(BackupSerializer(result.backup).data, status=status.HTTP_201_CREATED)


class BackupVerifyView(APIView):
    @extend_schema(
        tags=TAG,
        operation_id="backups_verify",
        summary="Recomputes the SHA-256 of a backup and updates its integrity status",
        request=None,
        responses=BackupSerializer,
    )
    def post(self, request: Request, backup_id: UUID) -> Response:
        backup = backup_inventory().verify(get_current_actor(request), backup_id)
        return Response(BackupSerializer(backup).data)


class BackupFileView(APIView):
    @extend_schema(
        tags=TAG,
        operation_id="backups_download",
        summary="Downloads the encrypted file as stored, after verifying it (US 1.12)",
        responses={
            (200, "application/octet-stream"): OpenApiResponse(
                OpenApiTypes.BINARY, description="Respaldo cifrado"
            )
        },
    )
    def get(self, request: Request, backup_id: UUID) -> HttpResponse:
        result = backup_inventory().download(get_current_actor(request), backup_id)
        if result.error is not None:
            return error_response(result.error)  # not raised: "Corrupto" must be kept
        response = HttpResponse(result.content.content, content_type="application/octet-stream")
        response["Content-Disposition"] = f'attachment; filename="{result.content.file_name}"'
        return response


class RestoresView(APIView):
    @extend_schema(
        tags=TAG,
        operation_id="restores_list",
        summary="Latest restore processes, newest first (the screen polls the active one)",
        responses=RestoreSerializer(many=True),
    )
    def get(self, request: Request) -> Response:
        processes = backup_restore().recent(get_current_actor(request))
        return Response(RestoreSerializer(processes, many=True).data)

    @extend_schema(
        tags=TAG,
        operation_id="restores_start",
        summary="Starts restoring a backup: first the isolated test (FR-01-09, US 1.13)",
        request=StartRestoreSerializer,
        responses={201: RestoreSerializer},
    )
    def post(self, request: Request) -> Response:
        body = StartRestoreSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        process = backup_restore().start(
            get_current_actor(request), body.validated_data["backup_id"]
        )
        return Response(RestoreSerializer(process).data, status=status.HTTP_201_CREATED)


class RestoreDetailView(APIView):
    @extend_schema(
        tags=TAG,
        operation_id="restores_get",
        summary="One restore process",
        responses=RestoreSerializer,
    )
    def get(self, request: Request, process_id: UUID) -> Response:
        process = backup_restore().get(get_current_actor(request), process_id)
        return Response(RestoreSerializer(process).data)


class RestoreConfirmView(APIView):
    @extend_schema(
        tags=TAG,
        operation_id="restores_confirm",
        summary='Restores the verified backup: type "RESTAURAR" (US 1.14.2)',
        request=ConfirmRestoreSerializer,
        responses=RestoreSerializer,
    )
    def post(self, request: Request, process_id: UUID) -> Response:
        body = ConfirmRestoreSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        process = backup_restore().confirm(
            get_current_actor(request),
            process_id,
            body.validated_data["confirmation"],
            body.validated_data["with_safety_backup"],
        )
        return Response(RestoreSerializer(process).data)


class RestoreCancelView(APIView):
    @extend_schema(
        tags=TAG,
        operation_id="restores_cancel",
        summary="Cancels the restore; production stays intact (US 1.14.3)",
        request=None,
        responses=RestoreSerializer,
    )
    def post(self, request: Request, process_id: UUID) -> Response:
        process = backup_restore().cancel(get_current_actor(request), process_id)
        return Response(RestoreSerializer(process).data)
