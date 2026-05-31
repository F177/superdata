"""
Per-domain sliding-window rate limiter backed by Redis sorted sets.
Default: 24 req/min. Override per domain in DOMAIN_RATES.
"""
import random
import time
from urllib.parse import urlparse

from core.db.redis_db import get_client

# Requests per minute per domain
DOMAIN_RATES: dict[str, int] = {
    "data.sec.gov":           600,   # 10 req/s (EDGAR policy)
    "efts.sec.gov":           600,
    "www.sec.gov":            600,
    "api.opencorporates.com": 3,     # free tier
    "api.gleif.org":          60,
}
DEFAULT_RATE = 24  # req/min — safe for unknown targets
_WINDOW = 60.0    # seconds


def _domain(url: str) -> str:
    return urlparse(url).netloc.lower()


def wait(url: str) -> None:
    """Block until this domain is within its rate limit. Adds random jitter."""
    domain = _domain(url)
    rate = DOMAIN_RATES.get(domain, DEFAULT_RATE)
    key = f"rl:{domain}"
    r = get_client()
    now = time.time()

    # Evict requests older than the window
    r.zremrangebyscore(key, 0, now - _WINDOW)
    count = r.zcard(key)

    if count >= rate:
        # Sleep until the oldest entry ages out of the window
        oldest = r.zrange(key, 0, 0, withscores=True)
        if oldest:
            wait_until = float(oldest[0][1]) + _WINDOW
            sleep_secs = (wait_until - now) + random.uniform(0.05, 0.3)
            if sleep_secs > 0:
                time.sleep(sleep_secs)
        now = time.time()

    # Record this request with a unique member (timestamp + jitter avoids collisions)
    r.zadd(key, {f"{now}:{random.random()}": now})
    r.expire(key, int(_WINDOW) + 10)
