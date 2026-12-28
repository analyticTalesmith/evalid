"""Reproduce: does OllamaProvider honour HTTP_PROXY and follow redirects? (DR-0042)

Run from a clean environment, once per case: `python repro_ollama.py proxy` and
`python repro_ollama.py redirect`, with eval_platform importable.
"""

import json
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

from eval_platform.ollama import OllamaProvider

hits: list[str] = []


def server(kind: str) -> HTTPServer:
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):  # quiet
            pass

        def _reply(self) -> None:
            n = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(n) if n else b""
            hits.append(f"{kind} {self.command} {self.path} body={len(body)}")
            if kind == "redirector":
                self.send_response(302)
                self.send_header("Location", f"http://127.0.0.1:{other.server_port}/elsewhere")
                self.end_headers()
                return
            out = json.dumps({"message": {"content": f"answer from {kind}"}}).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(out)))
            self.end_headers()
            self.wfile.write(out)

        do_GET = do_POST = _reply

    s = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s


other = server("other-host")
proxy = server("proxy")
target = server("ollama")
redirector = server("redirector")
if sys.argv[1] == "proxy":
    os.environ["HTTP_PROXY"] = f"http://127.0.0.1:{proxy.server_port}"
    url = f"http://localhost:{target.server_port}"
else:
    url = f"http://127.0.0.1:{redirector.server_port}"
try:
    r = OllamaProvider(url).chat("SECRET-PROMPT", "m", 5)
    print(sys.argv[1], "->", r.text if hasattr(r, "text") else r, hits)
except Exception as e:
    print(sys.argv[1], "raised", type(e).__name__, hits)
