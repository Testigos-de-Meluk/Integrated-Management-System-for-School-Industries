"""Inbound port used by other modules to alert the administrators (e.g. a failed backup)."""

from abc import ABC, abstractmethod


class AdministratorDirectory(ABC):
    @abstractmethod
    def administrator_emails(self) -> list[str]:
        """Emails of the ACTIVE Administrador and Superadministrador accounts (US 1.9.1)."""
