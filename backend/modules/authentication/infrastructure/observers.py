"""Observer of the user account events (NFR-05-01)."""

from modules.authentication.domain.session import TerminationReason
from modules.shared_kernel.ports.inbound.event_observer import EventObserver
from modules.user_accounts.domain.events import UserDeactivated, UserPasswordChanged

from .dependencies import auth_use_cases


class CloseUserSessions(EventObserver[UserDeactivated | UserPasswordChanged]):
    """One object per reason: the one that the person sees in the login screen."""

    def __init__(self, reason: TerminationReason) -> None:
        self._reason = reason

    def update(self, event: UserDeactivated | UserPasswordChanged) -> None:
        auth_use_cases().terminate_sessions_for(event.user_id, self._reason)
