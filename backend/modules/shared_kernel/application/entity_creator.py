"""Factory Method (NFR-05-01): how the main entities of IMSI are created and registered.

===================  =============================================================
Product              ``AuditedEntity``
Concrete products    ``Product``, ``NaturalPerson``, ``LegalEntity``, ``Quotation``,
                     ``WorkOrder``, ``User``
Creator              ``EntityCreator``: ``register`` is its logic, ``create_entity``
                     is the factory method
Concrete creators    ``application/creators.py`` of each module
===================  =============================================================

The steps that are the same for every entity (save it and write it in the activity log) are only
here, and each module decides which entity is created and how. The entities still validate
themselves: the creators call their creation methods (``Product.register``, ``Quotation.request``…).
The permissions are checked before, by the service that uses the creator.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass

from modules.shared_kernel.domain.audit import ActorType, AuditAction, AuditRecord
from modules.shared_kernel.domain.entities import AuditedEntity
from modules.shared_kernel.domain.security import Actor
from modules.shared_kernel.ports.outbound.audit_logger import AuditLogger
from modules.shared_kernel.ports.outbound.entity_repository import EntityRepository


@dataclass(frozen=True, slots=True)
class Author:
    """Who creates the entity, for the activity log: a person with an account (``actor``), or the
    rest of the fields for the public portal and the management commands."""

    actor: Actor | None = None
    actor_type: ActorType | None = None
    label: str | None = None
    source_ip: str | None = None


class EntityCreator[Data, Entity: AuditedEntity](ABC):
    def __init__(self, repository: EntityRepository[Entity], audit_logger: AuditLogger) -> None:
        self._repository = repository
        self._audit = audit_logger

    def register(self, data: Data, author: Author) -> Entity:
        entity = self.create_entity(data)
        self._repository.add(entity)
        self._audit.log(
            AuditRecord(
                action=AuditAction.CREATED,
                entity_type=entity.ENTITY_TYPE,
                entity_id=str(entity.id),
                actor=author.actor,
                actor_type=author.actor_type,
                actor_label=author.label,
                source_ip=author.source_ip,
                new_values=entity.snapshot(),
            )
        )
        return entity

    @abstractmethod
    def create_entity(self, data: Data) -> Entity:
        """The factory method: each concrete creator returns its own entity, already valid."""
