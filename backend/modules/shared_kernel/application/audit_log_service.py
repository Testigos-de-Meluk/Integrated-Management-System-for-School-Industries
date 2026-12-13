"""Activity log use cases (implements ``AuditLog``): read-only search, detail and Excel export."""

import json
from collections.abc import Callable
from datetime import UTC, datetime, time, timedelta
from uuid import UUID

from modules.shared_kernel.domain.audit import AuditAction, AuditRecord
from modules.shared_kernel.domain.audit_labels import (
    ACTION_LABELS,
    ACTOR_TYPE_LABELS,
    RESULT_LABELS,
    TARGETED_ACCOUNT_ACTIONS,
    action_label,
    entity_label,
    reference_of,
    session_close_reason,
    system_actor_label,
)
from modules.shared_kernel.domain.document_numbers import BUSINESS_TIMEZONE
from modules.shared_kernel.domain.exceptions import NotFoundError, ValidationError
from modules.shared_kernel.domain.pagination import Page, PageRequest
from modules.shared_kernel.domain.security import Actor, Permission
from modules.shared_kernel.ports.inbound.audit_log import (
    MAX_EXPORT_ROWS,
    AuditEntryDetail,
    AuditEntryView,
    AuditExport,
    AuditFilterOptions,
    AuditFilters,
    AuditLog,
    Option,
)
from modules.shared_kernel.ports.outbound.audit_logger import AuditLogger
from modules.shared_kernel.ports.outbound.audit_reader import (
    ActorNames,
    AuditQuery,
    AuditReader,
    AuditSpreadsheet,
    StoredAuditEntry,
)

DEFAULT_DAYS = 7
EXPORT_HEADER = [
    "Fecha y hora (Bogotá)",
    "Tipo de actor",
    "Actor",
    "Acción",
    "Entidad",
    "Referencia",
    "Id de la entidad",
    "Motivo",
    "Resultado",
    "IP de origen",
    "Valores anteriores",
    "Valores nuevos",
]


class AuditEntryNotFound(NotFoundError):
    default_message = "El registro de la bitácora no existe."


def default_filters(today) -> AuditFilters:
    """The screen opens on the last 7 days."""
    return AuditFilters(occurred_from=today - timedelta(days=DEFAULT_DAYS - 1), occurred_to=today)


