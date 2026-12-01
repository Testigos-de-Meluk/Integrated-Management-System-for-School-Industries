"""OWASP ZAP against the whole system, signed in (phase 4b of docs/testing/test-plan.md).

    python3 scan.py passive   # only looks at the answers of normal requests (every push)
    python3 scan.py active    # also simulates attacks (by hand)

It only runs in the disposable environment of docker-compose.security.yml. Steps: real login with a
synthetic account, synthetic data, the OpenAPI schema without the excluded operations and with
real ids and valid examples, ZAP, and finally its own checks. It FAILS when:

* there is an alert of high risk that is not in exceptions.json (rule + operation + parameter);
* the server answered any 5xx: it is a defect, and it also hides what the attack would have done;
* its session was closed during the scan, or too few protected endpoints answered correctly: such
  a scan looks green without having tested anything;
* the active scan did not finish.

Only a summary without requests, answers or evidence is kept: the repository is public.
"""

import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import struct
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

SITE = "http://localhost:8080"
WORK = Path(tempfile.mkdtemp(prefix="zap-"))
REPORTS = Path("/reports")
ACCESS_LOG = Path("/run-data/access.log")
BOGOTA = timezone(timedelta(hours=-5))

# Excluded on purpose: they would close the session of the scan, create or replace whole databases,
# or need the AI provider (off here).
EXCLUDED = re.compile(
    r"^/api/(auth/logout/|backups/|chatbot/proposal/)|^/api/price-history/imports/$"
)
# Protected operations that must have answered 2xx at least once. Measured: 59 of 59. The margin is
# small on purpose: when it fails, fix the data or the examples below instead of lowering it (the
# summary lists what was not reached).
MIN_PROTECTED = 55
MAX_ACTIVE_MINUTES = 60


# --- API -----------------------------------------------------------------------------------------


def call(method: str, path: str, body: object = None, token: str = "") -> dict:
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(f"{SITE}{path}", data, headers, method=method)
    # The address is the constant SITE of the disposable environment.
    with urllib.request.urlopen(request, timeout=60) as response:  # nosec B310
        raw = response.read()
    return json.loads(raw) if raw else {}


