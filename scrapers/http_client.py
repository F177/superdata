"""
Tier 1 HTTP client — curl_cffi with chrome131 TLS fingerprint.
Handles ~80% of targets without browser automation.
"""
import curl_cffi.requests as cffi
from urllib.parse import urlparse

from .archiver import archive
from .circuit_breaker import can_request, record_failure, record_success, CircuitOpen
from .detector import detect
from .proxy_pool import get_proxy, rotate
from .rate_limiter import wait as rate_wait
from .robots import is_allowed

# EDGAR requires a descriptive User-Agent with contact info
USER_AGENT = "SuperData Research Bot admin@superdata.io"


class RobotsDisallowed(Exception):
    pass


class FetchError(Exception):
    def __init__(self, url: str, status: int, protection: str):
        self.url = url
        self.status = status
        self.protection = protection
        super().__init__(f"{url} → HTTP {status} ({protection})")


def fetch(
    url: str,
    store: bool = True,
    impersonate: str = "chrome131",
    headers: dict | None = None,
    **kwargs,
) -> cffi.Response:
    """
    Fetch URL with TLS fingerprint spoofing.
    Order: robots check → circuit breaker → rate limit → request → archive.
    Raises: RobotsDisallowed, CircuitOpen, or re-raises network exceptions.
    """
    if not is_allowed(url):
        raise RobotsDisallowed(url)

    if not can_request(url):
        raise CircuitOpen(f"Circuit open for {urlparse(url).netloc}")

    rate_wait(url)

    proxy = get_proxy(url)
    merged_headers = {"User-Agent": USER_AGENT}
    if headers:
        merged_headers.update(headers)

    try:
        resp = cffi.get(
            url,
            impersonate=impersonate,
            proxies={"https": proxy, "http": proxy} if proxy else None,
            headers=merged_headers,
            timeout=30,
            **kwargs,
        )
        record_success(url)
    except Exception:
        record_failure(url)
        raise

    if store:
        archive(url, resp, {"protection": detect(resp), "proxy": bool(proxy)})

    return resp
