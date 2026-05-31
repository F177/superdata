"""
Proxy pool — reads PROXY_LIST env var (comma-separated proxy URLs).
Gracefully degrades to no-proxy if PROXY_LIST is unset.
Session affinity: same domain reuses the same proxy (required for Akamai).
"""
import os
import random
from urllib.parse import urlparse

_PROXIES: list[str] = [
    p.strip() for p in os.getenv("PROXY_LIST", "").split(",") if p.strip()
]

# domain → assigned proxy (session affinity)
_SESSION: dict[str, str] = {}


def has_proxies() -> bool:
    return bool(_PROXIES)


def get_proxy(url: str | None = None) -> str | None:
    if not _PROXIES:
        return None
    if url:
        domain = urlparse(url).netloc
        if domain not in _SESSION:
            _SESSION[domain] = random.choice(_PROXIES)
        return _SESSION[domain]
    return random.choice(_PROXIES)


def rotate(url: str) -> str | None:
    """Force a new proxy for this domain (call on ban detection)."""
    if not _PROXIES:
        return None
    domain = urlparse(url).netloc
    others = [p for p in _PROXIES if p != _SESSION.get(domain)]
    if others:
        _SESSION[domain] = random.choice(others)
    return _SESSION.get(domain)
