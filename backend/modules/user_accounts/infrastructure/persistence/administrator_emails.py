from modules.user_accounts.infrastructure.models import UserModel
from modules.user_accounts.ports.outbound.administrator_emails import AdministratorEmails


class DjangoAdministratorEmails(AdministratorEmails):
    def active_administrator_emails(self) -> list[str]:
        return list(
            UserModel.objects.filter(
                status=UserModel.Status.ACTIVE,
                role__in=[UserModel.Role.SUPERADMIN, UserModel.Role.ADMIN],
            ).values_list("email", flat=True)
        )
