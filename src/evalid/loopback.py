"""The one check for endpoints that must stay on this machine (DR-0042)."""

from urllib.parse import urlsplit

LOOPBACK_HOSTS = frozenset({"localhost", "127.0.0.1", "::1"})


def loopback_http_origin(url: str, what: str) -> str:
    """Return ``http://host:port`` for a loopback HTTP URL, or raise ``ValueError``.

    The origin is rebuilt from the checked parts, so the string a caller connects to is the
    one that was checked. Credentials, a path, parameters, a query, a fragment and a
    non-numeric or out-of-range port are all refused.
    """
    message = f"{what} must be a loopback HTTP URL without credentials, path or query"
    if any(character in url for character in "?#;\t\r\n\\ "):
        raise ValueError(message)
    parts = urlsplit(url)
    try:
        port = parts.port
    except ValueError as error:
        raise ValueError(message) from error
    host = parts.hostname
    if (
        parts.scheme != "http"
        or host not in LOOPBACK_HOSTS
        or parts.username is not None
        or parts.password is not None
        or parts.path not in {"", "/"}
    ):
        raise ValueError(message)
    bracketed = f"[{host}]" if host == "::1" else host
    return f"http://{bracketed}:{80 if port is None else port}"
