from abc import ABC, abstractmethod


class AdministratorEmails(ABC):
    @abstractmethod
    def active_administrator_emails(self) -> list[str]: ...


class AccountNameQuery(ABC):
    @abstractmethod
    def names_of(self, user_ids: set) -> dict: ...
