#!/usr/bin/env python3
"""Phase 1 validation — run inside Docker: docker compose run --rm celery python tests/validate_phase1.py"""

import sys
import uuid
from datetime import date, datetime


def check(name: str, fn) -> bool:
    try:
        fn()
        print(f"  [PASS] {name}")
        return True
    except Exception as e:
        print(f"  [FAIL] {name}: {e}")
        return False


# ── 1. MongoDB ────────────────────────────────────────────────────────────────

def test_mongodb():
    from core.db.mongo import get_db
    db = get_db()
    col = db["_validation"]
    col.drop()

    docs = [{"_id": str(uuid.uuid4()), "name": f"Company {i}", "_test": True} for i in range(10)]
    col.insert_many(docs)

    found = list(col.find({"_test": True}))
    assert len(found) == 10, f"Expected 10 docs, got {len(found)}"

    col.drop()


# ── 2. TimescaleDB ────────────────────────────────────────────────────────────

def test_timescaledb():
    from core.db.timescale import get_conn, put_conn

    conn = get_conn()
    try:
        cur = conn.cursor()
        rows = [
            ("_validation", "revenue", float(i * 1000), "USD", date(2024, (i % 12) + 1, 1), "test", 1.0)
            for i in range(100)
        ]
        cur.executemany(
            "INSERT INTO financial_ts (company_id, metric, value, currency, period, source, confidence)"
            " VALUES (%s, %s, %s, %s, %s, %s, %s)",
            rows,
        )
        conn.commit()

        cur.execute(
            "SELECT COUNT(*), AVG(value) FROM financial_ts WHERE company_id = '_validation'"
        )
        count, avg = cur.fetchone()
        assert count == 100, f"Expected 100 rows, got {count}"
        assert avg is not None, "AVG returned None"

        cur.execute("DELETE FROM financial_ts WHERE company_id = '_validation'")
        conn.commit()
    finally:
        put_conn(conn)


# ── 3. Qdrant ─────────────────────────────────────────────────────────────────

def test_qdrant():
    import numpy as np
    from qdrant_client.models import Distance, PointStruct, VectorParams

    from core.db.qdrant_db import get_client

    client = get_client()
    collection = "_validation"

    try:
        client.delete_collection(collection)
    except Exception:
        pass

    client.create_collection(
        collection_name=collection,
        vectors_config=VectorParams(size=1536, distance=Distance.COSINE),
    )

    rng = np.random.default_rng(42)
    vectors = rng.random((50, 1536), dtype=np.float32)
    points = [
        PointStruct(id=i, vector=vectors[i].tolist(), payload={"chunk": f"chunk-{i}"})
        for i in range(50)
    ]
    client.upsert(collection_name=collection, points=points)

    response = client.query_points(
        collection_name=collection,
        query=vectors[0].tolist(),
        limit=3,
    )
    results = response.points
    assert len(results) > 0, "No results returned"
    assert results[0].id == 0, f"Top result should be itself (id=0), got id={results[0].id}"

    client.delete_collection(collection)


# ── 4. Neo4j ──────────────────────────────────────────────────────────────────

def test_neo4j():
    from core.db.neo4j_db import run

    run("MATCH (n:_ValidationCompany) DETACH DELETE n")
    run("MATCH (n:_ValidationPerson) DETACH DELETE n")

    run(
        "CREATE (:_ValidationCompany {name: 'Acme Corp'})"
        "-[:HAS_CEO {since: '2023-01-01'}]->"
        "(:_ValidationPerson {name: 'Jane Doe'})"
    )

    results = run(
        "MATCH (c:_ValidationCompany)-[:HAS_CEO]->(p:_ValidationPerson)"
        " RETURN c.name AS company, p.name AS person"
    )
    assert len(results) == 1, f"Expected 1 result, got {len(results)}"
    assert results[0]["company"] == "Acme Corp"
    assert results[0]["person"] == "Jane Doe"

    run("MATCH (n:_ValidationCompany) DETACH DELETE n")
    run("MATCH (n:_ValidationPerson) DETACH DELETE n")


# ── 5. Celery ─────────────────────────────────────────────────────────────────

def test_celery():
    from workers.celery_app import app

    result = app.send_task("workers.celery_app.ping")
    value = result.get(timeout=5)
    assert value == "pong", f"Expected 'pong', got {value!r}"


# ── Runner ────────────────────────────────────────────────────────────────────

def main():
    print("SuperData — Phase 1 Validation")
    print("=" * 45)

    checks = [
        ("MongoDB   : insert/read 10 company docs", test_mongodb),
        ("TimescaleDB: insert 100 rows + aggregate", test_timescaledb),
        ("Qdrant    : 50 vectors + similarity search", test_qdrant),
        ("Neo4j     : Company→Person edge + traversal", test_neo4j),
        ("Celery    : task picked up within 5 seconds", test_celery),
    ]

    results = [check(name, fn) for name, fn in checks]

    print("=" * 45)
    passed = sum(results)
    total = len(results)
    print(f"{passed}/{total} checks passed")

    if passed == total:
        print("\nPhase 1 VALIDATED — ready for Phase 2")
        sys.exit(0)
    else:
        print("\nPhase 1 FAILED — fix issues above before proceeding")
        sys.exit(1)


if __name__ == "__main__":
    main()
