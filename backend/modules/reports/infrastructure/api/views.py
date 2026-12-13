"""REST controllers of the Reports module, mounted at /api/reports/."""

from django.http import HttpResponse
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import serializers
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from modules.reports.infrastructure.dependencies import home_dashboard, weekly_reports
from modules.shared_kernel.infrastructure.api.actor import get_current_actor

TAG = ["reports"]


class TaskSerializer(serializers.Serializer):
    kind = serializers.CharField()
    id = serializers.UUIDField()
    reference = serializers.CharField()
    detail = serializers.CharField()
    since = serializers.DateField()


class BackupStatusSerializer(serializers.Serializer):
    latest_file_name = serializers.CharField(allow_null=True)
    latest_created_at = serializers.DateTimeField(allow_null=True)
    latest_integrity = serializers.CharField(allow_null=True)
    corrupted = serializers.IntegerField()


class WeekCardSerializer(serializers.Serializer):
    first_day = serializers.DateField()
    last_day = serializers.DateField()
    received = serializers.IntegerField()
    approved = serializers.IntegerField()
    rejected = serializers.IntegerField()
    pending = serializers.IntegerField()


class ActivitySerializer(serializers.Serializer):
    id = serializers.UUIDField()
    occurred_at = serializers.DateTimeField()
    actor_name = serializers.CharField()
    action_label = serializers.CharField()
    entity_label = serializers.CharField()
    reference = serializers.CharField()


class DashboardSerializer(serializers.Serializer):
    pending_quotations = serializers.IntegerField(allow_null=True)
    received_last_7_days = serializers.IntegerField(allow_null=True)
    approved_without_order = serializers.IntegerField(allow_null=True)
    pending_export = serializers.IntegerField(allow_null=True)
    to_reconcile = serializers.IntegerField(allow_null=True)
    overdue = serializers.IntegerField(allow_null=True)
    pending_price_samples = serializers.IntegerField(allow_null=True)
    backup = BackupStatusSerializer(allow_null=True)
    next_tasks = TaskSerializer(many=True)
    week = WeekCardSerializer(allow_null=True)
    activity = ActivitySerializer(many=True, allow_null=True)


class TopProductSerializer(serializers.Serializer):
    code = serializers.CharField()
    description = serializers.CharField()
    quotations = serializers.IntegerField()
    units = serializers.IntegerField()


class WeeklyReportSerializer(serializers.Serializer):
    first_day = serializers.DateField()
    last_day = serializers.DateField()
    received = serializers.IntegerField()
    approved = serializers.IntegerField()
    rejected = serializers.IntegerField()
    still_pending = serializers.IntegerField()
    approval_rate = serializers.FloatField(allow_null=True)
    approved_total = serializers.DecimalField(max_digits=18, decimal_places=0)
    average_response_business_days = serializers.FloatField(allow_null=True)
    work_orders_generated = serializers.IntegerField()
    work_orders_exported = serializers.IntegerField()
    work_orders_dispatched = serializers.IntegerField()
    dispatched_on_time = serializers.IntegerField()
    dispatched_late = serializers.IntegerField()
    work_orders_cancelled = serializers.IntegerField()
    top_products = TopProductSerializer(many=True)


class WeekQuerySerializer(serializers.Serializer):
    week = serializers.DateField(required=False, help_text="Any day of the week (default: today)")


class DashboardView(APIView):
    @extend_schema(
        tags=TAG,
        operation_id="reports_dashboard",
        summary="Home dashboard; each section is null when the role cannot see it",
        responses=DashboardSerializer,
    )
    def get(self, request: Request) -> Response:
        return Response(
            DashboardSerializer(home_dashboard().dashboard(get_current_actor(request))).data
        )


class WeeklyReportView(APIView):
    @extend_schema(
        tags=TAG,
        operation_id="reports_weekly",
        summary="Weekly report, Monday to Sunday (REPORT_VIEW)",
        parameters=[WeekQuerySerializer],
        responses=WeeklyReportSerializer,
    )
    def get(self, request: Request) -> Response:
        query = WeekQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        report = weekly_reports().weekly_report(
            get_current_actor(request), query.validated_data.get("week")
        )
        return Response(WeeklyReportSerializer(report).data)


class WeeklyReportPdfView(APIView):
    @extend_schema(
        tags=TAG,
        operation_id="reports_weekly_pdf",
        summary="Weekly report as PDF (REPORT_VIEW)",
        parameters=[WeekQuerySerializer],
        responses={
            (200, "application/pdf"): OpenApiResponse(OpenApiTypes.BINARY, description="PDF")
        },
    )
    def get(self, request: Request) -> HttpResponse:
        query = WeekQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        file = weekly_reports().weekly_report_pdf(
            get_current_actor(request), query.validated_data.get("week")
        )
        response = HttpResponse(file.content, content_type="application/pdf")
        response["Content-Disposition"] = f'attachment; filename="{file.file_name}"'
        return response