class AuditLogService(AuditLog):
    def __init__(
        self,
        reader: AuditReader,
        names: ActorNames,
        spreadsheet: AuditSpreadsheet,
        audit_logger: AuditLogger,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._reader = reader
        self._names = names
        self._spreadsheet = spreadsheet
        self._audit = audit_logger
        self._now = clock

    def search(
        self, actor: Actor, filters: AuditFilters, page_request: PageRequest
    ) -> Page[AuditEntryView]:
        actor.require(Permission.AUDIT_LOG_VIEW)
        page = self._reader.search(self._query(filters), page_request)
        return Page(self._views(page.items), page.total, page.request)

    def detail(self, actor: Actor, entry_id: UUID) -> AuditEntryDetail:
        actor.require(Permission.AUDIT_LOG_VIEW)
        entry = self._reader.get(entry_id)
        if entry is None:
            raise AuditEntryNotFound()
        return AuditEntryDetail(
            entry=self._views([entry])[0],
            source_ip=entry.source_ip,
            actor_label=entry.actor_label,
            old_values=entry.old_values,
            new_values=entry.new_values,
        )

    def filter_options(self, actor: Actor) -> AuditFilterOptions:
        actor.require(Permission.AUDIT_LOG_VIEW)
        actions, entity_types, user_ids = self._reader.distinct_values()
        names = self._names.names_of(set(user_ids))
        return AuditFilterOptions(
            actions=tuple(
                sorted((Option(a, action_label(a)) for a in actions), key=lambda o: o.label)
            ),
            entity_types=tuple(
                sorted((Option(e, entity_label(e)) for e in entity_types), key=lambda o: o.label)
            ),
            users=tuple(
                sorted(
                    (Option(str(u), names.get(u, "Usuario eliminado")) for u in user_ids),
                    key=lambda o: o.label,
                )
            ),
        )

    def export(self, actor: Actor, filters: AuditFilters) -> AuditExport:
        actor.require(Permission.AUDIT_LOG_VIEW)
        query = self._query(filters)
        total = self._reader.count(query)
        entries = self._reader.first(query, MAX_EXPORT_ROWS)
        views = self._views(entries)
        rows = [
            [
                view.occurred_at.astimezone(BUSINESS_TIMEZONE).replace(tzinfo=None),
                view.actor_type_label,
                view.actor_name,
                view.action_label,
                view.entity_label,
                view.reference,
                view.entity_id,
                view.reason,
                view.result_label,
                entry.source_ip or "",
                _compact(entry.old_values),
                _compact(entry.new_values),
            ]
            for view, entry in zip(views, entries, strict=True)
        ]
        now = self._now()
        file_name = (
            f"IMSI-bitacora-{now.astimezone(BUSINESS_TIMEZONE):%Y%m%d-%H%M%S}"
            f".{self._spreadsheet.extension}"
        )
        content = self._spreadsheet.build(EXPORT_HEADER, rows)
        self._audit.log(
            AuditRecord(
                action=AuditAction.EXPORTED,
                entity_type="AuditLog",
                entity_id="-",
                actor=actor,
                new_values={
                    "file_name": file_name,
                    "rows": len(rows),
                    "filters": _filters_snapshot(filters),
                },
            )
        )
        return AuditExport(
            file_name,
            self._spreadsheet.content_type,
            content,
            len(rows),
            truncated=total > len(rows),
        )

    # --- Helpers -------------------------------------------------------------------------------

    @staticmethod
    def _query(filters: AuditFilters) -> AuditQuery:
        errors: dict[str, list[str]] = {}
        start, end = filters.occurred_from, filters.occurred_to
        if start and end and start > end:
            errors["occurred_to"] = ["La fecha final no puede ser anterior a la inicial."]
        if filters.action and filters.action not in ACTION_LABELS:
            errors["action"] = ["Acción no válida."]
        if filters.result and filters.result not in RESULT_LABELS:
            errors["result"] = ["Resultado no válido."]
        if errors:
            raise ValidationError(errors, next(iter(errors.values()))[0])

        def at_midnight(day):
            return datetime.combine(day, time.min, tzinfo=BUSINESS_TIMEZONE)

        return AuditQuery(
            occurred_from=at_midnight(start) if start else None,
            occurred_to=at_midnight(end) + timedelta(days=1) if end else None,
            user_id=filters.user_id,
            action=filters.action or None,
            entity_type=filters.entity_type or None,
            result=filters.result or None,
            text=(filters.text or "").strip()[:100] or None,
        )

    def _views(self, entries: list[StoredAuditEntry]) -> list[AuditEntryView]:
        names = self._names.names_of({e.user_id for e in entries if e.user_id})
        return [self._view(e, names) for e in entries]

    @staticmethod
    def _view(entry: StoredAuditEntry, names: dict[UUID, str]) -> AuditEntryView:
        if entry.user_id is not None:
            actor_name = names.get(entry.user_id) or "Usuario eliminado"
        else:
            kind = ACTOR_TYPE_LABELS.get(entry.actor_type, entry.actor_type)
            if entry.actor_type == "SYSTEM" and entry.actor_label:
                # "Control de sesiones", with "Sistema" shown apart as the actor type.
                actor_name = system_actor_label(entry.actor_label)
            else:
                actor_name = f"{kind} · {entry.actor_label}" if entry.actor_label else kind
        return AuditEntryView(
            id=entry.id,
            occurred_at=entry.occurred_at,
            actor_type=entry.actor_type,
            actor_type_label=ACTOR_TYPE_LABELS.get(entry.actor_type, entry.actor_type),
            user_id=entry.user_id,
            actor_name=actor_name,
            targeted_account=entry.action in TARGETED_ACCOUNT_ACTIONS and entry.user_id is not None,
            action=entry.action,
            action_label=action_label(entry.action),
            entity_type=entry.entity_type,
            entity_label=entity_label(entry.entity_type),
            entity_id=entry.entity_id,
            reference=reference_of(entry.new_values, entry.old_values),
            reason=entry.reason
            or (session_close_reason(entry.new_values) if entry.action == "LOGOUT" else ""),
            result=entry.result,
            result_label=RESULT_LABELS.get(entry.result, entry.result),
        )


def _compact(values) -> str:
    if not values:
        return ""
    return json.dumps(values, ensure_ascii=False, default=str)[:32000]


def _filters_snapshot(filters: AuditFilters) -> dict:
    return {
        "from": filters.occurred_from.isoformat() if filters.occurred_from else None,
        "to": filters.occurred_to.isoformat() if filters.occurred_to else None,
        "user_id": str(filters.user_id) if filters.user_id else None,
        "action": filters.action,
        "entity_type": filters.entity_type,
        "result": filters.result,
        "text": filters.text,
    }
