"""Helpers of the acceptance tests: synthetic data through the API and the real two-step login.

The same approach as e2e/tests/support.ts. The API is only used to PREPARE data or to read what
the user cannot see on screen (the activity log); what a criterion checks is done in the browser.
Everything is synthetic (NFR-05-02).
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import struct
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

BASE_URL = "http://localhost:8080"
MAILPIT_URL = "http://mailpit:8025"
BOGOTA = ZoneInfo("America/Bogota")


# --- Authenticator app (RFC 6238) ------------------------------------------------------------------


def current_step() -> int:
    return int(time.time() // 30)


def totp(key: str, step: int | None = None) -> str:
    padded = key + "=" * (-len(key) % 8)
    digest = hmac.new(
        base64.b32decode(padded),
        struct.pack(">Q", current_step() if step is None else step),
        hashlib.sha1,
    ).digest()
    offset = digest[-1] & 0x0F
    code = (
        struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF
    ) % 1_000_000
    return f"{code:06d}"


# --- API ---------------------------------------------------------------------------------------------


class ApiError(Exception):
    def __init__(self, status: int, body: dict):
        super().__init__(f"{status}: {body}")
        self.status = status
        self.body = body


def call(
    method: str, path: str, body: object | None = None, token: str | None = None
) -> dict:
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(f"{BASE_URL}/api{path}", data=data, method=method)
    request.add_header("Content-Type", "application/json")
    request.add_header("Accept", "application/json")
    if token:
        request.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(request, timeout=30) as response:  # nosec B310: local test system
            raw = response.read()
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as error:
        raw = error.read()
        raise ApiError(error.code, json.loads(raw) if raw else {}) from None


# --- Accounts ------------------------------------------------------------------------------------


@dataclass
class Account:
    name: str
    email: str
    password: str = field(repr=False)
    role: str = "ADMIN"
    key: str | None = field(
        default=None, repr=False
    )  # authenticator secret, known after enrolling
    last_step: int = 0

    def next_code(self) -> str:
        # A code never works twice; the server accepts one step (30 s) of clock difference.
        self.last_step = max(current_step(), self.last_step + 1)
        return totp(self.key or "", self.last_step)


def unique_id() -> str:
    return secrets.token_hex(4).upper()


def new_password() -> str:
    return f"Aa1#{secrets.token_hex(9)}"


def api_sign_in(account: Account) -> str:
    """The two-step login through the API (enrolling the authenticator the first time)."""
    login = call(
        "POST", "/auth/login/", {"email": account.email, "password": account.password}
    )
    pre_auth = {"pre_auth_token": login["pre_auth_token"]}
    if login["step"] == "ENROLL_AUTHENTICATOR":
        account.key = call("POST", "/auth/enrollment/", pre_auth)["secret"]
        account.last_step = current_step()
        session = call(
            "POST",
            "/auth/enrollment/confirm/",
            {**pre_auth, "code": totp(account.key, account.last_step)},
        )
    else:
        session = call(
            "POST", "/auth/verify/", {**pre_auth, "code": account.next_code()}
        )
    return session["access_token"]


class Preparation:
    """The synthetic Superadministrador of seed.py, signed in once per run, that prepares data."""

    def __init__(self) -> None:
        with open("/run-data/account.json", encoding="utf-8") as file:
            data = json.load(file)
        self.account = Account(
            "Cuenta De Preparación", data["email"], data["password"], "SUPERADMIN"
        )
        try:
            self.token = api_sign_in(self.account)
        except ApiError as error:
            raise RuntimeError(
                "This environment was already used. First run: docker compose -f docker-compose.e2e.yml "
                "-f docker-compose.acceptance.yml --profile acceptance down -v"
            ) from error

    def __call__(self, method: str, path: str, body: object | None = None) -> dict:
        return call(method, path, body, self.token)

    # --- synthetic data ---

    def new_account(self, role: str) -> Account:
        uid = unique_id()
        label = {
            "ADMIN": "Administradora",
            "OPERATOR": "Operario",
            "SUPERADMIN": "Superadministradora",
        }[role]
        account = Account(
            f"{label} {uid}", f"cuenta.{uid.lower()}@example.com", new_password(), role
        )
        self(
            "POST",
            "/users/",
            {
                "full_name": account.name,
                "email": account.email,
                "job_title": "Cargo sintético",
                "role": role,
                "generate_password": False,
                "password": account.password,
            },
        )
        return account

    def new_product(self, name: str = "Silla sintética") -> dict:
        uid = unique_id()
        return self(
            "POST",
            "/products/",
            {
                "code": f"ACP-{uid}",
                "name": f"{name} {uid}",
                "unit_of_measure": "Unidad",
            },
        )

    def new_customer(self, name: str = "Colegio Sintético") -> dict:
        return self(
            "POST",
            "/customers/",
            {
                "customer_type": "LEGAL_ENTITY",
                "tax_id": new_nit(),
                "name": f"{name} {unique_id()}",
                "address": "Calle 1 # 2-3",
                "primary_phone": "6010000000",
                "email": "compras@example.com",
            },
        )

    def new_quotation(
        self, products: list[dict], institution: str = "Colegio Sintético"
    ) -> dict:
        return call(
            "POST",
            "/chatbot/quotations/",
            {
                "full_name": "Solicitante Sintético",
                "email": f"solicitante.{unique_id().lower()}@example.com",
                "phone": "300 000 0000",
                "institution": institution,
                "data_consent": True,
                "items": [{"product_id": p["id"], "quantity": 40} for p in products],
            },
        )

    def approve(self, quotation: dict, unit_price: str = "150000") -> None:
        detail = self("GET", f"/quotations/{quotation['id']}/")
        self(
            "POST",
            f"/quotations/{quotation['id']}/approve/",
            {
                "prices": [
                    {"item_id": i["id"], "final_unit_price": unit_price}
                    for i in detail["items"]
                ],
                "dispatch_date": bogota_date(20),
            },
        )

    def new_work_order(self, quotation: dict, customer: dict) -> dict:
        return self(
            "POST",
            "/work-orders/",
            {"quotation_id": quotation["id"], "customer_id": customer["id"]},
        )

    def audit_entries(self, **filters: str) -> list[dict]:
        query = "&".join(f"{k}={urllib.request.quote(v)}" for k, v in filters.items())
        return self("GET", f"/audit-log/?{query}&page_size=50")["results"]


def new_nit() -> str:
    """A NIT with its DIAN check digit."""
    digits = f"9{secrets.randbelow(90_000_000) + 10_000_000}"
    weights = [3, 7, 13, 17, 19, 23, 29, 37, 41]
    total = sum(int(d) * w for d, w in zip(reversed(digits), weights, strict=False))
    rest = total % 11
    return f"{digits}-{rest if rest < 2 else 11 - rest}"


def bogota_date(days: int = 0) -> str:
    return (datetime.now(BOGOTA) + timedelta(days=days)).date().isoformat()


def wait_for_email(subject: str, to: str | None = None, timeout: float = 20) -> dict:
    """Waits until the Celery worker delivered the email whose subject contains ``subject``."""
    query = f'subject:"{subject}"' + (f' to:"{to}"' if to else "")
    deadline = time.time() + timeout
    while time.time() < deadline:
        url = f"{MAILPIT_URL}/api/v1/search?query={urllib.request.quote(query)}"
        with urllib.request.urlopen(url, timeout=10) as response:  # nosec B310: local test system
            messages = json.loads(response.read())["messages"]
        if messages:
            return messages[0]
        time.sleep(1)
    raise AssertionError(f'No email "{subject}" arrived in {timeout} s')
