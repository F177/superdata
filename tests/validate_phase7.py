#!/usr/bin/env python3
"""Phase 7 validation — run: docker compose run --rm celery python tests/validate_phase7.py"""

import sys
import time

APPLE_ID = "apple"   # seeded in Phase 6
APPLE_CIK = "0000320193"


def check(name: str, fn) -> bool:
    try:
        fn()
        print(f"  [PASS] {name}")
        return True
    except Exception as e:
        print(f"  [FAIL] {name}: {e}")
        return False


# ── 1. Retrieve: Apple snapshot has financials + relationships ────────────────

def test_retrieve():
    from quality.retrieve import retrieve

    snap = retrieve(APPLE_ID)
    assert snap["company_id"] == APPLE_ID
    # Apple has SEC financials loaded in Phase 5 end-to-end test
    assert len(snap["financials"]) >= 1, (
        f"Expected ≥1 financial row for Apple, got {len(snap['financials'])}"
    )
    # Snapshot always returns the four expected keys
    for key in ("financials", "relationships", "contradictions", "company_doc"):
        assert key in snap, f"Missing key '{key}' in snapshot"


# ── 2. Reason: stub company with no data → detects missing fields ─────────────

def test_reason():
    from quality.reason import reason

    stub_snapshot = {
        "company_id": "stub-test",
        "company_doc": {},        # nothing populated
        "financials": [],
        "relationships": [],
        "contradictions": [],
    }
    issues = reason(stub_snapshot)
    assert len(issues) >= 3, f"Expected ≥3 issues for empty stub, got {len(issues)}: {issues}"
    types = {i["type"] for i in issues}
    assert "missing_field" in types, "Expected 'missing_field' issue type"
    assert "missing_financial" in types, "Expected 'missing_financial' issue type"


# ── 3. Reconcile: SEC value beats news when both present ─────────────────────

def test_reconcile():
    from quality.reconcile import reconcile_financials

    rows = [
        {"metric": "revenue", "value": 383_285_000_000.0,
         "source": "sec_edgar", "confidence": 1.0, "period": "2023-09-30"},
        {"metric": "revenue", "value": 380_000_000_000.0,
         "source": "news_wire", "confidence": 0.6, "period": "2023-09-30"},
    ]
    best = reconcile_financials(rows)
    assert "revenue" in best
    assert best["revenue"]["source"] == "sec_edgar", (
        f"Expected sec_edgar to win, got {best['revenue']['source']}"
    )
    assert best["revenue"]["value"] == 383_285_000_000.0


# ── 4. Assess: quality score is in [0.0, 1.0] ────────────────────────────────

def test_assess():
    from quality.assess import _compute_score

    reconciled = {
        "company_id": "apple",
        "financials": {"revenue": {}, "net_income": {}},
        "relationships": [{"rel": "COMPETES_WITH", "to": "google"}],
    }
    issues = [
        {"type": "missing_field", "field": "description", "severity": "medium"},
        {"type": "no_relationships", "field": "graph", "severity": "low"},
    ]
    score = _compute_score(reconciled, issues)
    assert 0.0 <= score <= 1.0, f"Score {score} out of range"


# ── 5. Full R³A pipeline: completes in <30s for Apple ────────────────────────

def test_r3a_pipeline():
    from quality.r3a import run_r3a

    t0 = time.time()
    assessment = run_r3a(APPLE_ID)
    elapsed = time.time() - t0

    assert elapsed < 30, f"R³A took {elapsed:.1f}s, expected <30s"
    assert 0.0 <= assessment["quality_score"] <= 1.0
    assert "needs_recrawl" in assessment
    assert "issues" in assessment


# ── 6. Persistence: assessment is stored in MongoDB ──────────────────────────

def test_persistence():
    from core.db.mongo import get_db

    db = get_db()
    doc = db["quality_assessments"].find_one({"company_id": APPLE_ID})
    assert doc is not None, "No quality_assessments document found for Apple"
    assert "quality_score" in doc
    assert "assessed_at" in doc


# ── Runner ────────────────────────────────────────────────────────────────────

def _setup():
    """Seed Apple financials under company_id='apple' for Phase 7 tests."""
    from agents.sec_agent import extract_financials, store_financials
    financials = extract_financials(APPLE_CIK)
    store_financials(APPLE_ID, financials)


def main():
    print("SuperData — Phase 7 Validation")
    print("=" * 45)

    try:
        _setup()
    except Exception as e:
        print(f"  [WARN] Setup failed (continuing): {e}")

    results: list[bool] = []
    results.append(check("Retrieve  : Apple snapshot has financials+rels", test_retrieve))
    results.append(check("Reason    : empty stub → ≥3 issues detected", test_reason))
    results.append(check("Reconcile : SEC revenue beats news_wire", test_reconcile))
    results.append(check("Assess    : quality score in [0.0, 1.0]", test_assess))
    results.append(check("R³A full  : Apple pipeline completes in <30s", test_r3a_pipeline))
    results.append(check("Persist   : assessment stored in MongoDB", test_persistence))

    print("=" * 45)
    passed = sum(results)
    total = len(results)
    print(f"{passed}/{total} checks passed")

    if passed == total:
        print("\nPhase 7 VALIDATED — ready for Phase 8")
        sys.exit(0)
    else:
        print("\nPhase 7 FAILED — fix issues above before proceeding")
        sys.exit(1)


if __name__ == "__main__":
    main()
