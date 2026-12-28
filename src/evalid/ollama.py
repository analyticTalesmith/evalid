import json
from urllib.error import HTTPError, URLError
from urllib.request import (
    HTTPRedirectHandler,
    OpenerDirector,
    ProxyHandler,
    Request,
    build_opener,
)

from evalid.gateway import ChatResult
from evalid.loopback import loopback_http_origin


class _RefuseRedirects(HTTPRedirectHandler):
    """Treat every redirect as a failure: the answer must come from the loopback endpoint."""

    def redirect_request(
        self,
        req: Request,
        fp: object,
        code: int,
        msg: str,
        headers: object,
        newurl: str,
    ) -> Request | None:
        return None


def _loopback_opener() -> OpenerDirector:
    """An opener that ignores every proxy setting and follows no redirect (DR-0042).

    The default ``urlopen`` reads ``HTTP_PROXY`` and the system proxy (the Windows registry,
    macOS settings), so a configured proxy would receive the whole prompt; it also follows
    redirects to any host. Neither may happen to a prompt bound for a local model.
    """
    return build_opener(ProxyHandler({}), _RefuseRedirects())


class OllamaProvider:
    name = "ollama"

    def __init__(self, base_url: str = "http://localhost:11434", timeout: float = 2.0) -> None:
        self.url = f"{loopback_http_origin(base_url, 'Ollama endpoint')}/api/chat"
        self._timeout = timeout
        self._opener = _loopback_opener()

    def chat(self, prompt: str, model: str, max_output_tokens: int) -> ChatResult:
        payload = json.dumps(
            {
                "model": model,
                "messages": [{"role": "user", "content": prompt}],
                "stream": False,
                "options": {"num_predict": max_output_tokens},
            }
        ).encode("utf-8")
        request = Request(  # noqa: S310 - scheme and host checked in __init__ (DR-0042)
            self.url,
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with self._opener.open(request, timeout=self._timeout) as response:
                body = json.loads(response.read())
        except (HTTPError, URLError, TimeoutError, json.JSONDecodeError, OSError) as error:
            raise ConnectionError("Local Ollama request failed") from error

        return ChatResult(
            body["message"]["content"],
            body.get("model", model),
            body.get("prompt_eval_count"),
            body.get("eval_count"),
        )
