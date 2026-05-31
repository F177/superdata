"""R³A quality pipeline: Retrieve → Reason → Reconcile → Assess."""
from __future__ import annotations

from quality.retrieve import retrieve
from quality.reason import reason
from quality.reconcile import reconcile_company
from quality.assess import assess_and_store


def run_r3a(company_id: str) -> dict:
    """
    Execute the full R³A pipeline for one company.
    Returns the quality assessment dict.
    """
    snapshot = retrieve(company_id)
    issues = reason(snapshot)
    reconciled = reconcile_company(snapshot)
    assessment = assess_and_store(snapshot, reconciled, issues)
    return assessment
