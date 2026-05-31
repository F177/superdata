"""Contradiction detector — flags when the same metric from two sources differs >5%.

Checks TimescaleDB for conflicting financial values and marks them in MongoDB.
"""
from __future__ import annotations

from datetime import date

from core.db.mongo import get_db
from core.db.timescale import get_conn


def check_metric(company_id: str, metric: str, period: date) -> dict | None:
    """
    Compare all stored values for (company_id, metric, period).
    If max and min differ by more than THRESHOLD, return a contradiction dict.
    """
    THRESHOLD = 0.05  # 5%

    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT source, value
                FROM financial_ts
                WHERE company_id = %s AND metric = %s AND period = %s
                  AND value IS NOT NULL
                """,
                (company_id, metric, period),
            )
            rows = cur.fetchall()

    if len(rows) < 2:
        return None  # need ≥2 sources to detect contradiction

    values = {source: float(value) for source, value in rows}
    vals = list(values.values())
    max_val, min_val = max(vals), min(vals)

    if min_val == 0:
        return None

    pct_diff = float(abs(max_val - min_val) / min_val)
    if pct_diff <= THRESHOLD:
        return None

    contradiction = {
        "company_id": company_id,
        "metric": metric,
        "period": period.isoformat(),
        "pct_diff": round(pct_diff * 100, 2),
        "values": values,
        "flagged": True,
    }

    get_db()["contradictions"].insert_one(contradiction)
    return contradiction


def check_all_metrics(company_id: str) -> list[dict]:
    """Check all metrics for a company and return any contradictions found."""
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT DISTINCT metric, period
                FROM financial_ts
                WHERE company_id = %s
                """,
                (company_id,),
            )
            combos = cur.fetchall()

    contradictions = []
    for metric, period in combos:
        result = check_metric(company_id, metric, period)
        if result:
            contradictions.append(result)
    return contradictions
