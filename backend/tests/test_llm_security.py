"""The AI provider's API key never leaves for another server nor travels unencrypted (phase 4b)."""

import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from modules.shared_kernel.infrastructure.llm.openai_compatible import (
    OpenAICompatibleLanguageModel,
)
from modules.shared_kernel.ports.outbound.language_model import LanguageModelError


@pytest.fixture
def local_server():
    """Starts throwaway HTTP servers on this computer; returns their port."""
    servers = []

    def start(handle) -> int:
        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                self.rfile.read(int(self.headers.get("Content-Length", 0)))
                handle(self)

            do_GET = do_POST

            def log_message(self, *args):
                pass

        server = HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        servers.append(server)
        return server.server_port

    yield start
    for server in servers:
        server.shutdown()
        server.server_close()


@pytest.mark.parametrize("status", [301, 302, 303, 307, 308])
def test_the_key_is_not_sent_to_the_server_of_a_redirect(local_server, status):
    received = []

    def other(request):
        received.append(request.headers.get("Authorization"))
        request.send_response(200)
        request.end_headers()

    other_port = local_server(other)

    def provider(request):
        request.send_response(status)
        request.send_header("Location", f"http://localhost:{other_port}/")
        request.end_headers()

    model = OpenAICompatibleLanguageModel(
        f"http://127.0.0.1:{local_server(provider)}", "synthetic-key", "m"
    )
    with pytest.raises(LanguageModelError, match=str(status)):
        model.complete_json("s", "u")
    assert received == []


@pytest.mark.parametrize(
    "url",
    [
        "http://llm.test/api/v1",
        "http://localhost.llm.test/v1",
        "http://localhost@llm.test/v1",
        "ftp://llm.test",
        "file:///etc/passwd",
        "https://",
        "http://[broken",
        "",
    ],
)
def test_the_ai_is_off_when_the_key_could_travel_unencrypted(url, caplog):
    model = OpenAICompatibleLanguageModel(url, "synthetic-key", "m")

    assert not model.available
    with pytest.raises(LanguageModelError):
        model.complete_json("s", "u")
    assert "synthetic-key" not in caplog.text


@pytest.mark.parametrize(
    "url",
    ["https://llm.test/api/v1", "http://localhost:11434/v1", "http://host.docker.internal:11434"],
)
def test_https_and_local_models_are_allowed(url):
    assert OpenAICompatibleLanguageModel(url, "synthetic-key", "m").available
