"""Implements ``AdministratorDirectory`` (no ``Actor``: a system alert, not a user listing)."""

from modules.user_accounts.ports.inbound.administrator_directory import AdministratorDirectory
from modules.user_accounts.ports.outbound.administrator_emails import AdministratorEmails


class AdministratorDirectoryService(AdministratorDirectory):
    def __init__(self, emails: AdministratorEmails) -> None:
        self._emails = emails

    def administrator_emails(self) -> list[str]:
        return sorted(set(self._emails.active_administrator_emails()))
