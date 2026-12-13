"""REST controllers of the Price History module, mounted at /api/price-history/
(``PRICE_HISTORY_IMPORT``: Administrador and Superadministrador)."""

from uuid import UUID

from drf_spectacular.utils import extend_schema
from rest_framework import serializers, status
from rest_framework.parsers import MultiPartParser
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from modules.price_history.infrastructure.dependencies import price_history_import
from modules.price_history.ports.inbound.price_history_use_cases import (
    DATE_ORDERS,
    IMPORT_STATUSES,
    SAMPLE_STATUSES,
    ReviewCommand,
    UploadCommand,
)
from modules.shared_kernel.domain.pagination import PageRequest
from modules.shared_kernel.infrastructure.api.actor import get_current_actor
from modules.shared_kernel.infrastructure.api.pagination import (
    PageQuerySerializer,
    page_payload,
    page_serializer,
)

TAG = ["price-history"]


class ImportSerializer(serializers.Serializer):
    id = serializers.UUIDField(read_only=True)
    file_name = serializers.CharField(read_only=True)
    chat_format = serializers.CharField(read_only=True)
    status = serializers.ChoiceField(choices=IMPORT_STATUSES, read_only=True)
    failure_detail = serializers.CharField(read_only=True)
    uploaded_at = serializers.DateTimeField(read_only=True)
    uploaded_by_name = serializers.CharField(read_only=True)
    fragments = serializers.IntegerField(read_only=True)
    pending = serializers.IntegerField(read_only=True)
    confirmed = serializers.IntegerField(read_only=True)
    discarded = serializers.IntegerField(read_only=True)


class SampleSerializer(serializers.Serializer):
    id = serializers.UUIDField(read_only=True)
    batch_id = serializers.UUIDField(read_only=True)
    observed_on = serializers.DateField(read_only=True)
    extracted_product_text = serializers.CharField(read_only=True)
    quantity = serializers.IntegerField(read_only=True)
    unit_price = serializers.DecimalField(max_digits=12, decimal_places=0, read_only=True)
    status = serializers.ChoiceField(choices=SAMPLE_STATUSES, read_only=True)
    product_id = serializers.UUIDField(read_only=True, allow_null=True)
    product_code = serializers.CharField(read_only=True)
    product_name = serializers.CharField(read_only=True)
    reviewed_by_name = serializers.CharField(read_only=True)
    reviewed_at = serializers.DateTimeField(read_only=True, allow_null=True)


ImportPageSerializer = page_serializer("PriceImportPage", ImportSerializer)
SamplePageSerializer = page_serializer("PriceSamplePage", SampleSerializer)


class UploadSerializer(serializers.Serializer):
    file = serializers.FileField()
    date_order = serializers.ChoiceField(choices=DATE_ORDERS, required=False, allow_blank=True)


class SampleQuerySerializer(PageQuerySerializer):
    status = serializers.ChoiceField(choices=SAMPLE_STATUSES, required=False, allow_blank=True)


class ReviewSerializer(serializers.Serializer):
    product_id = serializers.UUIDField(required=False, allow_null=True)
    quantity = serializers.IntegerField()
    unit_price = serializers.DecimalField(max_digits=12, decimal_places=0)


def _review(request: Request) -> ReviewCommand:
    body = ReviewSerializer(data=request.data)
    body.is_valid(raise_exception=True)
    data = body.validated_data
    return ReviewCommand(data.get("product_id"), data["quantity"], data["unit_price"])


class ImportsView(APIView):
    parser_classes = [MultiPartParser]

    @extend_schema(
        tags=TAG,
        operation_id="price_imports_list",
        summary="WhatsApp imports, newest first",
        parameters=[PageQuerySerializer],
        responses=ImportPageSerializer,
    )
    def get(self, request: Request) -> Response:
        query = PageQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        page = price_history_import().list_imports(
            get_current_actor(request),
            PageRequest(page=query.validated_data["page"], size=query.validated_data["page_size"]),
        )
        return Response(page_payload(page, ImportSerializer))

    @extend_schema(
        tags=TAG,
        operation_id="price_imports_upload",
        summary="Uploads an exported WhatsApp chat (.txt, .md or .zip; US 2.42)",
        request={"multipart/form-data": UploadSerializer},
        responses={201: ImportSerializer},
    )
    def post(self, request: Request) -> Response:
        body = UploadSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        upload = body.validated_data["file"]
        view = price_history_import().upload(
            get_current_actor(request),
            UploadCommand(
                upload.name, upload.read(), body.validated_data.get("date_order") or None
            ),
        )
        return Response(ImportSerializer(view).data, status=status.HTTP_201_CREATED)


class ImportDetailView(APIView):
    @extend_schema(
        tags=TAG, operation_id="price_imports_get", summary="One import", responses=ImportSerializer
    )
    def get(self, request: Request, batch_id: UUID) -> Response:
        view = price_history_import().get_import(get_current_actor(request), batch_id)
        return Response(ImportSerializer(view).data)


class ImportSamplesView(APIView):
    @extend_schema(
        tags=TAG,
        operation_id="price_imports_samples",
        summary="Samples of an import, oldest message first (US 2.43)",
        parameters=[SampleQuerySerializer],
        responses=SamplePageSerializer,
    )
    def get(self, request: Request, batch_id: UUID) -> Response:
        query = SampleQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        data = query.validated_data
        page = price_history_import().list_samples(
            get_current_actor(request),
            batch_id,
            data.get("status") or None,
            PageRequest(page=data["page"], size=data["page_size"]),
        )
        return Response(page_payload(page, SampleSerializer))


class SampleView(APIView):
    @extend_schema(
        tags=TAG,
        operation_id="price_samples_update",
        summary="Corrects a pending sample (product, quantity, unit price)",
        request=ReviewSerializer,
        responses=SampleSerializer,
    )
    def patch(self, request: Request, sample_id: UUID) -> Response:
        view = price_history_import().save_sample(
            get_current_actor(request), sample_id, _review(request)
        )
        return Response(SampleSerializer(view).data)


class SampleConfirmView(APIView):
    @extend_schema(
        tags=TAG,
        operation_id="price_samples_confirm",
        summary="Confirms a sample matched to a catalog product (US 2.43.2)",
        request=ReviewSerializer,
        responses=SampleSerializer,
    )
    def post(self, request: Request, sample_id: UUID) -> Response:
        view = price_history_import().confirm_sample(
            get_current_actor(request), sample_id, _review(request)
        )
        return Response(SampleSerializer(view).data)


class SampleDiscardView(APIView):
    @extend_schema(
        tags=TAG,
        operation_id="price_samples_discard",
        summary="Discards a sample (kept as Descartada)",
        request=None,
        responses=SampleSerializer,
    )
    def post(self, request: Request, sample_id: UUID) -> Response:
        view = price_history_import().discard_sample(get_current_actor(request), sample_id)
        return Response(SampleSerializer(view).data)
