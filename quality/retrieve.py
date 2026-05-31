"""Retrieve all available data for a company from every store."""
from __future__ import annotations

from typing import Any


def retrieve(company_id: str) -> dict[str, Any]:
    """
    Aggregate a company snapshot from MongoDB, TimescaleDB, Neo4j.
    Returns a dict with keys: company_id, company_doc, financials,
                              relationships, contradictions.
    """
    from core.db.mongo import get_db
    from core.db.timescale import get_conn
    from core.db.neo4j_db import run as neo4j_run

    snapshot: dict[str, Any] = {"company_id": company_id}

    # MongoDB company document
    db = get_db()
    snapshot["company_doc"] = db["companies"].find_one(
        {"company_id": company_id}, {"_id": 0}
    )

    # TimescaleDB financials
    try:
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT metric, value, source, period, confidence
                    FROM financial_ts
                    WHERE company_id = %s
                    ORDER BY period DESC LIMIT 100
                    """,
                    (company_id,),
                )
                rows = cur.fetchall()
        snapshot["financials"] = [
            {
                "metric": r[0],
                "value": float(r[1]),
                "source": r[2],
                "period": r[3].isoformat() if r[3] else None,
                "confidence": float(r[4]),
            }
            for r in rows
        ]
    except Exception:
        snapshot["financials"] = []

    # Neo4j graph relationships
    try:
        rows = neo4j_run(
            "MATCH (c:Company {company_id: $id})-[r]->(b) "
            "RETURN type(r) AS rel_type, b.company_id AS to_id, b.name AS to_name",
            id=company_id,
        )
        snapshot["relationships"] = [
            {"rel": r["rel_type"], "to": r["to_id"], "name": r["to_name"]}
            for r in rows
        ]
    except Exception:
        snapshot["relationships"] = []

    # MongoDB contradictions
    snapshot["contradictions"] = list(
        db["contradictions"].find({"company_id": company_id}, {"_id": 0})
    )

    return snapshot
