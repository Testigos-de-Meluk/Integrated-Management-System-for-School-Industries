"""Outbound ports of the activity log screen."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID

from modules.shared_kernel.domain.pagination import Page, PageRequest


@dataclass(frozen=True, slots=True)
class AuditQuery:
    occurred_from: datetime | None = None
    occurred_to: datetime | None = None  # exclusive
    user_id: UUID | None = None
    action: str | None = None
    entity_type: str | None = None
    result: str | None = None
    text: str | None = None


@dataclass(frozen=True, slots=True)
class StoredAuditEntry:
    id: UUID
    occurred_at: datetime
    actor_type: str
    user_id: UUID | None
    actor_label: str
    source_ip: str | None
    action: str
    entity_type: str
    entity_id: str
    old_values: dict[str, Any] | None
    new_values: dict[str, Any] | None
    reason: str
    result: str


class AuditReader(ABC):
    @abstractmethod
    def search(self, query: AuditQuery, page_request: PageRequest) -> Page[StoredAuditEntry]:
        """Newest first."""

    @abstractmethod
    def first(self, query: AuditQuery, limit: int) -> list[StoredAuditEntry]:
        """Newest first, at most ``limit`` (for the export)."""

    @abstractmethod
    def count(self, query: AuditQuery) -> int: ...

    @abstractmethod
    def get(self, entry_id: UUID) -> StoredAuditEntry | None: ...

    @abstractmethod
    def distinct_values(self) -> tuple[list[str], list[str], list[UUID]]:
        """(actions, entity types, user ids) that appear in the log."""


class ActorNames(ABC):
    """Full names of the users of the given ids (the user accounts module answers)."""

    @abstractmethod
    def names_of(self, user_ids: set[UUID]) -> dict[UUID, str]: ...


class AuditSpreadsheet(ABC):
    content_type: str
    extension: str

    @abstractmethod
    def build(self, header: list[str], rows: list[list[Any]]) -> bytes: ...
