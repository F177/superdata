"""Identify data quality issues — rule-based reasoning over a company snapshot."""
from __future__ import annotations

from typing import Any

REQUIRED_COMPANY_FIELDS = ["name", "description", "hq_country", "founded", "industry"]
REQUIRED_FINANCIAL_METRICS = ["revenue", "net_income"]


def reason(snapshot: dict[str, Any]) -> list[dict]:
    """
    Analyse the company snapshot and return a list of issues.
    Each issue: {type, field, severity, message}
    """
    issues: list[dict] = []
    doc = snapshot.get("company_doc") or {}

    # Missing required fields in the company document
    for field in REQUIRED_COMPANY_FIELDS:
        if not doc.get(field):
            severity = "high" if field in ("name", "hq_country") else "medium"
            issues.append({
                "type": "missing_field",
                "field": field,
                "severity": severity,
                "message": f"Field '{field}' is not populated",
            })

    # Missing financial metrics
    present_metrics = {row["metric"] for row in snapshot.get("financials", [])}
    for metric in REQUIRED_FINANCIAL_METRICS:
        if metric not in present_metrics:
            issues.append({
                "type": "missing_financial",
                "field": metric,
                "severity": "high",
                "message": f"Financial metric '{metric}' has no stored data",
            })

    # Active contradictions
    for contradiction in snapshot.get("contradictions", []):
        if contradiction.get("flagged"):
            issues.append({
                "type": "contradiction",
                "field": contradiction.get("metric", "unknown"),
                "severity": "high",
                "message": (
                    f"Contradiction on '{contradiction.get('metric')}': "
                    f"{contradiction.get('pct_diff', 0):.1f}% spread across sources"
                ),
            })

    # No graph relationships
    if not snapshot.get("relationships"):
        issues.append({
            "type": "no_relationships",
            "field": "graph",
            "severity": "low",
            "message": "No outgoing relationships in knowledge graph",
        })

    return issues
