"""Implements ``AdministratorDirectory`` (no ``Actor``: a system alert, not a user listing)."""

from uuid import UUID

from modules.user_accounts.ports.inbound.account_names import AccountNames
from modules.user_accounts.ports.inbound.administrator_directory import AdministratorDirectory
from modules.user_accounts.ports.outbound.administrator_emails import (
    AccountNameQuery,
    AdministratorEmails,
)


class AdministratorDirectoryService(AdministratorDirectory):
    def __init__(self, emails: AdministratorEmails) -> None:
        self._emails = emails

    def administrator_emails(self) -> list[str]:
        return sorted(set(self._emails.active_administrator_emails()))


class AccountNamesService(AccountNames):
    def __init__(self, query: AccountNameQuery) -> None:
        self._query = query

    def names_of(self, user_ids: set[UUID]) -> dict[UUID, str]:
        return self._query.names_of(set(user_ids)) if user_ids else {}
