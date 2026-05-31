"""Redis sorted-set discovery queue — score = priority (higher = first)."""
import json

from core.db.redis_db import get_client

QUEUE_KEY = "discovery:queue"
SEEN_KEY = "discovery:seen"


def _fingerprint(stub: dict) -> str:
    """Stable identity key: prefer structured IDs over name."""
    return (
        stub.get("cik")
        or stub.get("lei")
        or stub.get("isin")
        or f"{stub.get('name', '').upper()}:{stub.get('country', '')}"
    )


def enqueue(stub: dict, priority: float) -> bool:
    """Add company stub to queue. Returns True if newly added (not a duplicate)."""
    r = get_client()
    fp = _fingerprint(stub)
    if r.sismember(SEEN_KEY, fp):
        return False
    r.sadd(SEEN_KEY, fp)
    r.zadd(QUEUE_KEY, {json.dumps(stub, ensure_ascii=False): priority})
    return True


def pop(n: int = 1) -> list[dict]:
    """Pop n highest-priority stubs (ZPOPMAX — highest score first)."""
    items = get_client().zpopmax(QUEUE_KEY, n)
    return [json.loads(item[0]) for item in items]


def peek(n: int = 10) -> list[dict]:
    """Inspect without removing."""
    items = get_client().zrevrange(QUEUE_KEY, 0, n - 1)
    return [json.loads(item) for item in items]


def size() -> int:
    return get_client().zcard(QUEUE_KEY)


def flush() -> None:
    get_client().delete(QUEUE_KEY, SEEN_KEY)
