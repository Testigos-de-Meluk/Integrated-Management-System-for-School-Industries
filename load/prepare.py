"""Prepares the disposable database of the load tests: accounts and data.sql.

IMSI allows one session per user, so every simulated employee has their own account. Passwords are
random on every run and live only in the run-data volume.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, "/app")

import django  # noqa: E402

django.setup()

from django.conf import settings  # noqa: E402

from modules.shared_kernel.domain.security import RoleType  # noqa: E402
from modules.user_accounts.domain.password_policy import PasswordPolicy  # noqa: E402
from modules.user_accounts.domain.user import User  # noqa: E402
from modules.user_accounts.infrastructure.dependencies import password_hasher  # noqa: E402
from modules.user_accounts.infrastructure.persistence.django_user_repository import (  # noqa: E402
    DjangoUserRepository,
)

database = settings.DATABASES["default"]
# Never against another database, even if somebody runs this file by hand.
if database["PASSWORD"] != "imsi-e2e-tests" or os.environ.get("LOAD_TESTS") != "1":
    sys.exit("prepare.py only runs in docker-compose.load.yml")

repository = DjangoUserRepository()
if repository.exists_with_email("empleado1@example.com"):
    print("The data already exists.")
    sys.exit(0)

accounts = []
for number in range(1, 21):
    role = RoleType.OPERATOR if number % 4 == 0 else RoleType.ADMIN  # 15 and 5
    account = {
        "email": f"empleado{number}@example.com",
        "password": PasswordPolicy().generate(),
        "role": role.value,
    }
    password_hash = password_hasher().hash(account["password"])
    name = f"Empleado De Prueba {number}"
    repository.add(User.register(name, account["email"], "Cargo", role, password_hash))
    accounts.append(account)
Path("/run-data/load-accounts.json").write_text(json.dumps(accounts), encoding="utf-8")

sizes = {
    "quotations": os.environ["LOAD_QUOTATIONS"],
    "customers": os.environ["LOAD_CUSTOMERS"],
    "audit": os.environ["LOAD_AUDIT"],
}
command = ["psql", "-h", database["HOST"], "-U", database["USER"], "-d", database["NAME"]]
for name, value in sizes.items():
    command += ["-v", f"{name}={int(value)}"]
subprocess.run(
    [*command, "-f", "/load/data.sql"],
    env={**os.environ, "PGPASSWORD": database["PASSWORD"]},
    check=True,
)
print("Accounts and data created.")
