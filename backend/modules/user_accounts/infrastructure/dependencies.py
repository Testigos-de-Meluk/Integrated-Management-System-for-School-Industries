"""Composition root of the User Accounts module."""

from functools import lru_cache

from django.conf import settings

from modules.shared_kernel.infrastructure.audit.database_audit_logger import DatabaseAuditLogger
from modules.shared_kernel.infrastructure.events.event_manager import EventManager
from modules.shared_kernel.infrastructure.notifications.celery_email_notifier import (
    CeleryEmailNotifier,
)
from modules.shared_kernel.infrastructure.security.bcrypt_password_hasher import (
    BcryptPasswordHasher,
)
from modules.user_accounts.application.account_access_service import AccountAccessService
from modules.user_accounts.application.administrator_directory_service import (
    AccountNamesService,
    AdministratorDirectoryService,
)
from modules.user_accounts.application.user_account_service import UserAccountService
from modules.user_accounts.ports.inbound.account_access import AccountAccess
from modules.user_accounts.ports.inbound.account_names import AccountNames
from modules.user_accounts.ports.inbound.administrator_directory import AdministratorDirectory
from modules.user_accounts.ports.inbound.user_account_use_cases import UserAccountUseCases

from .persistence.administrator_emails import DjangoAccountNames, DjangoAdministratorEmails
from .persistence.cache_unknown_email_attempts import CacheUnknownEmailAttemptStore
from .persistence.django_user_repository import DjangoUserRepository


@lru_cache(maxsize=1)
def password_hasher() -> BcryptPasswordHasher:
    return BcryptPasswordHasher(rounds=settings.BCRYPT_ROUNDS)


@lru_cache(maxsize=1)
def account_access() -> AccountAccess:
    """Port offered to other modules (the authentication module) for login checks."""
    return AccountAccessService(
        DjangoUserRepository(), password_hasher(), CacheUnknownEmailAttemptStore()
    )


@lru_cache(maxsize=1)
def user_account_use_cases() -> UserAccountUseCases:
    return UserAccountService(
        repository=DjangoUserRepository(),
        password_hasher=password_hasher(),
        notifier=CeleryEmailNotifier(),
        audit_logger=DatabaseAuditLogger(),
        events=EventManager.get_instance(),
        login_url=f"{settings.FRONTEND_URL.rstrip('/')}/login",
    )


@lru_cache(maxsize=1)
def administrator_directory() -> AdministratorDirectory:
    """Port offered to other modules (backups) to email the administrators."""
    return AdministratorDirectoryService(DjangoAdministratorEmails())


@lru_cache(maxsize=1)
def account_names() -> AccountNames:
    """Port offered to other modules (the activity log) to show users' names."""
    return AccountNamesService(DjangoAccountNames())
