"""Runs one load test from start to end (phase 5). Needs Python 3.12+ and Docker only.

    python load/run.py smoke
    python load/run.py normal --minutes 5 --enforce --screens
    python load/run.py normal --data millions --screens
    python load/run.py stress --server small

It always starts from an empty disposable system and removes it at the end (--keep keeps it). It
limits all IMSI to the chosen server, watches its processor and memory, runs Locust (and the browser
with --screens), checks the saved data, and writes load/reports/<name>.json and .md. Exit code 1 =
something failed.
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPORTS = ROOT / "load" / "reports"
COMPOSE = ["docker", "compose", "-f", "docker-compose.e2e.yml", "-f", "docker-compose.load.yml"]
IMSI = ("db", "redis", "backend", "worker", "web")

# Processors and memory of all IMSI together (the memory limits add up to less than the server).
SERVERS = {
    "reference": {  # 2 CPU, 4 GB
        "IMSI_CPUS": "0,1",
        "DB_MEMORY": "1536m",
        "BACKEND_MEMORY": "1152m",
        "WORKER_MEMORY": "768m",
        "REDIS_MEMORY": "256m",
        "WEB_MEMORY": "128m",
        "GUNICORN_WORKERS": "2",
    },
    "small": {  # 1 CPU, 1 GB
        "IMSI_CPUS": "0",
        "DB_MEMORY": "304m",
        "BACKEND_MEMORY": "320m",
        "WORKER_MEMORY": "272m",
        "REDIS_MEMORY": "64m",
        "WEB_MEMORY": "48m",
        "GUNICORN_WORKERS": "1",
    },
}
DATA = {
    "few": {"LOAD_QUOTATIONS": "1000", "LOAD_CUSTOMERS": "200", "LOAD_AUDIT": "1000"},
    "millions": {
        "LOAD_QUOTATIONS": "1000000",
        "LOAD_CUSTOMERS": "100000",
        "LOAD_AUDIT": "1000000",
    },
}
SCENARIOS = ("smoke", "normal", "assistant", "growth", "stress", "queries", "restore")
NEEDED_GB = 12  # for the millions, with a margin


def compose(*arguments: str, **options) -> subprocess.CompletedProcess:
    return subprocess.run([*COMPOSE, *arguments], cwd=ROOT, check=False, **options)


def docker(*arguments: str) -> str:
    result = subprocess.run(["docker", *arguments], capture_output=True, check=False)
    return result.stdout.decode("utf-8", "replace")


class Watcher(threading.Thread):
    """Samples the processor and memory of IMSI's containers while the test runs."""

    def __init__(self, containers: list[str]) -> None:
        super().__init__(daemon=True)
        self.containers = containers
        self.stopped = threading.Event()
        self.cpu: list[float] = []
        self.memory: dict[str, float] = {}

    def run(self) -> None:
        template = "{{.Name}} {{.CPUPerc}} {{.MemPerc}}"
        while not self.stopped.is_set():
            total = 0.0
            output = docker("stats", "--no-stream", "--format", template, *self.containers)
            for line in output.splitlines():
                name, cpu, memory = line.replace("%", "").split()
                total += float(cpu)
                service = name.removeprefix("imsi-load-").removesuffix("-1")
                self.memory[service] = max(self.memory.get(service, 0), float(memory))
            if output:
                self.cpu.append(total)
            self.stopped.wait(2)

    def result(self, cpus: int) -> dict:
        self.stopped.set()
        self.join(15)
        ordered = sorted(self.cpu) or [0.0]
        return {
            "cpu_percent_of_server_average": round(sum(ordered) / len(ordered) / cpus),
            "cpu_percent_of_server_max": round(ordered[-1] / cpus),
            "memory_percent_of_limit_max": {k: round(v) for k, v in sorted(self.memory.items())},
        }


def crashes(containers: list[str]) -> list[str]:
    found = []
    for name in containers:
        state = json.loads(docker("inspect", name))[0]
        if state["State"]["OOMKilled"] or state["RestartCount"] or not state["State"]["Running"]:
            found.append(f"{name} ran out of memory, restarted or stopped")
    log = compose("logs", "--no-color", "backend", "db", "worker", capture_output=True).stdout
    text = log.decode("utf-8", "replace")
    for pattern in (
        r"WORKER TIMEOUT",
        r"was sent SIGKILL",
        r"too many clients",
        r"PoolTimeout",
        r"deadlock detected",
        r"terminated by signal",
        r"Internal Server Error",
    ):
        count = len(re.findall(pattern, text))
        if count:
            found.append(f"{count} x '{pattern}' in the logs")
    return found


