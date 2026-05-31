#!/usr/bin/env python3
"""Phase 3 validation — run: docker compose run --rm celery python tests/validate_phase3.py"""

import sys
import time
import uuid
from unittest.mock import MagicMock


def check(name: str, fn) -> bool:
    try:
        fn()
        print(f"  [PASS] {name}")
        return True
    except Exception as e:
        print(f"  [FAIL] {name}: {e}")
        return False


def skip(name: str, reason: str) -> bool:
    print(f"  [SKIP] {name}: {reason}")
    return True  # skips count as passing — they have unmet optional prerequisites


# ── 1. curl_cffi → SEC EDGAR → 200 OK ────────────────────────────────────────

def test_curl_cffi_edgar():
    from scrapers.http_client import fetch
    resp = fetch(
        "https://data.sec.gov/submissions/CIK0000320193.json",
        store=False,
        headers={"User-Agent": "SuperData Research admin@superdata.io"},
    )
    assert resp.status_code == 200, f"Expected 200, got {resp.status_code}"
    import json
    data = json.loads(resp.text)
    assert data.get("name"), "Response should contain company name"


# ── 2. Camoufox importable (full test needs residential proxy) ────────────────

def test_camoufox_available(results: list) -> None:
    try:
        import camoufox  # noqa: F401
        results.append(check("Camoufox  : package importable", lambda: None))
    except ImportError:
        results.append(skip("Camoufox  : package importable", "not installed"))


# ── 3. Proxy rotation (skipped if PROXY_LIST not set) ────────────────────────

def test_proxy_rotation(results: list) -> None:
    from scrapers.proxy_pool import has_proxies, get_proxy
    if not has_proxies():
        results.append(skip("Proxy     : rotation across ≥5 IPs", "PROXY_LIST not set"))
        return
    ips = {get_proxy(f"https://unique-domain-{i}.com") for i in range(20)}
    assert len(ips) >= 5, f"Expected ≥5 distinct proxies, got {len(ips)}"
    results.append(check("Proxy     : rotation across ≥5 IPs", lambda: None))


# ── 4. Anti-bot detector labels ───────────────────────────────────────────────

def test_detector():
    from scrapers.detector import detect

    def mock(cookies=None, headers=None, status=200):
        r = MagicMock()
        r.cookies = cookies or {}
        r.headers = headers or {}
        r.status_code = status
        return r

    assert detect(mock(cookies={"_abck": "x"})) == "akamai"
    assert detect(mock(cookies={"cf_clearance": "x"})) == "cloudflare"
    assert detect(mock(headers={"cf-ray": "abc123"})) == "cloudflare"
    assert detect(mock(cookies={"__ddg1_": "x"})) == "datadome"
    assert detect(mock(status=429)) == "rate_limited"
    assert detect(mock()) == "none"


# ── 5. Rate limiter: throttles on 6th request when rate=5/min ────────────────

def test_rate_limiter():
    from scrapers.rate_limiter import DOMAIN_RATES, wait
    from core.db.redis_db import get_client

    domain = "_rl-test.internal"
    DOMAIN_RATES[domain] = 5
    get_client().delete(f"rl:{domain}")

    start = time.time()
    for _ in range(6):
        wait(f"http://{domain}/path")
    elapsed = time.time() - start

    del DOMAIN_RATES[domain]
    assert elapsed >= 0.5, f"Rate limiter should have throttled (elapsed={elapsed:.2f}s)"


# ── 6. Circuit breaker: opens → half_open → closed ───────────────────────────

def test_circuit_breaker():
    from scrapers.circuit_breaker import (
        FAILURE_THRESHOLD, can_request, record_failure, record_success,
    )
    from core.db.redis_db import get_client

    url = "http://_cb-test.internal/path"
    r = get_client()
    for key in r.scan_iter("cb:*:_cb-test.internal"):
        r.delete(key)

    assert can_request(url) is True, "Should start closed"

    for _ in range(FAILURE_THRESHOLD):
        record_failure(url)
    assert can_request(url) is False, "Should open after threshold failures"

    # Simulate recovery timeout by backdating opened_at
    r.set("cb:opened_at:_cb-test.internal", time.time() - 61)
    assert can_request(url) is True, "Should half_open after recovery timeout"

    record_success(url)
    assert can_request(url) is True, "Should close after success"

    for key in r.scan_iter("cb:*:_cb-test.internal"):
        r.delete(key)


# ── 7. Raw archive: store and retrieve ───────────────────────────────────────

def test_archiver():
    from scrapers.archiver import archive, get_archived

    test_url = f"https://archive-test-{uuid.uuid4()}.example.com/page"
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.headers = {"content-type": "text/html; charset=utf-8"}
    mock_resp.content = b"<html><body>test content</body></html>"

    archive_id = archive(test_url, mock_resp, {"test": True})
    assert archive_id, "archive() should return an ID"

    docs = get_archived(test_url)
    assert len(docs) == 1, f"Expected 1 archived doc, got {len(docs)}"
    assert docs[0]["body"] == b"<html><body>test content</body></html>"
    assert docs[0]["status_code"] == 200


# ── Runner ────────────────────────────────────────────────────────────────────

def main():
    print("SuperData — Phase 3 Validation")
    print("=" * 45)

    results: list[bool] = []

    results.append(check("curl_cffi : SEC EDGAR → 200 OK + valid JSON", test_curl_cffi_edgar))
    test_camoufox_available(results)
    test_proxy_rotation(results)
    results.append(check("Detector  : correct labels for 6 response patterns", test_detector))
    results.append(check("Rate limit: throttles on 6th req (rate=5/min)", test_rate_limiter))
    results.append(check("Circuit   : opens → half_open → closes", test_circuit_breaker))
    results.append(check("Archive   : store and retrieve raw response", test_archiver))

    print("=" * 45)
    passed = sum(results)
    total = len(results)
    print(f"{passed}/{total} checks passed")

    if passed == total:
        print("\nPhase 3 VALIDATED — ready for Phase 4")
        sys.exit(0)
    else:
        print("\nPhase 3 FAILED — fix issues above before proceeding")
        sys.exit(1)


if __name__ == "__main__":
    main()
