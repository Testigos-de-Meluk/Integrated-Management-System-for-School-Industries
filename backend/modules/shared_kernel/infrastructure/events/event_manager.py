"""In-process event manager: the Observer and Singleton patterns of NFR-05-01.

**Observer.** It keeps the observers of each type of event and notifies them, as Refactoring Guru's
``EventManager`` does. The services that notify events (the publishers) never know who reacts.
Modules subscribe their observers in their ``AppConfig.ready()``. Observers run synchronously,
inside the same database transaction as the use case, so a failing one rolls everything back.

**Singleton.** There must be exactly one per process: an observer subscribed to another manager
would never be notified. It is only obtained with ``get_instance()``.
"""

import logging
from threading import Lock
from typing import ClassVar, NoReturn

from modules.shared_kernel.domain.events import DomainEvent
from modules.shared_kernel.ports.inbound.event_observer import EventObserver
from modules.shared_kernel.ports.outbound.event_publisher import EventPublisher

logger = logging.getLogger("imsi.events")


class EventManager(EventPublisher):
    # --- Singleton ----------------------------------------------------------------------------

    _instance: ClassVar["EventManager | None"] = None
    _lock: ClassVar[Lock] = Lock()

    _observers: dict[type[DomainEvent], list[EventObserver]]

    def __new__(cls) -> NoReturn:
        """Python has no private constructors: this one always refuses."""
        raise TypeError("Use EventManager.get_instance().")

    @classmethod
    def get_instance(cls) -> "EventManager":
        if cls._instance is None:
            # Checked again with the lock: several threads can get here at the same time.
            with cls._lock:
                if cls._instance is None:
                    instance = object.__new__(cls)
                    instance._observers = {}  # complete before the other threads can see it
                    cls._instance = instance
        return cls._instance

    # --- Observer -----------------------------------------------------------------------------

    def subscribe(self, event_type: type[DomainEvent], observer: EventObserver) -> None:
        observers = self._observers.setdefault(event_type, [])
        if observer not in observers:
            observers.append(observer)

    def unsubscribe(self, event_type: type[DomainEvent], observer: EventObserver) -> None:
        observers = self._observers.get(event_type, [])
        if observer in observers:
            observers.remove(observer)

    def notify(self, event: DomainEvent) -> None:
        # A copy: an observer may unsubscribe while it is being notified.
        observers = tuple(self._observers.get(type(event), ()))
        logger.debug("%s -> %d observer(s)", type(event).__name__, len(observers))
        for observer in observers:
            observer.update(event)
