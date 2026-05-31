"""
Conflict resolution and golden record merging.
Priority chain: higher score wins the active slot; loser goes to history.
"""
from datetime import datetime
from typing import Any

from core.models.company import Company
from core.models.provenance import ProvenanceField

SOURCE_PRIORITY: dict[str, float] = {
    "sec_edgar":       1.00,
    "gleif":           0.95,
    "companies_house": 0.93,
    "wikidata":        0.85,
    "opencorporates":  0.80,
    "company_website": 0.75,
    "yahoo_finance":   0.70,
    "news_wire":       0.60,
    "llm_extracted":   0.50,
}

# Fields that live on Company as ProvenanceField attributes
PROVENANCE_FIELDS = {
    "name", "description", "founded", "hq_country",
    "hq_city", "employees", "industry", "website",
}


def update_field(
    company: Company,
    field_name: str,
    new_value: Any,
    source: str,
    scraped_at: datetime,
    confidence: float,
) -> str:
    """
    Update one ProvenanceField on a Company.
    Returns: "created" | "promoted" | "archived"
    """
    if field_name not in PROVENANCE_FIELDS:
        raise ValueError(f"Unknown provenance field: {field_name!r}")

    existing: ProvenanceField | None = getattr(company, field_name)

    if existing is None:
        setattr(company, field_name, ProvenanceField(
            value=new_value,
            source=source,
            scraped_at=scraped_at,
            confidence=confidence,
        ))
        return "created"

    existing_priority = SOURCE_PRIORITY.get(existing.source, 0.0)
    new_priority = SOURCE_PRIORITY.get(source, 0.0)

    if new_priority >= existing_priority:
        # Archive current active value, promote incoming
        existing.history.append({
            "value": existing.value,
            "source": existing.source,
            "scraped_at": existing.scraped_at.isoformat(),
            "confidence": existing.confidence,
        })
        existing.value = new_value
        existing.source = source
        existing.scraped_at = scraped_at
        existing.confidence = confidence
        return "promoted"
    else:
        # Incoming is lower priority — store in history only
        existing.history.append({
            "value": new_value,
            "source": source,
            "scraped_at": scraped_at.isoformat(),
            "confidence": confidence,
            "note": "lower_priority",
        })
        return "archived"


def merge_into(
    company: Company,
    fields: dict[str, Any],
    source: str,
    scraped_at: datetime | None = None,
) -> dict[str, str]:
    """
    Apply a dict of {field_name: value} to a Company using conflict resolution.
    Returns a summary {field_name: "created"|"promoted"|"archived"}.
    """
    ts = scraped_at or datetime.utcnow()
    confidence = SOURCE_PRIORITY.get(source, 0.5)
    results = {}
    for field_name, value in fields.items():
        if value is None:
            continue
        results[field_name] = update_field(company, field_name, value, source, ts, confidence)
    return results
