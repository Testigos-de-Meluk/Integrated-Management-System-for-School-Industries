from abc import ABC, abstractmethod

from modules.shared_kernel.domain.events import DomainEvent


class EventObserver[Event: DomainEvent](ABC):
    """Observer (NFR-05-01): reacts to one type of domain event."""

    @abstractmethod
    def update(self, event: Event) -> None: ...
