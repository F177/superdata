"""
Main fetch entry point — decision tree across tiers.

  Tier 1: curl_cffi (chrome131)     — 80% of targets
  Tier 3: Camoufox (patched Firefox) — Cloudflare / heavy JS

Tier 2 (mobile API / XHR intercept) is handled per-agent, not here.
"""
from dataclasses import dataclass, field

from .browser import BrowserNotAvailable
from .browser import fetch as _browser_fetch
from .circuit_breaker import CircuitOpen
from .detector import detect
from .http_client import FetchError, RobotsDisallowed
from .http_client import fetch as _http_fetch


@dataclass
class FetchResult:
    html: str
    status: int
    tier: str                         # "curl_cffi" | "camoufox"
    protection: str = "none"
    cookies: dict = field(default_factory=dict)


def fetch(url: str, force_browser: bool = False) -> FetchResult:
    """
    Fetch URL using the fastest viable tier.
    Propagates RobotsDisallowed and CircuitOpen — callers must handle these.
    """
    if force_browser:
        result = _browser_fetch(url)
        return FetchResult(result["html"], 200, "camoufox", cookies=result["cookies"])

    # Tier 1 — curl_cffi
    resp = _http_fetch(url)
    protection = detect(resp)

    if protection == "cloudflare":
        # Tier 3 — Camoufox
        try:
            result = _browser_fetch(url)
            return FetchResult(result["html"], 200, "camoufox", "cloudflare", result["cookies"])
        except BrowserNotAvailable:
            raise FetchError(url, resp.status_code, "cloudflare_camoufox_unavailable")

    return FetchResult(resp.text, resp.status_code, "curl_cffi", protection)