def markdown(name: str, result: dict) -> str:
    load = result["locust"]
    lines = [
        f"### {name}: {'❌ FAILED' if result['failures'] else '✅ passed'}",
        "",
        f"{load.get('users', 0)} users, {load.get('requests_per_second', 0)} requests/s, "
        f"{load.get('measured_seconds', 0)} s measured. Processor of the simulated server: "
        f"{result['server']['cpu_percent_of_server_average']} % on average. "
        f"Times are only enforced when asked ({'yes' if result['enforced'] else 'no'}).",
        "",
        "| Group | Requests | Errors | p50 | p95 | p99 | Max | Within the limit |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for group in ("employees", "assistant", "ai", "pdf"):
        v = load.get(group)
        if v and v["requests"]:
            lines.append(
                f"| {group} | {v['requests']} | {v['errors']} | {v['p50_ms']} ms | "
                f"{v['p95_ms']} ms | {v['p99_ms']} ms | {v['max_ms']} ms | "
                f"{v['within_limit_percent']} % in {v['limit_ms']} ms |"
            )
    if result.get("screens"):
        v = result["screens"]
        lines.append(
            f"| screens (browser) | {v['samples']} | 0 | {v['p50_ms']} ms | {v['p95_ms']} ms | "
            f"{v['p99_ms']} ms | {v['max_ms']} ms | {v['within_limit_percent']} % in 2000 ms |"
        )
    lines += ["", f"Saved data compared with what IMSI confirmed: {result['data']}.", ""]
    lines += [f"- ❌ {failure}" for failure in result["failures"]]
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("scenario", choices=SCENARIOS)
    parser.add_argument("--minutes", type=float, default=1)
    parser.add_argument("--server", choices=SERVERS, default="reference")
    parser.add_argument("--data", choices=DATA, default="few")
    parser.add_argument("--screens", action="store_true", help="also measure the browser")
    parser.add_argument("--enforce", action="store_true", help="NFR-02-01 and 02-02 can fail it")
    parser.add_argument("--threads", type=int, default=32, help="of each Gunicorn worker")
    parser.add_argument("--no-pool", action="store_true", help="without the connection pool")
    parser.add_argument("--keep", action="store_true", help="do not remove the system at the end")
    parser.add_argument("--reuse", action="store_true", help="use the system left by --keep")
    parser.add_argument("--name", help="of the report (default: scenario-server-data)")
    options = parser.parse_args()
    name = options.name or f"{options.scenario}-{options.server}-{options.data}"
    if not re.fullmatch(r"[\w-]+", name):
        parser.error("the name can only have letters, numbers, - and _")

    if options.data == "millions" and not options.reuse:
        free = shutil.disk_usage(ROOT).free / 1024**3
        if free < NEEDED_GB:
            print(f"Not enough disk: {free:.0f} GB free, {NEEDED_GB} GB needed.")
            return 1

    cpus = int(docker("info", "--format", "{{.NCPU}}").strip() or 0)
    server = SERVERS[options.server]
    server_cpus = len(server["IMSI_CPUS"].split(","))
    if cpus < server_cpus + 2:
        print("Locust needs at least 2 processors of its own.")
        return 1
    os.environ.update(server)
    os.environ.update(DATA[options.data])
    os.environ.update(
        # Never the processors of IMSI: with 16, IMSI has 0-1 and everything else 4-15.
        OUTSIDE_CPUS=f"{4 if cpus >= 8 else server_cpus}-{cpus - 1}",
        SCENARIO=options.scenario,
        MINUTES=str(options.minutes),
        ENFORCE="1" if options.enforce else "0",
        GUNICORN_THREADS=str(options.threads),
        DB_POOL_MAX_SIZE="0" if options.no_pool else str(options.threads),
        MSYS_NO_PATHCONV="1",
    )
    REPORTS.mkdir(exist_ok=True)
    for old in (f"{options.scenario}.json", f"{options.scenario}-created.json", "screens.json"):
        (REPORTS / old).unlink(missing_ok=True)

    try:
        if not options.reuse:
            compose("--profile", "tests", "down", "-v", capture_output=True)
            images = ["seed", "web", "locust"] + (["playwright"] if options.screens else [])
            if compose("build", "-q", *images).returncode:
                return 1
        print("Starting IMSI (millions of rows take several minutes)...", flush=True)
        started = time.time()
        started_up = compose(
            "up", "-d", "--wait", "--quiet-pull", "web", capture_output=True, text=True
        )
        if started_up.returncode:
            # Without this, a failure to start (an image, a health check) left no message at all.
            print(started_up.stdout, started_up.stderr, sep="\n", flush=True)
            compose("ps", "-a")
            compose("logs", "--tail", "40", "seed", "backend", "db")
            return 1
        print(f"Ready in {time.time() - started:.0f} s.", flush=True)

        containers = [f"imsi-load-{service}-1" for service in IMSI]
        watcher = Watcher(containers)
        watcher.start()
        screens = None
        # --no-deps: otherwise Compose runs the "seed" service again during the measurement.
        if options.screens:
            # It waits by itself until the simulated users have arrived.
            screens = subprocess.Popen(
                [
                    *COMPOSE,
                    "run",
                    "--rm",
                    "-T",
                    "--no-deps",
                    "playwright",
                    "--config=performance.config.ts",
                ],
                cwd=ROOT,
            )
        command = ["python", "/load/restore.py"] if options.scenario == "restore" else []
        locust_code = compose("run", "--rm", "-T", "--no-deps", "locust", *command).returncode
        screens_code = screens.wait() if screens else 0
        server_result = watcher.result(server_cpus)

        failures = []
        report = REPORTS / f"{options.scenario}.json"
        locust = json.loads(report.read_text("utf-8")) if report.exists() else {}
        failures += locust.get("failures", ["Locust did not write its result"])
        if locust_code and not failures:
            failures.append(f"Locust ended with the code {locust_code}")

        screens_result = None
        if options.screens:
            report = REPORTS / "screens.json"
            screens_result = json.loads(report.read_text("utf-8")) if report.exists() else None
            if screens_code or not screens_result:
                failures.append("the measurement of the screens failed")
            elif options.enforce and screens_result["within_limit_percent"] < 95:
                failures.append("NFR-02-01, screens: less than 95 % within 2 s")

        created = REPORTS / f"{options.scenario}-created.json"
        data = "not checked"
        if created.exists():
            check = compose(
                "exec", "-T", "backend", "python", "/load/verify.py",
                input=created.read_bytes(), capture_output=True,
            )  # fmt: skip
            if check.returncode == 0:
                found = json.loads(check.stdout)
                failures += found["problems"]
                data = ", ".join(f"{count} {kind}" for kind, count in found["checked"].items())
                data += "; " + ("problems found" if found["problems"] else "no problems")
            else:
                print(check.stderr.decode("utf-8", "replace")[-1500:])
        if data == "not checked":
            failures.append("the saved data could not be checked")

        crashed = crashes(containers)
        # Under stress IMSI is expected to refuse requests, but never to lose data.
        if options.scenario not in ("stress", "growth"):
            failures += crashed

        result = {
            "name": name,
            "options": {k: v for k, v in vars(options).items() if k not in ("keep", "reuse")},
            "enforced": options.enforce,
            "failures": failures,
            "server": server_result,
            "crashes": crashed,
            "data": data,
            "screens": screens_result,
            "locust": locust,
        }
        text = json.dumps(result, indent=2, ensure_ascii=False)
        (REPORTS / f"{name}.json").write_text(text, "utf-8")
        (REPORTS / f"{name}.md").write_text(markdown(name, result), "utf-8")
        print(f"\n{name}: {server_result}\ndata: {data}\nin the logs: {crashed or 'nothing'}")
        print("FAILED: " + "; ".join(failures) if failures else "PASSED")
        return 1 if failures else 0
    finally:
        if not options.keep:
            compose("--profile", "tests", "down", "-v", capture_output=True)


if __name__ == "__main__":
    sys.exit(main())
