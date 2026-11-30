"""Schemathesis authentication: the real two-step login with a synthetic account.

The account is created by api-tests/seed.py. The enrollment returns the authenticator secret and
the 6-digit code (RFC 6238) is computed here with the standard library.
"""

import base64
import hashlib
import hmac
import json
import struct
import time
import urllib.request
from functools import lru_cache
from pathlib import Path

import schemathesis

BASE_URL = "http://backend:8000/api"


def _post(path: str, body: dict) -> dict:
    request = urllib.request.Request(
        f"{BASE_URL}{path}", json.dumps(body).encode(), {"Content-Type": "application/json"}
    )
    # The address is the constant BASE_URL of the disposable environment.
    with urllib.request.urlopen(request, timeout=30) as response:  # nosec B310
        return json.load(response)


def _totp(secret: str) -> str:
    key = base64.b32decode(secret + "=" * (-len(secret) % 8))
    digest = hmac.new(key, struct.pack(">Q", int(time.time()) // 30), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    value = struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF
    return f"{value % 1_000_000:06d}"


@lru_cache(maxsize=1)
def _session() -> dict:
    """One login per run: IMSI allows a single session per user, so a second login would close
    this one. The disposable environment issues long-lived access tokens."""
    account = json.loads(Path("/run-data/schemathesis-account.json").read_text("utf-8"))
    challenge = _post("/auth/login/", account)
    pre_auth = {"pre_auth_token": challenge["pre_auth_token"]}
    secret = _post("/auth/enrollment/", pre_auth)["secret"]
    return _post("/auth/enrollment/confirm/", {**pre_auth, "code": _totp(secret)})


@schemathesis.auth(refresh_interval=None)
class SyntheticLogin:
    def get(self, case, context):
        return _session()["access_token"]

    def set(self, case, data, context):
        case.headers = case.headers or {}
        case.headers["Authorization"] = f"Bearer {data}"


UNKNOWN_ID = "00000000-0000-4000-8000-000000000000"


@schemathesis.hook
def before_call(context, case, kwargs):
    """Never changes the tool's OWN account: a new password, role or status closes its session
    (correct behaviour, covered by pytest) and the rest of the run would only get 401."""
    path_parameters = case.path_parameters or {}
    if str(path_parameters.get("user_id", "")) == _session()["user"]["id"]:
        path_parameters["user_id"] = UNKNOWN_ID


@schemathesis.check
def session_stays_open(ctx, response, case):
    """A run whose session was closed proves nothing: it must fail, not look green."""
    sent = response.request.headers.get("Authorization")
    if response.status_code == 401 and sent == f"Bearer {_session()['access_token']}":
        # The login steps answer 401 for wrong credentials, whatever the token.
        assert case.path.startswith("/api/auth/"), "The session of the run was closed"
