from dataclasses import dataclass, field

from modules.shared_kernel.application.entity_creator import EntityCreator
from modules.shared_kernel.domain.security import RoleType
from modules.user_accounts.domain.user import User


@dataclass(frozen=True, slots=True)
class NewUser:
    full_name: str
    email: str
    job_title: str
    role: RoleType
    password_hash: str = field(repr=False)  # never in a log, not even the hash


class UserCreator(EntityCreator[NewUser, User]):
    """Concrete creator (Factory Method, NFR-05-01)."""

    def create_entity(self, data: NewUser) -> User:
        return User.register(
            data.full_name, data.email, data.job_title, data.role, data.password_hash
        )
