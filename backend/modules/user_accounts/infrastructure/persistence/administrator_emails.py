from modules.user_accounts.infrastructure.models import UserModel
from modules.user_accounts.ports.outbound.administrator_emails import (
    AccountNameQuery,
    AdministratorEmails,
)


class DjangoAdministratorEmails(AdministratorEmails):
    def active_administrator_emails(self) -> list[str]:
        return list(
            UserModel.objects.filter(
                status=UserModel.Status.ACTIVE,
                role__in=[UserModel.Role.SUPERADMIN, UserModel.Role.ADMIN],
            ).values_list("email", flat=True)
        )


class DjangoAccountNames(AccountNameQuery):
    def names_of(self, user_ids: set) -> dict:
        return dict(UserModel.objects.filter(pk__in=user_ids).values_list("pk", "full_name"))
