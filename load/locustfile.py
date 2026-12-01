"""Simulated people that use IMSI (phase 5 of docs/testing/test-plan.md). See load/README.md.

SCENARIO  smoke      20 employees and 5 requesters (every push)
          normal     20 employees (NFR-02-01)
          assistant  50 requesters with the assistant + 20 employees (NFR-02-02)
          growth     1,000 requesters + 20 employees (NFR-07-01)
          stress     more and more requesters until IMSI fails, and then its recovery
MINUTES   measured time, after everybody has arrived (except stress)
ENFORCE   1 = the limits of NFR-02-01 and NFR-02-02 make the run fail

Every answer is checked (status and content), and the run also fails when it would prove nothing:
missing users, almost no activity or a saturated Locust. /reports/<scenario>-created.json has what
IMSI confirmed to the users: verify.py compares it with the database.
"""

import base64
import hashlib
import hmac
import json
import math
import os
import random
import struct
import threading
import time
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

import gevent
from locust import FastHttpUser, LoadTestShape, between, events, task

SCENARIO = os.environ.get("SCENARIO", "smoke")
MINUTES = float(os.environ.get("MINUTES", "1"))
ENFORCE = os.environ.get("ENFORCE") == "1"
SITE = "http://web:8080"  # only exists inside docker-compose.load.yml
BOGOTA = timezone(timedelta(hours=-5))

#          employees, requesters, arrivals per second, pause between steps (s)
SCENARIOS = {
    "smoke": (20, 5, 5, (2, 6)),
    "normal": (20, 0, 2, (2, 6)),
    "assistant": (20, 50, 5, (2, 6)),
    "growth": (20, 1000, 20, (20, 60)),
    "stress": (10, 0, 50, (1, 3)),  # the requesters come from StressShape
    "queries": (1, 0, 1, (0, 0)),  # only the Reader
}
EMPLOYEES, REQUESTERS, ARRIVALS, PAUSE = SCENARIOS[SCENARIO]

PAGE_LIMIT_MS = 2000  # NFR-02-01: 95 % of the requests
AI_LIMIT_MS = 3000  # NFR-02-02: each answer of the AI
PDF_LIMIT_MS = 3000  # NFR-02-02: each PDF
AI = "Assistant: AI proposal"
PDF = "Assistant: PDF"

created: dict[str, list[str]] = {"quotations": [], "approved": [], "work_orders": []}


# --- Measurements --------------------------------------------------------------------------------


class Recorder:
    """Exact times (Locust's own percentiles are rounded), only once everybody has arrived."""

    def __init__(self) -> None:
        self.samples: list[tuple[float, str, float, bool]] = []  # when, name, ms, ok
        self.errors: dict[str, int] = defaultdict(int)
        self.started: float | None = None
        self.max_users = 0
        self.cpu_warning = False

    def add(self, name: str, milliseconds: float, error: object) -> None:
        if error:
            self.errors[f"{name}: {str(error)[:160]}"] += 1  # also during the arrival
        if self.started is not None:
            self.samples.append((time.time(), name, milliseconds, not error))

    def window(self, seconds: float) -> list[tuple[float, str, float, bool]]:
        limit = time.time() - seconds
        recent = []
        for sample in reversed(self.samples):
            if sample[0] < limit:
                break
            recent.append(sample)
        return recent


recorder = Recorder()


def percentile(values: list[float], percent: float) -> float:
    """Nearest rank: the real time of one request."""
    ordered = sorted(values)
    return ordered[math.ceil(len(ordered) * percent / 100) - 1] if ordered else 0.0


def describe(samples: list[tuple[float, str, float, bool]], limit_ms: float) -> dict:
    times = [s[2] for s in samples]
    within = sum(1 for s in samples if s[2] <= limit_ms and s[3])
    return {
        "requests": len(samples),
        "errors": sum(1 for s in samples if not s[3]),
        "p50_ms": round(percentile(times, 50)),
        "p95_ms": round(percentile(times, 95)),
        "p99_ms": round(percentile(times, 99)),
        "max_ms": round(max(times, default=0)),
        "limit_ms": limit_ms,
        "within_limit_percent": round(100 * within / len(samples), 2) if samples else 0.0,
    }


