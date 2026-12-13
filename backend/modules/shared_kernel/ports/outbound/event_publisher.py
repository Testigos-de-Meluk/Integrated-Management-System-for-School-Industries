from abc import ABC, abstractmethod

from modules.shared_kernel.domain.events import DomainEvent


class EventPublisher(ABC):
    """Outbound port of the publishers: announces a domain event to its observers, without
    knowing who they are (Observer pattern, NFR-05-01)."""

    @abstractmethod
    def notify(self, event: DomainEvent) -> None: ...
