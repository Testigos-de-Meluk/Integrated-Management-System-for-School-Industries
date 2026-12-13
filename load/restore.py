"""Restores a real backup while the API has its connection pool open and people are using it.

pytest cannot test it: the restore renames whole databases. Runs in the locust container (only the
standard library): ``python load/run.py restore``. It restores twice, because the second one starts
from the connections the first one left.
"""

import base64
import hashlib
import hmac
import json
import struct
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

SITE = "http://web:8080"  # only exists inside docker-compose.load.yml
PEOPLE = 80  # at the same time: more than all the threads (and connections) of the API
used_steps: set[int] = set()
failures: list[str] = []


def call(method: str, path: str, body=None, token: str = "") -> tuple[int, dict]:
    request = urllib.request.Request(SITE + path, method=method)
    request.add_header("Content-Type", "application/json")
    if token:
        request.add_header("Authorization", f"Bearer {token}")
    data = json.dumps(body).encode() if body is not None else None
    try:
        # The address is always SITE.
        with urllib.request.urlopen(request, data, timeout=60) as response:  # nosec B310
            status, content = response.status, response.read()
    except urllib.error.HTTPError as error:
        status, content = error.code, error.read()
    try:
        return status, json.loads(content or b"{}")
    except ValueError:
        return status, {}


def check(condition: object, message: str) -> None:
    print(("ok    " if condition else "ERROR ") + message, flush=True)
    if not condition:
        failures.append(message)


def totp(key: str) -> str:
    """The current code, never one that was already used."""
    while (step := int(time.time()) // 30) in used_steps:
        time.sleep(1)
    used_steps.add(step)
    secret = base64.b32decode(key + "=" * (-len(key) % 8))
    digest = hmac.new(secret, struct.pack(">Q", step), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    value = struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF
    return f"{value % 1_000_000:06d}"


def new_quotation() -> dict:
    _, page = call("GET", "/api/chatbot/catalog/?page_size=2")
    body = {
        "full_name": "Solicitante de carga",
        "email": "restauracion@example.com",
        "phone": "300 000 0000",
        "data_consent": True,
        "items": [{"product_id": p["id"], "quantity": 5} for p in page["results"]],
    }
    status, quotation = call("POST", "/api/chatbot/quotations/", body)
    if status != 201:
        raise SystemExit(f"the quotation could not be requested: HTTP {status}")
    return quotation


def everybody_works(message: str) -> None:
    """Uses the connections of every pool: none of them can be a broken one."""
    with ThreadPoolExecutor(PEOPLE) as people:
        paths = [f"/api/chatbot/catalog/?page={1 + n % 4}" for n in range(PEOPLE * 10)]
        answers = [status for status, _ in people.map(lambda path: call("GET", path), paths)]
    wrong = sorted({status for status in answers if status != 200})
    check(not wrong, f"{message}: {len(answers)} requests, wrong answers: {wrong or 'none'}")


def restore(backup_id: str, token: str, safety: bool) -> None:
    path = "/api/backups/restores/"
    status, process = call("POST", path, {"backup_id": backup_id}, token)
    if "id" not in process:
        raise SystemExit(f"the restore could not start: HTTP {status} {process.get('detail')}")
    path += f"{process['id']}/"
    end = time.time() + 300
    while process["status"] == "VERIFYING" and time.time() < end:
        time.sleep(1)
        process = call("GET", path, token=token)[1]
    check(process["status"] == "VERIFIED", "the test in the isolated database passed")
    confirmation = {"confirmation": "RESTAURAR", "with_safety_backup": safety}
    status, _ = call("POST", path + "confirm/", confirmation, token)
    check(status in (200, 202), f"the restore was confirmed (HTTP {status})")

    # People keep using IMSI meanwhile. It can answer "in maintenance", but it must not hang.
    seen: dict[int, int] = {}
    answer: dict = {}
    with ThreadPoolExecutor(PEOPLE) as people:
        while time.time() < end:
            catalog = ["/api/chatbot/catalog/"] * PEOPLE
            for status, _ in people.map(lambda url: call("GET", url), catalog):
                seen[status] = seen.get(status, 0) + 1
            status, answer = call("GET", path, token=token)
            if status == 401 or answer.get("status") == "FAILED":
                break
    print("answers while it was restoring (status: how many):", seen, flush=True)
    # The second session did not exist when the backup was made, so its row is not there any more.
    reasons = {"SYSTEM_RESTORED", "NOT_AUTHENTICATED"}
    check(answer.get("code") in reasons, f"the session was closed ({answer.get('code')})")
    end = time.time() + 60
    while call("GET", "/api/chatbot/catalog/")[0] == 503 and time.time() < end:
        time.sleep(1)
    # One person alone is the worst case: nobody else finds the broken connections for them.
    started = time.time()
    statuses = {call("GET", "/api/chatbot/catalog/")[0] for _ in range(20)}
    seconds = time.time() - started
    check(statuses == {200} and seconds < 5, f"one person alone: {statuses} in {seconds:.1f} s")


def main() -> None:
    accounts = json.loads(Path("/run-data/load-accounts.json").read_text("utf-8"))
    account = next(a for a in accounts if a["role"] == "ADMIN")
    credentials = {"email": account["email"], "password": account["password"]}

    def login() -> dict:
        status, answer = call("POST", "/api/auth/login/", credentials)
        if status != 200:
            raise SystemExit(f"login: HTTP {status}")
        return {"pre_auth_token": answer["pre_auth_token"]}

    pre_auth = login()
    key = call("POST", "/api/auth/enrollment/", pre_auth)[1]["secret"]
    confirmation = {**pre_auth, "code": totp(key)}
    _, session = call("POST", "/api/auth/enrollment/confirm/", confirmation)
    token = session["access_token"]

    everybody_works("before the restore")
    kept = new_quotation()
    status, backup = call("POST", "/api/backups/", {}, token)
    check(status == 201, f"the backup was created (HTTP {status})")
    later = new_quotation()

    for turn in ("first", "second"):
        print(f"--- {turn} restore", flush=True)
        safety = turn == "first"
        restore(backup["id"], token, safety)
        everybody_works(f"after the {turn} restore")
        _, session = call("POST", "/api/auth/verify/", {**login(), "code": totp(key)})
        token = session.get("access_token", "")
        check(token, "a person can sign in again")
        status, _ = call("GET", f"/api/quotations/{kept['id']}/", token=token)
        check(status == 200, "the quotation of the backup is there")
        status, _ = call("GET", f"/api/quotations/{later['id']}/", token=token)
        check(status == 404, "the later quotation is not there any more")
        _, processes = call("GET", "/api/backups/restores/", token=token)
        latest = (processes["results"] if isinstance(processes, dict) else processes)[0]
        check(latest["status"] == "COMPLETED", f"the restore is {latest['status']}")
        check(
            bool(latest["safety_backup_file_name"]) == safety,
            "the safety backup was made only when it was asked for",
        )
        later = new_quotation()
        check(later["number"] != kept["number"], "a new quotation gets its own number")

    reports = Path("/reports")
    created = {"quotations": [kept["number"], later["number"]], "approved": [], "work_orders": []}
    (reports / "restore-created.json").write_text(json.dumps(created), "utf-8")
    result = {"scenario": "restore", "failures": failures}
    (reports / "restore.json").write_text(json.dumps(result, indent=2), "utf-8")
    raise SystemExit(1 if failures else 0)


main()