@events.request.add_listener
def on_request(name, response_time, exception, **_):
    if not name.startswith("setup"):
        recorder.add(name, response_time, exception)
    elif exception:
        recorder.errors[f"{name}: {str(exception)[:160]}"] += 1


@events.user_error.add_listener
def on_user_error(user_instance, exception, **_):
    # An error in this file: that user stopped doing what it should.
    recorder.errors[f"user error: {type(exception).__name__}: {str(exception)[:160]}"] += 1


# --- Users ---------------------------------------------------------------------------------------


class SimulatedUser(FastHttpUser):
    abstract = True
    host = SITE
    wait_time = between(*PAUSE)
    connection_timeout = 60
    network_timeout = 60
    token = ""

    def call(self, name, path, check, method="GET", body=None, expected=(200,)):
        """One request whose answer is checked. Returns its JSON (or its bytes), or None."""
        headers = {"Authorization": f"Bearer {self.token}"} if self.token else {}
        with self.client.request(
            method, path, name=name, json=body, headers=headers, catch_response=True
        ) as response:
            if response.status_code not in expected:
                detail = (response.text or "")[:100]
                response.failure(f"HTTP {response.status_code} {response.error or ''} {detail}")
                return None
            kind = response.headers.get("Content-Type") or ""
            try:
                content = response.json() if "json" in kind else response.content
                valid = check(content)
            except (ValueError, KeyError, TypeError, IndexError) as error:
                valid, content = False, None
                response.failure(f"unexpected content: {type(error).__name__}")
            else:
                if valid:
                    response.success()  # Locust counts an expected 409 as an error otherwise
                else:
                    response.failure("unexpected content")
            return content if valid else None


