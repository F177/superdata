#!/usr/bin/env python3
"""Phase 8 validation — run: docker compose run --rm celery python tests/validate_phase8.py"""

import sys
import time

APPLE_ID = "apple"
LATENCY_MS = 500       # CRUD endpoints threshold
SEARCH_LATENCY_MS = 2000  # semantic search allows longer (includes Ollama probe)


def check(name: str, fn) -> bool:
    try:
        fn()
        print(f"  [PASS] {name}")
        return True
    except Exception as e:
        print(f"  [FAIL] {name}: {e}")
        return False


def _client():
    from fastapi.testclient import TestClient
    from api.app import app
    return TestClient(app)


# ── 1. Health endpoint returns 200 ────────────────────────────────────────────

def test_health():
    r = _client().get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


# ── 2. GET /company/{id} returns company with financials ──────────────────────

def test_get_company():
    r = _client().get(f"/company/{APPLE_ID}")
    assert r.status_code == 200, f"Expected 200, got {r.status_code}: {r.text}"
    body = r.json()
    assert body["company_id"] == APPLE_ID
    assert "financials" in body
    assert "relationships" in body
    assert len(body["financials"]) >= 1, (
        f"Expected ≥1 financial row, got {len(body['financials'])}"
    )


# ── 3. GET /company/{id}/similar returns ≥3 companies ────────────────────────

def test_get_similar():
    r = _client().get(f"/company/{APPLE_ID}/similar?top_k=5")
    assert r.status_code == 200, f"Expected 200, got {r.status_code}: {r.text}"
    results = r.json()
    assert len(results) >= 3, f"Expected ≥3 similar companies, got {len(results)}: {results}"
    for item in results:
        assert "company_id" in item
        assert "score" in item


# ── 4. GET /company/{id}/quality returns score in [0, 1] ─────────────────────

def test_get_quality():
    r = _client().get(f"/company/{APPLE_ID}/quality")
    assert r.status_code == 200, f"Expected 200, got {r.status_code}: {r.text}"
    body = r.json()
    assert 0.0 <= body["quality_score"] <= 1.0
    assert "needs_recrawl" in body
    assert "assessed_at" in body


# ── 5. POST /search/companies returns results ─────────────────────────────────

def test_search():
    r = _client().post("/search/companies", json={"query": "technology company", "top_k": 5})
    assert r.status_code == 200, f"Expected 200, got {r.status_code}: {r.text}"
    results = r.json()
    assert len(results) >= 1, f"Expected ≥1 search result, got {len(results)}"
    for item in results:
        assert "score" in item


# ── 6. All endpoints respond within LATENCY_MS ───────────────────────────────

def test_latency():
    """CRUD latency check (search excluded: latency varies with Ollama availability)."""
    client = _client()
    endpoints = [
        ("GET", "/health",                      None),
        ("GET", f"/company/{APPLE_ID}",         None),
        ("GET", f"/company/{APPLE_ID}/similar", None),
        ("GET", f"/company/{APPLE_ID}/quality", None),
    ]
    slow = []
    for method, path, body in endpoints:
        t0 = time.time()
        client.get(path)
        ms = (time.time() - t0) * 1000
        if ms > LATENCY_MS:
            slow.append(f"{method} {path}: {ms:.0f}ms")

    assert not slow, f"Slow endpoints (>{LATENCY_MS}ms): {'; '.join(slow)}"


# ── Runner ────────────────────────────────────────────────────────────────────

def main():
    print("SuperData — Phase 8 Validation")
    print("=" * 45)

    results: list[bool] = []
    results.append(check("Health    : GET /health → 200 ok", test_health))
    results.append(check("Company   : GET /company/apple → financials", test_get_company))
    results.append(check("Similar   : GET /company/apple/similar → ≥3", test_get_similar))
    results.append(check("Quality   : GET /company/apple/quality → [0,1]", test_get_quality))
    results.append(check("Search    : POST /search/companies → results", test_search))
    results.append(check(f"Latency   : all endpoints <{LATENCY_MS}ms", test_latency))

    print("=" * 45)
    passed = sum(results)
    total = len(results)
    print(f"{passed}/{total} checks passed")

    if passed == total:
        print("\nPhase 8 VALIDATED — SuperData pipeline complete!")
        sys.exit(0)
    else:
        print("\nPhase 8 FAILED — fix issues above")
        sys.exit(1)


if __name__ == "__main__":
    main()
