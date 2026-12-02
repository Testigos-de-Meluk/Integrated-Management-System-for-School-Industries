from django.apps import AppConfig


class AuthenticationConfig(AppConfig):
    name = "modules.authentication.infrastructure"
    label = "authentication"
    verbose_name = "Authentication"

    def ready(self) -> None:
        """Subscribes to events of other modules (Observer pattern, NFR-05-01)."""
        from modules.authentication.domain.session import TerminationReason
        from modules.shared_kernel.infrastructure.events.event_manager import EventManager
        from modules.user_accounts.domain.events import UserDeactivated, UserPasswordChanged

        from .api import authentication  # noqa: F401  (registers the Swagger auth scheme)
        from .observers import CloseUserSessions

        events = EventManager.get_instance()
        # FR-01-13: a deactivated account loses its active sessions immediately.
        events.subscribe(UserDeactivated, CloseUserSessions(TerminationReason.ACCOUNT_DEACTIVATED))
        events.subscribe(UserPasswordChanged, CloseUserSessions(TerminationReason.PASSWORD_CHANGED))
