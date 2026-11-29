"""Inbound port used by other modules to show who did something (e.g. the activity log)."""

from abc import ABC, abstractmethod
from uuid import UUID


class AccountNames(ABC):
    @abstractmethod
    def names_of(self, user_ids: set[UUID]) -> dict[UUID, str]:
        """Full names of the existing accounts among ``user_ids`` (active or not)."""
