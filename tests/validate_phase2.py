#!/usr/bin/env python3
"""Phase 2 validation — run inside Docker: docker compose run --rm celery python tests/validate_phase2.py"""

import sys
import uuid
from datetime import datetime, timezone

from core.models.company import Company
from core.models.provenance import ProvenanceField
from core.merger import update_field, merge_into, SOURCE_PRIORITY
from core.quality import score, score_breakdown


def check(name: str, fn) -> bool:
    try:
        fn()
        print(f"  [PASS] {name}")
        return True
    except Exception as e:
        print(f"  [FAIL] {name}: {e}")
        return False


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _company(cik: str | None = None) -> Company:
    c = Company()
    if cik:
        c.identifiers["cik"] = cik
    return c


# ── 1. Deduplication: same company from 2 sources → one record ───────────────

def test_dedup_merges():
    from core.dedup import register, find_existing, DedupResult

    company_id = str(uuid.uuid4())
    identifiers = {"lei": "TESTLEI0001", "cik": "9999001"}
    register(company_id, identifiers)

    # Hit via LEI
    result = find_existing("Acme Corp", {"lei": "TESTLEI0001"}, country="US")
    assert result.action == "identifier_match", f"Expected identifier_match, got {result.action}"
    assert result.company_id == company_id

    # Hit via CIK (different identifier, same company)
    result2 = find_existing("Acme Corp", {"cik": "9999001"}, country="US")
    assert result2.action == "identifier_match"
    assert result2.company_id == company_id, "CIK lookup should resolve to same company_id"


# ── 2. Field conflict: higher-priority source wins ────────────────────────────

def test_conflict_resolution():
    company = _company()
    ts = _now()

    # First: lower-priority source sets the field
    update_field(company, "name", "Acme Corporation", "llm_extracted", ts, 0.5)
    assert company.name.value == "Acme Corporation"
    assert company.name.source == "llm_extracted"

    # Then: higher-priority source arrives → should promote
    result = update_field(company, "name", "ACME CORP INC", "sec_edgar", ts, 1.0)
    assert result == "promoted", f"Expected 'promoted', got {result!r}"
    assert company.name.value == "ACME CORP INC"
    assert company.name.source == "sec_edgar"

    # Lower-priority source that arrives later → should be archived, not promoted
    result2 = update_field(company, "name", "acme corp", "news_wire", ts, 0.6)
    assert result2 == "archived", f"Expected 'archived', got {result2!r}"
    assert company.name.value == "ACME CORP INC", "news_wire should not override sec_edgar"


# ── 3. Historical versioning: old value preserved in history ──────────────────

def test_history_preserved():
    company = _company()
    ts = _now()

    update_field(company, "hq_city", "San Francisco", "company_website", ts, 0.75)
    update_field(company, "hq_city", "Palo Alto", "sec_edgar", ts, 1.0)

    assert company.hq_city.value == "Palo Alto", "SEC value should be active"
    assert len(company.hq_city.history) == 1, "Old value should be in history"
    assert company.hq_city.history[0]["value"] == "San Francisco"
    assert company.hq_city.history[0]["source"] == "company_website"
    assert "scraped_at" in company.hq_city.history[0], "History entry must have scraped_at"


# ── 4. Quality score: 10 companies, scores look sensible ─────────────────────

def test_quality_scores():
    ts = _now()

    # Rich public company — should score high
    rich = Company(identifiers={"cik": "0000001", "isin": "US0000001"})
    merge_into(rich, {
        "name": "Omega Corp", "description": "A large industrial company",
        "founded": 1990, "hq_country": "US", "hq_city": "New York",
        "employees": 50000, "industry": "Industrials", "website": "https://omega.com",
    }, source="sec_edgar", scraped_at=ts)
    rich_score = score(rich)
    assert rich_score >= 0.7, f"Rich public company should score >= 0.7, got {rich_score}"

    # Bare shell company — should score low
    shell = Company(identifiers={})
    update_field(shell, "name", "Shell Holdings Ltd", "opencorporates", ts, 0.80)
    shell_score = score(shell)
    assert shell_score < rich_score, f"Shell should score lower than rich ({shell_score} vs {rich_score})"

    # All scores in valid range
    for i in range(8):
        c = Company()
        update_field(c, "name", f"Company {i}", "wikidata", ts, 0.85)
        s = score(c)
        assert 0.0 <= s <= 1.0, f"Score out of range: {s}"

    # Breakdown has all expected keys
    breakdown = score_breakdown(rich)
    assert all(k in breakdown for k in ("accuracy", "completeness", "timeliness", "overall", "tier"))


# ── 5. LEI lookup resolves to same entity as CIK lookup ──────────────────────

def test_identifier_cross_reference():
    from core.dedup import register, find_existing

    company_id = str(uuid.uuid4())
    register(company_id, {"lei": "XREFTEST001", "cik": "XREFTEST001CIK"})

    via_lei = find_existing("Test Corp", {"lei": "XREFTEST001"})
    via_cik = find_existing("Test Corp", {"cik": "XREFTEST001CIK"})

    assert via_lei.company_id == via_cik.company_id == company_id, (
        f"LEI→{via_lei.company_id} and CIK→{via_cik.company_id} should both resolve to {company_id}"
    )


# ── Runner ────────────────────────────────────────────────────────────────────

def main():
    print("SuperData — Phase 2 Validation")
    print("=" * 45)

    checks = [
        ("Dedup     : same company from 2 sources → 1 record", test_dedup_merges),
        ("Conflict  : higher-priority source wins field", test_conflict_resolution),
        ("History   : old value preserved with timestamp", test_history_preserved),
        ("Quality   : scores in [0,1], rich > shell", test_quality_scores),
        ("Cross-ref : LEI + CIK resolve to same company_id", test_identifier_cross_reference),
    ]

    results = [check(name, fn) for name, fn in checks]

    print("=" * 45)
    passed = sum(results)
    total = len(results)
    print(f"{passed}/{total} checks passed")

    if passed == total:
        print("\nPhase 2 VALIDATED — ready for Phase 3")
        sys.exit(0)
    else:
        print("\nPhase 2 FAILED — fix issues above before proceeding")
        sys.exit(1)


if __name__ == "__main__":
    main()
