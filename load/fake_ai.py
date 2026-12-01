"""A simulated AI provider: it answers valid JSON after a fixed time (AI_SECONDS).

It measures what IMSI adds to the AI, without using (or paying for) a real provider. It says
nothing about how long the real one takes.
"""

import json
import os
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

SECONDS = float(os.environ.get("AI_SECONDS", "2"))


def answer(prompt: dict) -> dict:
    if "catalog" in prompt:  # free text -> two real products of the catalog
        items = [{"code": p["code"], "quantity": 35} for p in prompt["catalog"][:2]]
        return {"items": items, "unavailable": []}
    return {"estimates": []}  # price estimate: "I do not know", which is a valid answer


class Provider(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def do_POST(self):
        started = time.monotonic()
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        content = json.dumps(answer(json.loads(body["messages"][-1]["content"])))
        choice = {"message": {"content": content}, "finish_reason": "stop"}
        data = json.dumps({"choices": [choice]}).encode()
        time.sleep(max(0, SECONDS - (time.monotonic() - started)))
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


class Server(ThreadingHTTPServer):
    request_queue_size = 1024  # the default (5) would lose connections under load


Server(("127.0.0.1", 9000), Provider).serve_forever()
