from abc import ABC, abstractmethod


class AdministratorEmails(ABC):
    @abstractmethod
    def active_administrator_emails(self) -> list[str]: ...
