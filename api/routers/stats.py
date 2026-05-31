"""Aggregate stats endpoints for the dashboard."""
from fastapi import APIRouter

router = APIRouter(prefix="/stats", tags=["stats"])


@router.get("")
def get_stats():
    from core.db.mongo import get_db
    from core.db.timescale import get_conn
    from graph.loader import company_count

    db = get_db()

    assessment_count = db["quality_assessments"].count_documents({})
    contradiction_count = db["contradictions"].count_documents({"flagged": True})

    # Average quality score
    pipeline = [{"$group": {"_id": None, "avg": {"$avg": "$quality_score"}}}]
    agg = list(db["quality_assessments"].aggregate(pipeline))
    avg_quality = round(agg[0]["avg"], 3) if agg else 0.0

    # Neo4j company node count
    try:
        neo4j_companies = company_count()
    except Exception:
        neo4j_companies = 0

    # Redis queue size
    try:
        from discovery.queue import size as queue_size
        queue_depth = queue_size()
    except Exception:
        queue_depth = 0

    # TimescaleDB row count
    try:
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT COUNT(*) FROM financial_ts")
                ts_rows = cur.fetchone()[0]
    except Exception:
        ts_rows = 0

    return {
        "neo4j_companies": neo4j_companies,
        "assessment_count": assessment_count,
        "avg_quality_score": avg_quality,
        "queue_depth": queue_depth,
        "contradiction_count": contradiction_count,
        "financial_ts_rows": ts_rows,
    }


@router.get("/quality-distribution")
def quality_distribution():
    from core.db.mongo import get_db

    db = get_db()
    buckets = [
        {"label": "0–20%", "min": 0.0,  "max": 0.2},
        {"label": "20–40%", "min": 0.2, "max": 0.4},
        {"label": "40–60%", "min": 0.4, "max": 0.6},
        {"label": "60–80%", "min": 0.6, "max": 0.8},
        {"label": "80–100%","min": 0.8, "max": 1.01},
    ]
    result = []
    for b in buckets:
        count = db["quality_assessments"].count_documents({
            "quality_score": {"$gte": b["min"], "$lt": b["max"]}
        })
        result.append({"label": b["label"], "count": count})
    return result


@router.get("/recent")
def recent_assessments(limit: int = 15):
    from core.db.mongo import get_db

    db = get_db()
    docs = list(
        db["quality_assessments"]
        .find({}, {"_id": 0, "company_id": 1, "quality_score": 1,
                   "needs_recrawl": 1, "issues_count": 1, "assessed_at": 1})
        .sort("assessed_at", -1)
        .limit(limit)
    )
    return docs
