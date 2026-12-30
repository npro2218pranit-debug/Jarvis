"""One pooled HTTP session for every outbound request.

Reusing one session means TLS handshakes and connections are shared between
calls instead of being rebuilt each time, and a short retry policy absorbs the
transient 429/5xx responses the free APIs hand out.
"""
from __future__ import annotations

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/122.0 Safari/537.36"
)

_session: requests.Session | None = None


def session() -> requests.Session:
    """The shared session, built once per process."""
    global _session
    if _session is None:
        s = requests.Session()
        s.headers.update({"User-Agent": USER_AGENT, "Accept-Language": "en"})
        retry = Retry(
            total=2,
            backoff_factor=0.4,
            status_forcelist=(429, 500, 502, 503, 504),
            allowed_methods=frozenset({"GET", "POST"}),
            raise_on_status=False,
        )
        adapter = HTTPAdapter(max_retries=retry, pool_connections=4, pool_maxsize=8)
        s.mount("https://", adapter)
        s.mount("http://", adapter)
        _session = s
    return _session


def get(url: str, **kwargs) -> requests.Response:
    kwargs.setdefault("timeout", 20)
    return session().get(url, **kwargs)


def post(url: str, **kwargs) -> requests.Response:
    kwargs.setdefault("timeout", 25)
    return session().post(url, **kwargs)


def close() -> None:
    global _session
    if _session is not None:
        _session.close()
        _session = None
