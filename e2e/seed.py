"""Creates the synthetic Superadministrador that prepares the data of the browser tests.

Its password is random on every run and lives only in the run-data volume. The tests create their
own accounts through the API (IMSI allows one session per user).
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, "/app")

import django  # noqa: E402

django.setup()

from django.conf import settings  # noqa: E402
from django.core.management import call_command  # noqa: E402

from django.utils import timezone  # noqa: E402

from modules.price_history.infrastructure.models import (  # noqa: E402
    HistoricalPriceSampleModel,
    PriceImportBatchModel,
)
from modules.user_accounts.domain.password_policy import PasswordPolicy  # noqa: E402
from modules.user_accounts.infrastructure.persistence.django_user_repository import (  # noqa: E402
    DjangoUserRepository,
)

# Never against another database, even if somebody runs this file by hand.
if settings.DATABASES["default"]["PASSWORD"] != "imsi-e2e-tests":
    sys.exit("seed.py only runs in docker-compose.e2e.yml")

EMAIL = "preparacion@example.com"
if DjangoUserRepository().exists_with_email(EMAIL):
    print("The synthetic account already exists.")
    sys.exit(0)

password = PasswordPolicy().generate()
call_command("create_superadmin", email=EMAIL, name="Cuenta De Preparación", password=password)
account = {"email": EMAIL, "password": password}
Path("/run-data/account.json").write_text(json.dumps(account), encoding="utf-8")

# The AI that reads WhatsApp chats is off here, so one imported batch is created directly: the
# screen is checked with data too. Synthetic texts and prices.
batch = PriceImportBatchModel.objects.create(
    file_name="chat-sintetico.txt",
    chat_format="TXT",
    file_sha256="0" * 64,
    status=PriceImportBatchModel.Status.READY_FOR_REVIEW,
    fragments=2,
    uploaded_at=timezone.now(),
    uploaded_by_name="Cuenta De Preparación",
)
for number, text in enumerate(
    ("Mesa trapezoidal para preescolar con bandeja", "Silla universitaria con brazo")
):
    HistoricalPriceSampleModel.objects.create(
        batch=batch,
        observed_on=timezone.now().date(),
        extracted_product_text=text,
        quantity=40,
        unit_price=150000,
        dedupe_key=f"{number:064d}",
    )
print("Synthetic account and data created.")
