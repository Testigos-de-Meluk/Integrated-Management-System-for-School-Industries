"""Inbound port of the activity log screen ("Bitácora de actividad", NFR-08-01).

Read-only for everyone (the database already rejects UPDATE / DELETE / TRUNCATE).
``AUDIT_LOG_VIEW``: Administrador and Superadministrador. Viewing is not audited; exporting is.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any
from uuid import UUID

from modules.shared_kernel.domain.pagination import Page, PageRequest
from modules.shared_kernel.domain.security import Actor

MAX_EXPORT_ROWS = 5000


@dataclass(frozen=True, slots=True)
class AuditFilters:
    """All optional, combined with AND. Dates are Bogotá calendar days, inclusive."""

    occurred_from: date | None = None
    occurred_to: date | None = None
    user_id: UUID | None = None
    action: str | None = None
    entity_type: str | None = None
    result: str | None = None
    text: str | None = None  # reference, reason, label or entity id


@dataclass(frozen=True, slots=True)
class AuditEntryView:
    id: UUID
    occurred_at: datetime
    actor_type: str
    actor_type_label: str
    user_id: UUID | None
    actor_name: str  # the user's name, or "Sistema" / "Anónimo" with the recorded label
    targeted_account: bool  # LOGIN_FAILED / ACCOUNT_LOCKED: the account involved, not the author
    action: str
    action_label: str
    entity_type: str
    entity_label: str
    entity_id: str
    reference: str
    reason: str
    result: str
    result_label: str


@dataclass(frozen=True, slots=True)
class AuditEntryDetail:
    entry: AuditEntryView
    source_ip: str | None
    actor_label: str
    old_values: dict[str, Any] | None
    new_values: dict[str, Any] | None


@dataclass(frozen=True, slots=True)
class Option:
    value: str
    label: str


@dataclass(frozen=True, slots=True)
class AuditFilterOptions:
    actions: tuple[Option, ...]
    entity_types: tuple[Option, ...]
    users: tuple[Option, ...]  # value = user id


@dataclass(frozen=True, slots=True)
class AuditExport:
    file_name: str
    content_type: str
    content: bytes
    rows: int
    truncated: bool  # more than MAX_EXPORT_ROWS matched


class AuditLog(ABC):
    @abstractmethod
    def search(
        self, actor: Actor, filters: AuditFilters, page_request: PageRequest
    ) -> Page[AuditEntryView]:
        """Newest first."""

    @abstractmethod
    def detail(self, actor: Actor, entry_id: UUID) -> AuditEntryDetail: ...

    @abstractmethod
    def filter_options(self, actor: Actor) -> AuditFilterOptions: ...

    @abstractmethod
    def export(self, actor: Actor, filters: AuditFilters) -> AuditExport:
        """Excel of the filtered entries (at most ``MAX_EXPORT_ROWS``); audited."""
