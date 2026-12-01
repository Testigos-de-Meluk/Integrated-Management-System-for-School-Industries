"""Creates the synthetic accounts of the API tests (disposable database only).

Random passwords on every run, written only to the run-data volume: nothing to store in the
repository. Each tool has its own account because IMSI allows one session per user.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, "/app")

import django  # noqa: E402

django.setup()

from django.conf import settings  # noqa: E402
from django.core.management import call_command  # noqa: E402

from modules.user_accounts.domain.password_policy import PasswordPolicy  # noqa: E402
from modules.user_accounts.infrastructure.persistence.django_user_repository import (  # noqa: E402
    DjangoUserRepository,
)

# Never against another database, even if somebody runs this file by hand.
if settings.DATABASES["default"]["PASSWORD"] != "imsi-api-tests":
    sys.exit("seed.py only runs in docker-compose.api-tests.yml")

# Compose runs this step again before each tool: the accounts are created only the first time.
if DjangoUserRepository().exists_with_email("newman@example.com"):
    print("Synthetic accounts already exist.")
    sys.exit(0)

run_data = Path("/run-data")
policy = PasswordPolicy()
accounts = {}
for tool in ("newman", "schemathesis"):
    accounts[tool] = {"email": f"{tool}@example.com", "password": policy.generate()}
    call_command(
        "create_superadmin",
        email=accounts[tool]["email"],
        name=f"Cuenta Sintética {tool.capitalize()}",
        password=accounts[tool]["password"],
    )

newman = {
    "name": "IMSI disposable environment",
    "values": [
        {"key": "baseUrl", "value": "http://backend:8000", "enabled": True},
        {"key": "adminEmail", "value": accounts["newman"]["email"], "enabled": True},
        {"key": "adminPassword", "value": accounts["newman"]["password"], "enabled": True},
        {"key": "operatorPassword", "value": policy.generate(), "enabled": True},
    ],
}
(run_data / "newman-environment.json").write_text(json.dumps(newman), encoding="utf-8")
(run_data / "schemathesis-account.json").write_text(
    json.dumps(accounts["schemathesis"]), encoding="utf-8"
)
print("Synthetic accounts created.")
