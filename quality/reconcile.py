"""Resolve contradictions using source confidence hierarchy."""
from __future__ import annotations

from typing import Any

# Source confidence hierarchy (matches Phase 5 provenance design)
SOURCE_CONFIDENCE: dict[str, float] = {
    "sec_edgar":       1.00,
    "gleif":           0.95,
    "companies_house": 0.93,
    "website":         0.75,
    "news_wire":       0.60,
    "llm_extracted":   0.50,
}


def reconcile_financials(financials: list[dict]) -> dict[str, dict]:
    """
    For each metric, keep the row from the highest-confidence source.
    Confidence is resolved from SOURCE_CONFIDENCE first, falling back to
    the stored confidence column.
    Returns {metric: {value, source, confidence, period}}.
    """
    best: dict[str, dict] = {}
    for row in financials:
        metric = row["metric"]
        conf = SOURCE_CONFIDENCE.get(row["source"], row.get("confidence", 0.5))
        if metric not in best or conf > best[metric]["confidence"]:
            best[metric] = {
                "value": row["value"],
                "source": row["source"],
                "confidence": conf,
                "period": row.get("period"),
            }
    return best


def reconcile_company(snapshot: dict[str, Any]) -> dict[str, Any]:
    """
    Return a reconciled view of all company data.
    Financial contradictions are resolved: highest-confidence source wins.
    """
    financials = reconcile_financials(snapshot.get("financials", []))
    doc = snapshot.get("company_doc") or {}

    return {
        "company_id": snapshot["company_id"],
        "name": doc.get("name") or snapshot["company_id"],
        "financials": financials,
        "contradictions_resolved": len(snapshot.get("contradictions", [])),
        "relationships": snapshot.get("relationships", []),
    }