def totp(key: str) -> str:
    """The 6-digit code of an authenticator app (RFC 6238, which uses HMAC-SHA1)."""
    secret = base64.b32decode(key + "=" * (-len(key) % 8))
    digest = hmac.new(secret, struct.pack(">Q", int(time.time()) // 30), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    value = struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF
    return f"{value % 1_000_000:06d}"


def sign_in() -> str:
    account = json.loads(Path("/run-data/account.json").read_text("utf-8"))
    challenge = call("POST", "/api/auth/login/", account)
    if challenge["step"] != "ENROLL_AUTHENTICATOR":
        sys.exit("This environment was already used. Start from an empty one (down -v).")
    pre_auth = {"pre_auth_token": challenge["pre_auth_token"]}
    key = call("POST", "/api/auth/enrollment/", pre_auth)["secret"]
    body = {**pre_auth, "code": totp(key)}
    return call("POST", "/api/auth/enrollment/confirm/", body)["access_token"]


# --- Synthetic data ------------------------------------------------------------------------------


def prepare_data(token: str) -> tuple[dict, dict, dict]:
    """Returns the ids for the parameters of the URLs, other ids for some operations (an action
    that changes the state of a record would make the following ones fail: each has its own) and
    an example body per operation."""
    dispatch = (datetime.now(BOGOTA) + timedelta(days=20)).date().isoformat()
    today = datetime.now(BOGOTA).date().isoformat()

    def post(path: str, body: object = None) -> dict:
        return call("POST", path, body, token)

    product_body = {"code": "ZAP-1", "name": "Silla de prueba", "unit_of_measure": "Unidad"}
    customer_body = {
        "customer_type": "LEGAL_ENTITY",
        "tax_id": "800197268-4",
        "name": "Colegio de prueba",
        "address": "Calle 1 # 2-3",
        "primary_phone": "6010000000",
        "email": "compras@example.com",
    }
    user_body = {
        "full_name": "Operario de prueba",
        "email": "operario@example.com",
        "job_title": "Operario",
        "role": "OPERATOR",
        "generate_password": True,
    }
    product = post("/api/products/", product_body)
    customer = post("/api/customers/", customer_body)
    # Another account, never the one of the scan: changing that one would close its session.
    user = post("/api/users/", user_body)
    post(f"/api/customers/{customer['id']}/notes/", {"content": "Nota de prueba"})
    post(f"/api/customers/{customer['id']}/notes/", {"content": "Nota para eliminar"})
    notes = call("GET", f"/api/customers/{customer['id']}/notes/", token=token)["results"]
    # For activate and deactivate: they start inactive.
    toggled = {
        "product_id": post("/api/products/", {**product_body, "code": "ZAP-T"})["id"],
        "customer_id": post("/api/customers/", {**customer_body, "tax_id": "830012345-9"})["id"],
        "user_id": post("/api/users/", {**user_body, "email": "alterno@example.com"})["id"],
    }
    for name, identifier in toggled.items():
        post(f"/api/{name.removesuffix('_id')}s/{identifier}/deactivate/")

    items = [{"product_id": product["id"], "quantity": 40}]
    request_body = {
        "full_name": "Solicitante de prueba",
        "email": "solicitante@example.com",
        "phone": "300 000 0000",
        "data_consent": True,
        "items": items,
    }

    def requested() -> tuple[str, dict]:
        quotation = call("POST", "/api/chatbot/quotations/", request_body)["id"]
        detail = call("GET", f"/api/quotations/{quotation}/", token=token)
        prices = [{"item_id": i["id"], "final_unit_price": "150000"} for i in detail["items"]]
        return quotation, {"prices": prices, "dispatch_date": dispatch}

    def approved() -> str:
        quotation, body = requested()
        post(f"/api/quotations/{quotation}/approve/", body)
        return quotation

    def work_order() -> str:
        body = {"quotation_id": approved(), "customer_id": customer["id"]}
        return post("/api/work-orders/", body)["id"]

    exported = work_order()
    batch = post("/api/accounting-export/batches/", {"work_order_ids": [exported]})
    to_approve, approval = requested()
    pending_order = work_order()
    available = approved()
    quotation = call("POST", "/api/chatbot/quotations/", request_body)
    imports = call("GET", "/api/price-history/imports/", token=token)["results"]
    samples_path = f"/api/price-history/imports/{imports[0]['id']}/samples/"
    samples = call("GET", samples_path, token=token)["results"]
    sample_body = {"product_id": product["id"], "quantity": 40, "unit_price": "150000"}
    call("PATCH", f"/api/price-history/samples/{samples[0]['id']}/", sample_body, token)
    entries = call("GET", "/api/audit-log/", token=token)["results"]

    ids = {
        "product_id": product["id"],
        "customer_id": customer["id"],
        "note_id": notes[0]["id"],
        "tax_id": customer["tax_id"],
        "user_id": user["id"],
        "quotation_id": quotation["id"],
        "work_order_id": pending_order,
        "batch_id": batch["id"],
        "sample_id": samples[0]["id"],
        "entry_id": entries[0]["id"],
    }
    other_ids = {
        "delete /api/customers/{customer_id}/notes/{note_id}/": {"note_id": notes[1]["id"]},
        "get /api/price-history/imports/{batch_id}/": {"batch_id": imports[0]["id"]},
        "get /api/price-history/imports/{batch_id}/samples/": {"batch_id": imports[0]["id"]},
        "post /api/price-history/samples/{sample_id}/discard/": {"sample_id": samples[1]["id"]},
        "post /api/quotations/{quotation_id}/approve/": {"quotation_id": to_approve},
        "post /api/quotations/{quotation_id}/reject/": {"quotation_id": requested()[0]},
        "post /api/work-orders/{work_order_id}/cancel/": {"work_order_id": work_order()},
        "post /api/work-orders/{work_order_id}/reconcile/": {"work_order_id": exported},
    }
    for name in toggled:
        for action in ("activate", "deactivate"):
            path = f"/api/{name.removesuffix('_id')}s/{{{name}}}/{action}/"
            other_ids[f"post {path}"] = toggled
    key = {"key": quotation["access_key"]}
    contact = {k: customer_body[k] for k in ("name", "address", "primary_phone", "email")}
    examples = {
        "post /api/products/": {**product_body, "code": "ZAP-2"},
        "patch /api/products/{product_id}/": {
            k: product_body[k] for k in ("name", "unit_of_measure")
        },
        "post /api/customers/": {**customer_body, "tax_id": "900123456-8"},
        "patch /api/customers/{customer_id}/": contact,
        "post /api/customers/{customer_id}/notes/": {"content": "Otra nota"},
        "patch /api/customers/{customer_id}/notes/{note_id}/": {"content": "Nota corregida"},
        "post /api/users/": {**user_body, "email": "otro@example.com"},
        "patch /api/users/{user_id}/": {
            k: user_body[k] for k in ("full_name", "job_title", "role")
        },
        "post /api/users/{user_id}/password/": {"generate_password": True},
        "post /api/chatbot/estimate/": {"items": items},
        "post /api/chatbot/quotations/": request_body,
        "post /api/chatbot/quotations/{quotation_id}/pdf/": key,
        "post /api/chatbot/quotations/{quotation_id}/email/": key,
        "post /api/accounting-export/batches/": {"work_order_ids": [work_order()]},
        "post /api/quotations/{quotation_id}/approve/": approval,
        "post /api/quotations/{quotation_id}/reject/": {"reason": "Motivo de prueba"},
        "post /api/work-orders/{work_order_id}/cancel/": {"reason": "Motivo de prueba"},
        "post /api/quotations/{quotation_id}/modify/": {
            "items": [{**items[0], "final_unit_price": "150000"}],
            "reason": "Cambio de prueba",
            "commercial_terms": "Pago a 30 dias",
            "dispatch_date": dispatch,
        },
        "post /api/quotations/{quotation_id}/customer/": {"customer_id": customer["id"]},
        "post /api/work-orders/": {"quotation_id": available, "customer_id": customer["id"]},
        "patch /api/work-orders/{work_order_id}/": {
            "customer_id": customer["id"],
            "items": items,
            "agreed_delivery_date": dispatch,
        },
        "post /api/work-orders/{work_order_id}/reconcile/": {"actual_dispatch_date": today},
        "patch /api/price-history/samples/{sample_id}/": sample_body,
        "post /api/price-history/samples/{sample_id}/confirm/": sample_body,
        "post /api/auth/login/": {
            "email": "nadie@example.com",
            # An unknown account: only an invalid value for the login form.
            "password": secrets.token_urlsafe(12),
        },
    }
    return ids, other_ids, examples


# Filters that the schema describes as free text but only accept known values.
FILTERS = {"action": "CREATED", "entity_type": "Product", "result": "SUCCESS", "year": 2026}


def example_schema(value: object) -> dict:
    """ZAP builds the bodies from the examples of each field, not from the one of the whole body."""
    if isinstance(value, dict):
        fields = {name: example_schema(field) for name, field in value.items()}
        return {"type": "object", "properties": fields, "required": list(value)}
    if isinstance(value, list):
        return {"type": "array", "items": example_schema(value[0])}
    if isinstance(value, bool):
        return {"type": "boolean", "enum": [value], "example": value}
    return {"type": "integer" if isinstance(value, int) else "string", "example": value}


def parameter_example(parameter: dict, ids: dict, schema: dict) -> object:
    """A valid value. ZAP's own ones (e.g. "status") are invalid: the API would answer 400 before
    reaching the code and the queries that matter."""
    if parameter["in"] == "path":
        return ids[parameter["name"]]
    if parameter["name"] in FILTERS:
        return FILTERS[parameter["name"]]
    kind = parameter["schema"]
    for option in (kind, *kind.get("allOf", []), *kind.get("oneOf", [])):
        if "$ref" in option:
            option = schema["components"]["schemas"][option["$ref"].rsplit("/", 1)[1]]
        if option.get("enum"):
            return option["enum"][0]
    if kind.get("format") == "date":
        return datetime.now(BOGOTA).date().isoformat()
    if kind.get("format") == "uuid":
        return ids["user_id"]
    if kind.get("type") in ("integer", "number") or kind.get("format") in ("decimal", "double"):
        return 1
    return "1"


def prepare_schema(ids: dict, other_ids: dict, examples: dict) -> dict:
    """The schema for ZAP: without the excluded operations, with real ids and examples."""
    schema = call("GET", "/api/schema/?format=json")
    schema["servers"] = [{"url": SITE}]
    unknown = {*examples, *other_ids}
    for path in list(schema["paths"]):
        if EXCLUDED.search(path):
            del schema["paths"][path]
            continue
        for method, operation in schema["paths"][path].items():
            name = f"{method} {path}"
            unknown.discard(name)
            own_ids = {**ids, **other_ids.get(name, {})}
            for parameter in operation.get("parameters", []):
                parameter["example"] = parameter_example(parameter, own_ids, schema)
            if name in examples:
                operation["requestBody"]["content"] = {
                    "application/json": {"schema": example_schema(examples[name])}
                }
            elif "requestBody" in operation:
                content = operation["requestBody"]["content"]
                if "application/json" in content:
                    json_only = {"application/json": content["application/json"]}
                    operation["requestBody"]["content"] = json_only
    if unknown:
        sys.exit(f"These operations no longer match the schema: {sorted(unknown)}")
    return schema


# --- ZAP -----------------------------------------------------------------------------------------


def build_plan(active: bool) -> dict:
    """ZAP Automation Framework plan (JSON is valid YAML)."""
    context = {
        "name": "imsi",
        "urls": [SITE],
        "includePaths": [f"{SITE}/.*"],
        "excludePaths": [
            f"{SITE}/api/auth/logout/.*",
            f"{SITE}/api/backups/.*",
            f"{SITE}/api/chatbot/proposal/.*",
            f"{SITE}/api/price-history/imports/",
        ],
    }
    pages = ("/", "/login", "/cotizar", "/api/docs/", "/does-not-exist")
    jobs = [
        {"type": "passiveScan-config", "parameters": {"scanOnlyInScope": True}},
        {
            "type": "openapi",
            "parameters": {
                "apiFile": str(WORK / "openapi.json"),
                "targetUrl": SITE,
                "context": "imsi",
            },
        },
        {
            "type": "requestor",
            "requests": [{"url": f"{SITE}{page}", "method": "GET"} for page in pages],
        },
        {"type": "spider", "parameters": {"context": "imsi", "url": SITE, "maxDuration": 2}},
        {"type": "passiveScan-wait", "parameters": {"maxDuration": 10}},
    ]
    if active:
        jobs += [
            {
                "type": "activeScan",
                "parameters": {"context": "imsi", "maxScanDurationInMins": MAX_ACTIVE_MINUTES},
            },
            {"type": "passiveScan-wait", "parameters": {"maxDuration": 10}},
        ]
    jobs.append(
        {
            "type": "report",
            "parameters": {
                "template": "traditional-json",
                "reportDir": str(WORK),
                "reportFile": "zap.json",
            },
        }
    )
    parameters = {"failOnError": True, "failOnWarning": False, "progressToStdout": True}
    return {"env": {"contexts": [context], "parameters": parameters}, "jobs": jobs}


def run_zap(plan: Path, token: str) -> float:
    environment = {
        **os.environ,
        "ZAP_AUTH_HEADER_VALUE": f"Bearer {token}",
        "ZAP_AUTH_HEADER_SITE": "localhost",
    }
    started = time.time()
    # "-silent": no update checks, so every run uses the rules of this image.
    # ZAP's own proxy cannot use 8080: nginx has it in the shared network.
    command = ["/zap/zap.sh", "-cmd", "-silent", "-port", "8090", "-autorun", str(plan)]
    code = subprocess.run(command, env=environment, check=False).returncode  # nosec B603
    if code != 0 or not (WORK / "zap.json").exists():
        sys.exit(f"ZAP could not complete its plan (exit code {code}).")
    return (time.time() - started) / 60


# --- Checks and summary --------------------------------------------------------------------------


def reached(schema: dict) -> tuple[set[str], Counter]:
    """Protected operations that answered 2xx to ZAP, and every status code, from nginx's log."""
    patterns = []
    for path, operations in schema["paths"].items():
        pattern = re.compile("^" + re.sub(r"\\\{\w+\\\}", "[^/]+", re.escape(path)) + "$")
        for method, operation in operations.items():
            if operation.get("security"):
                patterns.append((method.upper(), pattern, f"{method.upper()} {path}"))
    found: set[str] = set()
    codes: Counter = Counter()
    for line in ACCESS_LOG.read_text("utf-8", errors="replace").splitlines():
        match = re.fullmatch(r"(\w+) (\S*) (\d{3})", line)
        if not match or not match[2].startswith("/api/"):
            continue
        codes[match[3]] += 1
        if match[3].startswith("2"):
            path = match[2].split("?")[0]
            found |= {n for method, p, n in patterns if method == match[1] and p.match(path)}
    return found, codes


def not_accepted(report: dict, exceptions: list[dict]) -> list[str]:
    """High risk alerts, one by one. An exception only covers one rule in one operation and
    the parameters it names: accepting a whole rule would also hide a real problem elsewhere."""
    accepted = {
        (e["rule"], e["place"], name) for e in exceptions if e["reason"] for name in e["parameters"]
    }
    found = set()
    for site in report["site"]:
        for alert in site["alerts"]:
            if alert["riskcode"] != "3":
                continue
            if int(alert["count"]) > len(alert["instances"]):
                # The report does not list them all: they cannot be compared with the exceptions.
                found.add(f"{alert['name']}: {alert['count']} (not all of them are listed)")
            for item in alert["instances"]:
                place = f"{item['method']} {item['uri'].split('?')[0].replace(SITE, '')}"
                if (alert["pluginid"], place, item["param"]) not in accepted:
                    found.add(f"{alert['name']} in {place} ({item['param']})")
    return sorted(found)


def alerts_of(report: dict) -> list[dict]:
    alerts = []
    for site in report["site"]:
        for alert in site["alerts"]:
            places = {f"{i['method']} {i['uri'].split('?')[0]}" for i in alert["instances"]}
            alerts.append(
                {
                    "rule": alert["pluginid"],
                    "name": alert["name"],
                    "risk": alert["riskdesc"].split(" ")[0],
                    "cwe": alert.get("cweid", ""),
                    "count": int(alert["count"]),
                    "parameters": sorted({i["param"] for i in alert["instances"] if i["param"]})[
                        :10
                    ],
                    "examples": sorted(p.replace(SITE, "") for p in places)[:5],
                }
            )
    return sorted(alerts, key=lambda a: ["High", "Medium", "Low", "Informational"].index(a["risk"]))


def main(mode: str) -> None:
    if mode not in ("passive", "active"):
        sys.exit("Usage: scan.py passive|active")
    token = sign_in()
    schema = prepare_schema(*prepare_data(token))
    (WORK / "openapi.json").write_text(json.dumps(schema), "utf-8")
    plan = WORK / "plan.yaml"
    plan.write_text(json.dumps(build_plan(mode == "active")), "utf-8")
    # Only ZAP's own requests count below.
    ACCESS_LOG.write_text("", "utf-8")

    minutes = run_zap(plan, token)

    operations, codes = reached(schema)
    report = json.loads((WORK / "zap.json").read_text("utf-8"))
    alerts = alerts_of(report)
    exceptions = json.loads((Path(__file__).parent / "exceptions.json").read_text("utf-8"))
    failures = [f"high risk: {alert}" for alert in not_accepted(report, exceptions)]
    try:
        call("GET", "/api/auth/me/", token=token)
    except urllib.error.HTTPError as error:
        failures.append(f"the session of the scan was closed (HTTP {error.code})")
    server_errors = sum(count for code, count in codes.items() if code.startswith("5"))
    if server_errors:
        failures.append(f"{server_errors} server errors (5xx); see the backend log")
    if len(operations) < MIN_PROTECTED:
        failures.append(
            f"only {len(operations)} protected operations answered correctly "
            f"(at least {MIN_PROTECTED} expected)"
        )
    if mode == "active" and minutes >= MAX_ACTIVE_MINUTES:
        failures.append(f"the active scan did not finish in {MAX_ACTIVE_MINUTES} minutes")

    expected = {
        f"{method.upper()} {path}"
        for path, methods in schema["paths"].items()
        for method, operation in methods.items()
        if operation.get("security")
    }
    summary = {
        "mode": mode,
        "minutes": round(minutes, 1),
        "requests": sum(codes.values()),
        "status_codes": dict(sorted(codes.items())),
        "protected_operations_reached": f"{len(operations)} of {len(expected)}",
        "protected_operations_not_reached": sorted(expected - operations),
        "server_errors": server_errors,
        "failures": failures,
        "alerts": alerts,
    }
    (REPORTS / f"zap-{mode}.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), "utf-8"
    )
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    risks = Counter(alert["risk"] for alert in alerts)
    result = "✅ passed (a high alert can only be a written exception)"
    if failures:
        result = "❌ FAILED: " + "; ".join(failures[:10])
    (REPORTS / f"4-zap-{mode}.md").write_text(
        f"- **Running system (OWASP ZAP, {mode}):** {result}. "
        f"{summary['requests']} requests in {summary['minutes']} min; "
        f"{summary['protected_operations_reached']} protected operations reached; "
        f"alerts: {risks['High']} high, {risks['Medium']} medium, {risks['Low']} low, "
        f"{risks['Informational']} informational.\n",
        "utf-8",
    )
    if failures:
        sys.exit("FAILED: " + "; ".join(failures))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "passive")
