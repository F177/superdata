"""
Per-domain circuit breaker backed by Redis.
States: closed → open (after FAILURE_THRESHOLD failures) → half_open → closed
"""
import time
from urllib.parse import urlparse

from core.db.redis_db import get_client

FAILURE_THRESHOLD = 5
RECOVERY_TIMEOUT  = 60   # seconds before trying again (half_open)


class CircuitOpen(Exception):
    pass


def _domain(url: str) -> str:
    return urlparse(url).netloc.lower()


def _keys(domain: str) -> tuple[str, str, str]:
    return (
        f"cb:state:{domain}",
        f"cb:failures:{domain}",
        f"cb:opened_at:{domain}",
    )


def can_request(url: str) -> bool:
    domain = _domain(url)
    state_key, _, opened_key = _keys(domain)
    r = get_client()
    state = (r.get(state_key) or b"closed").decode()

    if state == "closed":
        return True

    if state == "open":
        opened_at = float(r.get(opened_key) or 0)
        if time.time() - opened_at >= RECOVERY_TIMEOUT:
            r.set(state_key, "half_open")
            return True  # let one request through
        return False

    return True  # half_open


def record_success(url: str) -> None:
    domain = _domain(url)
    state_key, fail_key, _ = _keys(domain)
    r = get_client()
    r.delete(fail_key)
    r.set(state_key, "closed")


def record_failure(url: str) -> None:
    domain = _domain(url)
    state_key, fail_key, opened_key = _keys(domain)
    r = get_client()
    failures = r.incr(fail_key)
    r.expire(fail_key, 300)
    if failures >= FAILURE_THRESHOLD:
        r.set(state_key, "open")
        r.set(opened_key, time.time())
