"""Compute and persist the quality score for a company."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

_SEVERITY_PENALTY = {"high": 0.15, "medium": 0.08, "low": 0.02}
RECRAWL_THRESHOLD = 0.5


def _compute_score(
    reconciled: dict[str, Any],
    issues: list[dict],
) -> float:
    score = 1.0

    for issue in issues:
        score -= _SEVERITY_PENALTY.get(issue.get("severity", "low"), 0.05)

    # Bonus: financial coverage (up to +0.2)
    financial_count = len(reconciled.get("financials", {}))
    score += min(financial_count / 5.0 * 0.2, 0.2)

    # Bonus: graph connections (up to +0.1)
    rel_count = len(reconciled.get("relationships", []))
    score += min(rel_count / 5.0 * 0.1, 0.1)

    return round(min(max(score, 0.0), 1.0), 4)


def assess_and_store(
    snapshot: dict[str, Any],
    reconciled: dict[str, Any],
    issues: list[dict],
) -> dict[str, Any]:
    """Compute quality score and upsert the assessment into MongoDB."""
    from core.db.mongo import get_db

    quality_score = _compute_score(reconciled, issues)
    needs_recrawl = quality_score < RECRAWL_THRESHOLD or any(
        i.get("severity") == "high" for i in issues
    )

    assessment = {
        "company_id": snapshot["company_id"],
        "quality_score": quality_score,
        "needs_recrawl": needs_recrawl,
        "issues_count": len(issues),
        "issues": issues[:10],
        "financial_metrics": list(reconciled.get("financials", {}).keys()),
        "assessed_at": datetime.now(timezone.utc).isoformat(),
    }

    get_db()["quality_assessments"].replace_one(
        {"company_id": snapshot["company_id"]},
        assessment,
        upsert=True,
    )
    return assessment