def totp(key: str, step: int) -> str:
    secret = base64.b32decode(key + "=" * (-len(key) % 8))
    digest = hmac.new(secret, struct.pack(">Q", step), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    value = struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF
    return f"{value % 1_000_000:06d}"


def has_results(content) -> bool:
    return len(content["results"]) > 0 and content["count"] >= len(content["results"])


def is_page(content) -> bool:
    return isinstance(content["results"], list) and len(content["results"]) <= 50


class Employee(SimulatedUser):
    """Looks at the screens of their role and sometimes approves or generates a work order."""

    abstract = SCENARIO == "queries"
    fixed_count = EMPLOYEES
    accounts = None
    lock = threading.Lock()

    def on_start(self):
        with Employee.lock:
            if Employee.accounts is None:
                path = Path("/run-data/load-accounts.json")
                Employee.accounts = json.loads(path.read_text("utf-8"))
                if SCENARIO == "queries":  # the Reader opens every screen
                    Employee.accounts = [a for a in Employee.accounts if a["role"] == "ADMIN"]
            account = Employee.accounts.pop()
        self.role = account["role"]
        credentials = {"email": account["email"], "password": account["password"]}
        login = self.call(
            "setup: login", "/api/auth/login/", lambda c: c["pre_auth_token"], "POST", credentials
        )
        pre_auth = {"pre_auth_token": login["pre_auth_token"]}
        path = "/api/auth/enrollment/"
        key = self.call("setup: enrollment", path, lambda c: c["secret"], "POST", pre_auth)
        code = totp(key["secret"], int(time.time()) // 30)
        self.open_session("setup: code", path + "confirm/", {**pre_auth, "code": code})
        self.quotations, self.orders, self.customers = [], [], []

    def open_session(self, name, path, body=None):
        session = self.call(name, path, lambda c: c["access_token"], "POST", body)
        self.token = session["access_token"]
        self.renew_at = time.time() + 270  # the token lasts 5 minutes

    def see(self, name, path, check, **options):
        if time.time() > self.renew_at:
            self.token = ""
            self.open_session("Employee: renew the session", "/api/auth/refresh/")
        return self.call(f"Employee: {name}", path, check, **options)

    def remember(self, page, attribute, field="id"):
        if page:
            setattr(self, attribute, [item[field] for item in page["results"]])

    @property
    def is_admin(self):
        return self.role == "ADMIN"

    @task(4)
    def home(self):
        self.see("home", "/api/reports/dashboard/", lambda c: c["pending_export"] is not None)

    @task(4)
    def quotations(self):
        if self.is_admin:
            number = random.randint(1, 5)
            path = f"/api/quotations/?page={number}&page_size=20"
            self.remember(self.see("quotations", path, has_results), "quotations")

    @task(2)
    def search_quotations(self):
        if self.is_admin:
            contact = f"solicitante{random.randint(1, 900)}@example.com"
            path = random.choice(
                [
                    f"/api/quotations/?contact={contact}",
                    "/api/quotations/?status=APPROVED",
                    f"/api/quotations/?product=CARGA-0{random.randint(10, 50)}",
                ]
            )
            self.see("search quotations", path, has_results)

    @task(3)
    def quotation(self):
        if self.is_admin and self.quotations:
            identifier = random.choice(self.quotations)
            path = f"/api/quotations/{identifier}/"
            self.see("quotation", path, lambda c: c["id"] == identifier and c["items"])

    @task(3)
    def list_customers(self):
        path = random.choice(
            [
                f"/api/customers/?page={random.randint(1, 5)}",
                f"/api/customers/?name=prueba {random.randint(1, 99)}",
            ]
        )
        self.remember(self.see("customers", path, has_results), "customers", "tax_id")

    @task(2)
    def customer(self):
        if self.customers:
            tax_id = random.choice(self.customers)
            path = f"/api/customers/by-tax-id/{tax_id}/"
            profile = self.see("customer", path, lambda c: c["tax_id"] == tax_id)
            if profile:
                kind = random.choice(["QUOTATION", "WORK_ORDER"])
                path = f"/api/customers/{profile['id']}/history/?type={kind}"
                self.see("customer history", path, is_page)

    @task(2)
    def catalog(self):
        self.see("catalog", "/api/products/?name=prueba", has_results)

    @task(3)
    def work_orders(self):
        path = random.choice(
            [
                f"/api/work-orders/?page={random.randint(1, 5)}",
                "/api/work-orders/?status=RECONCILED",
                f"/api/work-orders/?customer=prueba {random.randint(1, 9)}",
            ]
        )
        self.remember(self.see("work orders", path, has_results), "orders")

    @task(2)
    def work_order(self):
        if self.orders:
            identifier = random.choice(self.orders)
            path = f"/api/work-orders/{identifier}/"
            self.see("work order", path, lambda c: c["id"] == identifier)

    @task(2)
    def export_queue(self):
        self.see("export queue", "/api/accounting-export/queue/", has_results)

    @task(1)
    def weekly_report(self):
        if self.is_admin:
            path = "/api/reports/weekly/"
            self.see("weekly report", path, lambda c: c["received"] >= 0)

    @task(2)
    def activity_log(self):
        if self.is_admin:
            week_ago = (datetime.now(BOGOTA) - timedelta(days=7)).date().isoformat()
            path = random.choice(
                [
                    f"/api/audit-log/?occurred_from={week_ago}",  # as the screen opens
                    f"/api/audit-log/?occurred_from={week_ago}&text=COT-",
                ]
            )
            self.see("activity log", path, has_results)

    @task(1)
    def approve(self):
        if not self.is_admin:
            return
        quotation = request_quotation(self, "Employee: new quotation")
        if not quotation:
            return
        path = f"/api/quotations/{quotation['id']}/"
        detail = self.see("quotation", path, lambda c: c["status"] == "PENDING_REVIEW")
        if detail:
            body = {
                "prices": [
                    {"item_id": i["id"], "final_unit_price": "150000"} for i in detail["items"]
                ],
                "dispatch_date": future_date(),
            }
            approved = self.see(
                "approve",
                f"{path}approve/",
                lambda c: c["status"] == "APPROVED",
                method="POST",
                body=body,
            )
            if approved:
                created["approved"].append(quotation["number"])

    @task(2)
    def generate_work_order(self):
        path = "/api/work-orders/available-quotations/"
        available = self.see("available quotations", path, has_results)
        customers = self.see("customers", "/api/customers/?page=1", has_results)
        if available and customers:
            quotation = random.choice(available["results"])
            body = {"quotation_id": quotation["id"], "agreed_delivery_date": future_date()}
            if not quotation["customer_id"]:
                body["customer_id"] = customers["results"][0]["id"]
            # 409: another employee generated it first. IMSI must not create two.
            order = self.see(
                "generate work order",
                "/api/work-orders/",
                lambda c: c.get("number") or c.get("code") == "ACTIVE_WORK_ORDER_EXISTS",
                method="POST",
                body=body,
                expected=(201, 409),
            )
            if order and "number" in order:
                created["work_orders"].append(order["number"])


def future_date() -> str:
    return (datetime.now(BOGOTA) + timedelta(days=20)).date().isoformat()


def request_quotation(user: SimulatedUser, name: str, items=None):
    if items is None:
        path = "/api/chatbot/catalog/?page_size=50"
        page = user.call("setup: products", path, has_results)
        if not page:
            return None
        items = [{"product_id": p["id"], "quantity": 10} for p in random.sample(page["results"], 2)]
    body = {
        "full_name": "Solicitante de carga",
        "email": f"carga{random.randint(1, 10**9)}@example.com",
        "phone": "300 000 0000",
        "data_consent": True,
        "items": items,
    }
    path = "/api/chatbot/quotations/"
    quotation = user.call(
        name, path, lambda c: c["number"] and c["access_key"], "POST", body, (201,)
    )
    if quotation:
        created["quotations"].append(quotation["number"])
    return quotation


class Reader(Employee):
    """Volume (NFR-07-02): one person alone, one request after another, so each time is what that
    query costs. Run it with few rows and with millions and compare them."""

    abstract = SCENARIO != "queries"
    fixed_count = 1

    def __init__(self, *arguments, **options):
        super().__init__(*arguments, **options)
        self.tasks = [Reader.everything]

    def read(self, name, path, check=is_page):
        return self.see(name, path, check)

    def everything(self):
        today = datetime.now(BOGOTA).date()
        week_ago = (today - timedelta(days=7)).isoformat()
        month_ago = (today - timedelta(days=30)).isoformat()
        nobody = "no existe nadie asi"  # the worst case: it has to look at every row
        self.read("home", "/api/reports/dashboard/", lambda c: c["pending_export"] is not None)
        self.read("weekly report", "/api/reports/weekly/", lambda c: c["received"] >= 0)
        self.read("weekly report, last week", f"/api/reports/weekly/?week={week_ago}", bool)
        self.read("catalog", "/api/products/?name=prueba", has_results)

        path = "/api/quotations/"
        page = self.read("quotations", path, has_results)
        if not page:
            return
        self.read("quotations, last page", f"{path}?page={page['total_pages']}", has_results)
        self.read("quotations, status", f"{path}?status=APPROVED", has_results)
        self.read("quotations, pending", f"{path}?status=PENDING_REVIEW", has_results)
        self.read("quotations, dates", f"{path}?issued_from={month_ago}&issued_to={today}")
        email = f"solicitante{random.randint(1, 900)}@example.com"
        self.read("quotations, contact", f"{path}?contact={email}", has_results)
        self.read("quotations, contact not found", f"{path}?contact={nobody}")
        product = f"CARGA-0{random.randint(10, 50)}"
        self.read("quotations, product", f"{path}?product={product}", has_results)
        self.read("quotations, product not found", f"{path}?product={nobody}")
        self.read("quotations, amount", f"{path}?total_min=1000000&total_max=9000000")
        pending = self.read("quotations, pending", f"{path}?status=PENDING_REVIEW", has_results)
        # A pending one also calculates the suggested dispatch date.
        identifier = random.choice(pending["results"] if pending else page["results"])["id"]
        self.read("quotation", f"{path}{identifier}/", lambda c: c["id"] == identifier)

        path = "/api/customers/"
        page = self.read("customers", path, has_results)
        self.read("customers, name", f"{path}?name=prueba {random.randint(1, 99)}", has_results)
        self.read("customers, name not found", f"{path}?name={nobody}")
        if page:
            self.read("customers, last page", f"{path}?page={page['total_pages']}", has_results)
            customer = random.choice(page["results"])
            tax_id = customer["tax_id"]
            self.read("customer", f"{path}by-tax-id/{tax_id}/", lambda c: c["tax_id"] == tax_id)
            for kind in ("QUOTATION", "WORK_ORDER"):
                self.read(f"history, {kind}", f"{path}{customer['id']}/history/?type={kind}")

        path = "/api/work-orders/"
        page = self.read("work orders", path, has_results)
        if page:
            self.read("work orders, last page", f"{path}?page={page['total_pages']}", has_results)
            order = random.choice(page["results"])
            number = order["number"]
            self.read("work orders, number", f"{path}?number={number}", has_results)
            self.read("work order", f"{path}{order['id']}/", lambda c: c["number"] == number)
        self.read("work orders, status", f"{path}?status=RECONCILED", has_results)
        self.read("work orders, quotation not found", f"{path}?quotation_number={nobody}")
        self.read("work orders, customer", f"{path}?customer=prueba {random.randint(1, 9)}")
        self.read("work orders, customer not found", f"{path}?customer={nobody}")
        self.read("work orders, product", f"{path}?product={product}")
        self.read("work orders, dates", f"{path}?agreed_from={month_ago}&agreed_to={today}")
        path += "available-quotations/"
        self.read("available quotations", path, has_results)
        self.read("available quotations, not found", f"{path}?search={nobody}")

        path = "/api/accounting-export/"
        self.read("export queue", f"{path}queue/", has_results)
        self.read("export queue, number", f"{path}queue/?number=OT-")
        self.read("export batches", f"{path}batches/")

        path = "/api/audit-log/"
        self.read("activity log, options", f"{path}options/", bool)
        self.read("activity log, week", f"{path}?occurred_from={week_ago}", has_results)
        self.read("activity log, week and text", f"{path}?occurred_from={week_ago}&text=COT-")
        self.read("activity log, everything", path, has_results)
        self.read("activity log, text not found", f"{path}?text={nobody}")
        self.read("activity log, type", f"{path}?entity_type=Quotation", has_results)

        self.read("new quotation (catalog)", "/api/chatbot/catalog/?search=prueba", has_results)
        request_quotation(self, "Employee: new quotation")


class Requester(SimulatedUser):
    """The public portal, step by step: half of them describe what they need to the AI."""

    fixed_count = REQUESTERS if SCENARIO != "stress" else 0

    @task
    def quote(self):
        name = "Assistant: options"
        self.call(name, "/api/chatbot/assistant/", lambda c: c["free_text_enabled"] is True)
        path = f"/api/chatbot/catalog/?search=prueba&page={random.randint(1, 4)}&page_size=12"
        page = self.call("Assistant: catalog", path, has_results)
        self.wait()
        if not page:
            return
        chosen = random.sample(page["results"], 2)
        items = [{"product_id": p["id"], "quantity": random.randint(1, 90)} for p in chosen]
        if random.random() < 0.5:
            text = {"description": "Necesito sillas y mesas para un salón de 35 estudiantes"}
            path = "/api/chatbot/proposal/"
            proposal = self.call(AI, path, lambda c: len(c["items"]) == 2, "POST", text)
            self.wait()
            if proposal:
                items = [
                    {"product_id": p["product_id"], "quantity": p["quantity"]}
                    for p in proposal["items"]
                ]
        path = "/api/chatbot/estimate/"
        name = "Assistant: estimate"
        self.call(name, path, lambda c: len(c["items"]) == 2, "POST", {"items": items})
        self.wait()
        quotation = request_quotation(self, "Assistant: request the quotation", items)
        self.wait()
        if quotation:
            path = f"/api/chatbot/quotations/{quotation['id']}/pdf/"
            body = {"key": quotation["access_key"]}
            self.call(PDF, path, lambda c: c.startswith(b"%PDF"), "POST", body)


# --- Who arrives and when ------------------------------------------------------------------------

stress = {"steps": [], "broken_at": None, "reason": "", "recovery": None}


class PeopleShape(LoadTestShape):
    """Everybody arrives, then the measured time starts."""

    abstract = SCENARIO == "stress"
    total = EMPLOYEES + REQUESTERS

    def tick(self):
        users = self.get_current_user_count()
        recorder.max_users = max(recorder.max_users, users)
        if recorder.started is None:
            # 10 extra seconds: the logins and the first requests are not "normal" activity.
            if users >= self.total:
                self.complete_at = getattr(self, "complete_at", self.get_run_time())
                if self.get_run_time() > self.complete_at + 10:
                    recorder.started = time.time()
            elif self.get_run_time() > 120 + self.total / ARRIVALS:
                return None  # they never arrived: the final checks fail
        elif time.time() - recorder.started > MINUTES * 60:
            return None
        return self.total, ARRIVALS


class StressShape(LoadTestShape):
    """More people every 30 s until IMSI fails, and then only 20 people for 90 s (recovery)."""

    abstract = SCENARIO != "stress"
    steps = (25, 50, 100, 150, 200, 300, 400, 600, 800, 1000, 1500, 2000)
    step_seconds = 30
    recovery_seconds = 90
    step = 0
    step_started = None
    recovery_started = None

    def tick(self):
        now = time.time()
        recorder.max_users = max(recorder.max_users, self.get_current_user_count())
        if self.recovery_started:
            if now - self.recovery_started > self.recovery_seconds:
                # Without the AI, like the steps: its answer takes 2 s even with nobody else.
                measured = [s for s in recorder.window(30) if s[1] != AI]
                stress["recovery"] = describe(measured, PAGE_LIMIT_MS)
                return None
            return 20, 200
        if recorder.started is None:
            recorder.started = now
            self.step_started = now
        if now - self.step_started > self.step_seconds:
            measured = [s for s in recorder.window(self.step_seconds * 2 / 3) if s[1] != AI]
            result = describe(measured, PAGE_LIMIT_MS)
            result["users"] = self.steps[self.step]
            result["per_second"] = round(len(measured) / (self.step_seconds * 2 / 3), 1)
            stress["steps"].append(result)
            error_rate = result["errors"] / max(1, result["requests"])
            if not measured or error_rate > 0.05 or result["p95_ms"] > 10_000:
                stress["broken_at"] = self.steps[self.step]
                stress["reason"] = (
                    f"{error_rate:.1%} errors, 95 % of the answers in {result['p95_ms']} ms"
                )
            if stress["broken_at"] or self.step == len(self.steps) - 1:
                self.recovery_started = now
                return 20, 200
            self.step += 1
            self.step_started = now
        return self.steps[self.step], 50


# --- Result --------------------------------------------------------------------------------------


@events.test_start.add_listener
def watch_locust(environment, **_):
    def watch():
        while environment.runner is not None:
            # Above 90 % of its processor, Locust itself would be what is slow.
            if getattr(environment.runner, "cpu_warning_emitted", False):
                recorder.cpu_warning = True
            gevent.sleep(1)

    gevent.spawn(watch)


@events.quitting.add_listener
def finish(environment, **_):
    samples = recorder.samples
    seconds = (samples[-1][0] - samples[0][0]) if len(samples) > 1 else 0
    groups = defaultdict(list)
    for sample in samples:
        groups[sample[1]].append(sample)
    limits = {AI: AI_LIMIT_MS, PDF: PDF_LIMIT_MS}
    employees = [s for s in samples if s[1].startswith("Employee")]
    assistant = [s for s in samples if s[1].startswith("Assistant") and s[1] not in limits]
    # What each group of the summary must reach, when it is enforced.
    summary = {
        "scenario": SCENARIO,
        "users": recorder.max_users,
        "measured_seconds": round(seconds),
        "requests_per_second": round(len(samples) / seconds, 1) if seconds else 0,
        "quotations_per_day": 0,
        "employees": describe(employees, PAGE_LIMIT_MS),
        "assistant": describe(assistant, PAGE_LIMIT_MS),
        "ai": describe(groups[AI], AI_LIMIT_MS),
        "pdf": describe(groups[PDF], PDF_LIMIT_MS),
        "by_request": {
            name: describe(found, limits.get(name, PAGE_LIMIT_MS))
            for name, found in sorted(groups.items())
        },
        "errors": dict(sorted(recorder.errors.items(), key=lambda e: -e[1])[:15]),
    }
    confirmed = sum(1 for s in samples if s[1].endswith("request the quotation") and s[3])
    if seconds:
        summary["quotations_per_day"] = round(confirmed / seconds * 86_400)

    failures = []
    if SCENARIO == "stress":
        summary["stress"] = stress
        recovery = stress["recovery"]
        if not stress["steps"] or not recovery or not recovery["requests"]:
            failures.append("the stress run did not finish")
        elif recovery["errors"] or recovery["p95_ms"] > PAGE_LIMIT_MS:
            failures.append(f"IMSI did not recover: {recovery}")
    else:
        total = EMPLOYEES + REQUESTERS
        if recorder.max_users < total:
            failures.append(f"only {recorder.max_users} of {total} users arrived")
        times = [len(found) for name, found in groups.items() if found and "renew" not in name]
        if SCENARIO == "queries" and (len(times) < 40 or min(times) < 3):
            failures.append("too few measurements of some query: more minutes are needed")
        # Each person: one request per pause (the longest one, plus 3 s of answer). Half is enough.
        expected = total * MINUTES * 60 / (PAUSE[1] + 3) / 2 if PAUSE[1] else 0
        if len(samples) < expected:
            failures.append(f"almost no activity: {len(samples)} requests, {expected:.0f} expected")
        # Not in "growth": there the errors are a measurement.
        if recorder.errors and SCENARIO != "growth":
            failures.append(f"{sum(recorder.errors.values())} errors")
    if recorder.cpu_warning:
        failures.append("Locust used its whole processor: the times are not reliable")
    if ENFORCE:
        pages = {"normal": ["employees"], "queries": []}.get(SCENARIO, ["employees", "assistant"])
        if SCENARIO == "queries":  # each of them, not all together
            for name, values in summary["by_request"].items():
                if values["within_limit_percent"] < 95:
                    failures.append(f"{name}: less than 95 % within 2 s")
        for name in pages:
            if summary[name]["within_limit_percent"] < 95:
                failures.append(f"NFR-02-01, {name}: less than 95 % within 2 s")
        if SCENARIO == "assistant":
            for name in ("ai", "pdf"):  # "each": all of them
                if summary[name]["within_limit_percent"] < 100:
                    failures.append(f"NFR-02-02, {name}: not all of them within 3 s")
    summary["failures"] = failures

    reports = Path("/reports")
    (reports / f"{SCENARIO}.json").write_text(json.dumps(summary, indent=2), "utf-8")
    (reports / f"{SCENARIO}-created.json").write_text(json.dumps(created), "utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k != "by_request"}, indent=2))
    for name, values in summary["by_request"].items():
        print(
            f"{name:<40} {values['requests']:>7} {values['p50_ms']:>6} {values['p95_ms']:>6} "
            f"{values['p99_ms']:>6} {values['max_ms']:>6} ms  {values['errors']} errors"
        )
    environment.process_exit_code = 1 if failures else 0
