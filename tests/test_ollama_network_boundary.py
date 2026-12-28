"""The local model client talks to the loopback endpoint and nothing else (DR-0042).

Static analysis flagged the dynamic ``urlopen`` in ``ollama.py``. Reproducing it showed two
ways a prompt or an answer could cross the machine boundary even though the endpoint itself
is checked to be loopback:

- ``urlopen`` honours ``HTTP_PROXY`` and, on Windows, the system proxy, so with a proxy
  configured the whole prompt was POSTed to the proxy and its reply accepted;
- ``urlopen`` follows redirects, so a 302 from the loopback port sent the client to another
  host and that host's reply was returned as the model's answer.
"""

import json
import urllib.request
from collections.abc import Generator
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread

import pytest

from evalid.ollama import OllamaProvider

PROMPT = "CANARY-PROMPT-not-for-other-hosts"


@contextmanager
def _server(
    name: str, hits: list[str], redirect_to: str | None = None, status: int = 302
) -> Generator[HTTPServer, None, None]:
    class Handler(BaseHTTPRequestHandler):
        def _reply(self) -> None:
            length = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(length) if length else b""
            hits.append(f"{name} {self.command} {self.path} {body.decode('utf-8', 'replace')}")
            if redirect_to is not None:
                self.send_response(status)
                self.send_header("Location", redirect_to)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            out = json.dumps({"message": {"content": f"answer from {name}"}}).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(out)))
            self.end_headers()
            self.wfile.write(out)

        do_GET = _reply
        do_POST = _reply

        def log_message(self, format: str, *args: object) -> None:
            return

    server = HTTPServer(("127.0.0.1", 0), Handler)
    thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
    thread.start()
    try:
        yield server
    finally:
        server.shutdown()
        thread.join()
        server.server_close()


@pytest.mark.parametrize("variable", ["HTTP_PROXY", "http_proxy"])
def test_a_configured_proxy_never_receives_the_prompt(
    monkeypatch: pytest.MonkeyPatch, variable: str
) -> None:
    for name in ("NO_PROXY", "no_proxy"):
        monkeypatch.delenv(name, raising=False)
    hits: list[str] = []
    with _server("proxy", hits) as proxy, _server("ollama", hits) as ollama:
        monkeypatch.setenv(variable, f"http://127.0.0.1:{proxy.server_port}")
        result = OllamaProvider(f"http://127.0.0.1:{ollama.server_port}").chat(PROMPT, "m", 8)

    assert result.text == "answer from ollama"
    assert [hit.split(" ")[0] for hit in hits] == ["ollama"]


def test_a_system_proxy_never_receives_the_prompt(monkeypatch: pytest.MonkeyPatch) -> None:
    """The Windows registry and macOS system proxies reach urllib through ``getproxies``."""
    hits: list[str] = []
    with _server("proxy", hits) as proxy, _server("ollama", hits) as ollama:
        address = f"http://127.0.0.1:{proxy.server_port}"
        monkeypatch.setattr(urllib.request, "getproxies", lambda: {"http": address})
        result = OllamaProvider(f"http://127.0.0.1:{ollama.server_port}").chat(PROMPT, "m", 8)

    assert result.text == "answer from ollama"
    assert [hit.split(" ")[0] for hit in hits] == ["ollama"]


# 307 and 308 are refused for a POST by urllib's own handler too, so those two cases guard
# against a future change of method or handler rather than prove this fix; 301-303 do.
@pytest.mark.parametrize("status", [301, 302, 303, 307, 308])
def test_a_redirect_is_refused_and_never_followed(status: int) -> None:
    hits: list[str] = []
    with _server("elsewhere", hits) as elsewhere:
        target = f"http://127.0.0.1:{elsewhere.server_port}/api/chat"
        with _server("ollama", hits, redirect_to=target, status=status) as ollama:
            provider = OllamaProvider(f"http://127.0.0.1:{ollama.server_port}")
            with pytest.raises(ConnectionError, match="Local Ollama request failed"):
                provider.chat(PROMPT, "m", 8)

    assert [hit.split(" ")[0] for hit in hits] == ["ollama"]


@pytest.mark.parametrize(
    "base_url",
    [
        "http://localhost:11434?next=http://example.com",
        "http://localhost:11434#fragment",
        "http://localhost:11434/;params",
        "http://localhost:11434/api",
        "http://localhost:11434;x",
        "http://localhost:abc",
        "http://localhost:99999",
        "http://local\thost:1",
        "http://localhost:evil.example:80",
    ],
)
def test_an_endpoint_with_a_query_fragment_path_or_bad_port_is_refused(base_url: str) -> None:
    with pytest.raises(ValueError, match="loopback HTTP URL"):
        OllamaProvider(base_url)


@pytest.mark.parametrize(
    ("base_url", "expected"),
    [
        ("http://localhost:11434", "http://localhost:11434/api/chat"),
        ("http://127.0.0.1:11434/", "http://127.0.0.1:11434/api/chat"),
        ("HTTP://[::1]:11434", "http://[::1]:11434/api/chat"),
        ("http://localhost", "http://localhost:80/api/chat"),
    ],
)
def test_the_request_url_is_rebuilt_from_the_checked_parts(base_url: str, expected: str) -> None:
    assert OllamaProvider(base_url).url == expected


@pytest.mark.parametrize(
    "endpoint",
    [
        "http://localhost:4317?x=1",
        "http://localhost:4317#f",
        "http://localhost:abc",
        "http://example.com:4317",
    ],
)
def test_the_trace_endpoint_is_checked_the_same_way(endpoint: str) -> None:
    pytest.importorskip("opentelemetry.exporter.otlp.proto.grpc.trace_exporter")
    from evalid.telemetry import create_tracer_provider

    with pytest.raises(ValueError, match="loopback HTTP URL"):
        create_tracer_provider(endpoint)
