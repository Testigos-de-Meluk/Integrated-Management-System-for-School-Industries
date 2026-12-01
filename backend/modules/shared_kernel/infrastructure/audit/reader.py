"""Read side of the audit log (the "Bitácora de actividad" screen) and its Excel writer."""

from io import BytesIO
from uuid import UUID

from django.db.models import Q, TextField
from django.db.models.functions import Cast
from openpyxl import Workbook
from openpyxl.styles import Font

from modules.shared_kernel.domain.pagination import Page, PageRequest
from modules.shared_kernel.infrastructure.models import AuditEntryModel
from modules.shared_kernel.infrastructure.spreadsheets import append_row
from modules.shared_kernel.ports.outbound.audit_reader import (
    ActorNames,
    AuditQuery,
    AuditReader,
    AuditSpreadsheet,
    StoredAuditEntry,
)


def _stored(model: AuditEntryModel) -> StoredAuditEntry:
    return StoredAuditEntry(
        id=model.id,
        occurred_at=model.occurred_at,
        actor_type=model.actor_type,
        user_id=model.user_id,
        actor_label=model.actor_label,
        source_ip=model.source_ip,
        action=model.action,
        entity_type=model.entity_type,
        entity_id=model.entity_id,
        old_values=model.old_values,
        new_values=model.new_values,
        reason=model.reason,
        result=model.result,
    )


class DjangoAuditReader(AuditReader):
    @staticmethod
    def _queryset(query: AuditQuery):
        queryset = AuditEntryModel.objects.all()
        if query.occurred_from:
            queryset = queryset.filter(occurred_at__gte=query.occurred_from)
        if query.occurred_to:
            queryset = queryset.filter(occurred_at__lt=query.occurred_to)
        if query.user_id:
            queryset = queryset.filter(user_id=query.user_id)
        if query.action:
            queryset = queryset.filter(action=query.action)
        if query.entity_type:
            queryset = queryset.filter(entity_type=query.entity_type)
        if query.result:
            queryset = queryset.filter(result=query.result)
        if query.text:
            queryset = queryset.annotate(
                new_text=Cast("new_values", TextField()), old_text=Cast("old_values", TextField())
            ).filter(
                Q(entity_id__icontains=query.text)
                | Q(reason__icontains=query.text)
                | Q(actor_label__icontains=query.text)
                | Q(new_text__icontains=query.text)
                | Q(old_text__icontains=query.text)
            )
        return queryset.order_by("-occurred_at", "-id")

    def search(self, query: AuditQuery, page_request: PageRequest) -> Page[StoredAuditEntry]:
        queryset = self._queryset(query)
        total = queryset.count()
        start = page_request.offset
        return Page(
            [_stored(m) for m in queryset[start : start + page_request.size]], total, page_request
        )

    def first(self, query: AuditQuery, limit: int) -> list[StoredAuditEntry]:
        return [_stored(m) for m in self._queryset(query)[:limit]]

    def count(self, query: AuditQuery) -> int:
        return self._queryset(query).count()

    def get(self, entry_id: UUID) -> StoredAuditEntry | None:
        model = AuditEntryModel.objects.filter(pk=entry_id).first()
        return _stored(model) if model else None

    def distinct_values(self) -> tuple[list[str], list[str], list[UUID]]:
        entries = AuditEntryModel.objects.order_by()
        return (
            list(entries.values_list("action", flat=True).distinct()),
            list(entries.values_list("entity_type", flat=True).distinct()),
            list(entries.exclude(user_id=None).values_list("user_id", flat=True).distinct()),
        )


class XlsxAuditSpreadsheet(AuditSpreadsheet):
    content_type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    extension = "xlsx"

    def build(self, header: list[str], rows: list[list]) -> bytes:
        workbook = Workbook()
        sheet = workbook.active
        sheet.title = "Bitácora"
        append_row(sheet, header)
        for cell in sheet[1]:
            cell.font = Font(bold=True)
        for row in rows:
            append_row(sheet, row)
        for column in sheet.iter_cols(min_row=2, max_row=sheet.max_row, min_col=1, max_col=1):
            for cell in column:
                cell.number_format = "yyyy-mm-dd hh:mm:ss"
        for letter, width in zip(
            "ABCDEFGHIJKL", (20, 12, 30, 24, 24, 30, 38, 40, 10, 16, 60, 60), strict=True
        ):
            sheet.column_dimensions[letter].width = width
        sheet.freeze_panes = "A2"
        buffer = BytesIO()
        workbook.save(buffer)
        return buffer.getvalue()


class AccountNames(ActorNames):
    """Asks the user accounts module through its inbound port."""

    def __init__(self, directory) -> None:
        self._directory = directory

    def names_of(self, user_ids: set[UUID]) -> dict[UUID, str]:
        return self._directory.names_of(user_ids) if user_ids else {}
