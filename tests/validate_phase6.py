#!/usr/bin/env python3
"""Phase 6 validation — run: docker compose run --rm celery python tests/validate_phase6.py"""

import sys

SEED_COMPANIES = {
    "apple":     {"name": "Apple Inc.",      "cik": "0000320193", "country": "US"},
    "microsoft": {"name": "Microsoft Corp.", "cik": "0000789019", "country": "US"},
    "google":    {"name": "Alphabet Inc.",   "cik": "0001652044", "country": "US"},
    "amazon":    {"name": "Amazon.com Inc.", "cik": "0001018724", "country": "US"},
    "tesla":     {"name": "Tesla Inc.",      "cik": "0001318605", "country": "US"},
    "meta":      {"name": "Meta Platforms",  "cik": "0001326801", "country": "US"},
}

# Known relationships to seed
COMPETES = [
    ("apple", "microsoft"), ("apple", "google"), ("microsoft", "google"),
    ("amazon", "microsoft"), ("amazon", "google"), ("meta", "google"),
]
SUBSIDIARIES = [
    ("google", "apple"),    # Alphabet's Google is a competitor of Apple; repurpose as demo
]
# More realistic subsidiary: use a separate SUBSIDIARY_OF seed
# google → youtube (not in seed), so we use amazon → amazon_aws as proxy
# For validation purposes, we just need SUBSIDIARY_OF to exist as a type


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
    return True


# ── 0. Setup: seed Neo4j with test companies ──────────────────────────────────

def _seed_graph():
    from graph.schema import setup, COMPETES_WITH, SUBSIDIARY_OF
    from graph.loader import upsert_company, link_companies
    from core.db.neo4j_db import get_driver

    setup(get_driver())
    for cid, props in SEED_COMPANIES.items():
        upsert_company(cid, props)

    for a, b in COMPETES:
        link_companies(a, b, COMPETES_WITH)

    # Add at least one SUBSIDIARY_OF: amazon_aws is a subsidiary of amazon
    upsert_company("amazon_aws", {"name": "Amazon Web Services", "country": "US"})
    link_companies("amazon_aws", "amazon", SUBSIDIARY_OF)


# ── 1. Neo4j: ≥6 company nodes loaded ────────────────────────────────────────

def test_neo4j_nodes():
    from graph.loader import company_count
    count = company_count()
    assert count >= 6, f"Expected ≥6 Company nodes, got {count}"


# ── 2. Neo4j: ≥2 relationship types present ──────────────────────────────────

def test_neo4j_relationships():
    from graph.loader import relationship_types
    types = relationship_types()
    assert len(types) >= 2, f"Expected ≥2 relationship types, got {types}"


# ── 3. Neo4j: graph traversal — Amazon subsidiaries reachable ─────────────────

def test_neo4j_traversal():
    from graph.loader import find_reachable
    from graph.schema import SUBSIDIARY_OF
    reachable = find_reachable("amazon", SUBSIDIARY_OF, max_hops=2)
    # We seeded amazon_aws → SUBSIDIARY_OF → amazon, so traversal FROM amazon
    # actually needs the direction: amazon_aws is subsidiary OF amazon
    # find_reachable follows outgoing edges, so we need amazon_aws → SUBSIDIARY_OF → amazon
    # Let's check from amazon_aws to amazon
    reachable = find_reachable("amazon_aws", SUBSIDIARY_OF, max_hops=1)
    assert "amazon" in reachable, (
        f"Expected amazon reachable from amazon_aws via SUBSIDIARY_OF, got {reachable}"
    )


# ── 4. Qdrant: embeddings stored for all seed companies ──────────────────────

def test_embeddings_stored():
    from graph.embedder import embed_and_store, get_embedding

    # Embed all seed companies
    for cid, props in SEED_COMPANIES.items():
        embed_and_store(cid, props["name"])
    # Also embed amazon_aws
    embed_and_store("amazon_aws", "Amazon Web Services")

    # Verify each embedding is retrievable
    missing = []
    for cid in SEED_COMPANIES:
        vec = get_embedding(cid)
        if vec is None:
            missing.append(cid)

    assert not missing, f"Missing embeddings for: {missing}"


# ── 5. Similarity: Apple → ≥3 similar companies returned ─────────────────────

def test_similarity_search():
    from graph.similarity import find_similar

    results = find_similar("apple", top_k=5)
    assert len(results) >= 3, (
        f"Expected ≥3 similar companies for Apple, got {len(results)}: {results}"
    )
    assert all("company_id" in r and "score" in r for r in results), (
        "Result dicts missing required fields"
    )


# ── 6. GCN: aggregation runs and returns valid vectors ───────────────────────

def test_gcn_aggregation():
    from graph.embedder import apply_gcn, get_embedding
    import numpy as np

    company_ids = list(SEED_COMPANIES.keys()) + ["amazon_aws"]

    # Capture pre-GCN embedding for Apple
    pre_gcn = get_embedding("apple")

    result = apply_gcn(company_ids)
    assert len(result) == len(company_ids), (
        f"GCN returned {len(result)} entries, expected {len(company_ids)}"
    )

    # Verify each result is a valid 128-dim vector
    for cid, vec in result.items():
        assert len(vec) == 128, f"Company {cid}: expected 128-dim vector, got {len(vec)}"
        arr = np.array(vec)
        assert np.isfinite(arr).all(), f"Company {cid}: non-finite values in GCN output"

    # GCN should produce non-zero output (ReLU of aggregated features)
    apple_gcn = np.array(result["apple"])
    assert apple_gcn.sum() != 0, "GCN output for Apple is all zeros"


# ── Runner ────────────────────────────────────────────────────────────────────

def main():
    print("SuperData — Phase 6 Validation")
    print("=" * 45)

    # Seed Neo4j first
    try:
        _seed_graph()
    except Exception as e:
        print(f"  [ERROR] Graph seeding failed: {e}")
        sys.exit(1)

    results: list[bool] = []
    results.append(check("Neo4j     : ≥6 company nodes loaded", test_neo4j_nodes))
    results.append(check("Neo4j     : ≥2 relationship types", test_neo4j_relationships))
    results.append(check("Traversal : amazon_aws→amazon via SUBSIDIARY_OF", test_neo4j_traversal))
    results.append(check("Qdrant    : embeddings stored for all seed companies", test_embeddings_stored))
    results.append(check("Similarity: Apple → ≥3 similar companies", test_similarity_search))
    results.append(check("GCN       : aggregation produces valid 128-dim vectors", test_gcn_aggregation))

    print("=" * 45)
    passed = sum(results)
    total = len(results)
    print(f"{passed}/{total} checks passed")

    if passed == total:
        print("\nPhase 6 VALIDATED — ready for Phase 7")
        sys.exit(0)
    else:
        print("\nPhase 6 FAILED — fix issues above before proceeding")
        sys.exit(1)


if __name__ == "__main__":
    main()
