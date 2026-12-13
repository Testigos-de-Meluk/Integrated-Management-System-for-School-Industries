from typing import Protocol

from modules.shared_kernel.domain.entities import AuditedEntity


class EntityRepository[Entity: AuditedEntity](Protocol):
    """What an ``EntityCreator`` needs from the repository of each module."""

    def add(self, entity: Entity, /) -> None: ...
