"""Polite HTTP client (SPEC §3.1): robots.txt honoured, >= 3 s between requests to the
same domain, contact user agent, retries with backoff on transient errors."""

from __future__ import annotations

import ssl
import time
import urllib.robotparser
from urllib.parse import urlsplit

import httpx
import truststore
from tenacity import retry, retry_if_exception, stop_after_attempt, wait_exponential

from blindspot import log

logger = log.get("http")


class RobotsDisallowed(Exception):
    pass


def _transient(exc: BaseException) -> bool:
    if isinstance(exc, httpx.HTTPStatusError):
        return exc.response.status_code in (429, 500, 502, 503, 504)
    if isinstance(exc, httpx.ConnectError) and any(
        k in str(exc) for k in ("nodename nor servname", "Name or service not known", "CERTIFICATE")
    ):
        return False  # unknown host or bad certificate: retrying won't help
    return isinstance(exc, (httpx.TransportError, httpx.TimeoutException))


class PoliteClient:
    def __init__(
        self,
        user_agent: str,
        min_interval: float = 3.0,
        timeout: float = 30.0,
        respect_robots: bool = True,
    ):
        self.ua = user_agent
        self.min_interval = min_interval
        self.respect_robots = respect_robots
        self._last: dict[str, float] = {}
        self._robots: dict[str, urllib.robotparser.RobotFileParser | None] = {}
        # macOS trust store (truststore): fetches missing intermediate certificates that the
        # bundled certifi list lacks (e.g. vivendi.com); verification stays on (D-045).
        ctx = truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        self.client = httpx.Client(
            headers={"User-Agent": user_agent}, timeout=timeout, follow_redirects=True, verify=ctx
        )
        self.requests_made = 0

    def _wait(self, host: str) -> None:
        last = self._last.get(host)
        if last is not None:
            delay = self.min_interval - (time.monotonic() - last)
            if delay > 0:
                time.sleep(delay)
        self._last[host] = time.monotonic()

    def allowed(self, url: str) -> bool:
        if not self.respect_robots:
            return True
        parts = urlsplit(url)
        base = f"{parts.scheme}://{parts.netloc}"
        if base not in self._robots:
            rp = urllib.robotparser.RobotFileParser()
            self._wait(parts.netloc)
            try:
                r = self.client.get(base + "/robots.txt")
                self.requests_made += 1
                # No robots.txt (404) = no restrictions; an HTML error page is not a policy.
                if r.status_code == 200 and "text/plain" in r.headers.get("content-type", ""):
                    rp.parse(r.text.splitlines())
                else:
                    rp.parse([])
            except httpx.HTTPError:
                rp.parse([])
            self._robots[base] = rp
        return self._robots[base].can_fetch(self.ua, url)

    @retry(
        retry=retry_if_exception(_transient),
        stop=stop_after_attempt(4),
        wait=wait_exponential(multiplier=3, max=60),
        reraise=True,
    )
    def _send(self, method: str, url: str, **kw) -> httpx.Response:
        self._wait(urlsplit(url).netloc)
        r = self.client.request(method, url, **kw)
        self.requests_made += 1
        r.raise_for_status()
        return r

    def get(self, url: str, **kw) -> httpx.Response:
        if not self.allowed(url):
            raise RobotsDisallowed(url)
        return self._send("GET", url, **kw)

    def get_json(self, url: str, **kw):
        return self.get(url, **kw).json()
