from abc import ABC, abstractmethod
from collections.abc import Mapping
from typing import Any, ClassVar
from uuid import UUID


class AuditedEntity(ABC):
    """The *Product* of the Factory Method (NFR-05-01): what every entity made by an
    ``EntityCreator`` has in common, so it can be saved and audited without knowing which one
    it is."""

    __slots__ = ()  # so the entities can have their own ``slots=True``

    #: Its name in the activity log.
    ENTITY_TYPE: ClassVar[str]
    id: UUID

    @abstractmethod
    def snapshot(self) -> Mapping[str, Any]:
        """Its values for the activity log. Never passwords or other secrets."""
