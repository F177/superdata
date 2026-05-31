"""
Data quality scorer — three dimensions from Reis & Housley:
  Accuracy    (0.4 weight): mean confidence of populated fields
  Completeness(0.4 weight): filled fields / expected fields for this company tier
  Timeliness  (0.2 weight): fraction of fields still within their TTL window
"""
from datetime import datetime, timezone

from core.models.company import Company
from core.models.provenance import ProvenanceField

# Days before a field is considered stale
TTL_DAYS: dict[str, int] = {
    "financials":  92,
    "headcount":   30,
    "leadership":  30,
    "description": 180,
    "news":        1,
    "patent":      365,
}

# Maps Company field name → TTL category
FIELD_TTL: dict[str, str] = {
    "name":        "description",
    "description": "description",
    "founded":     "description",
    "hq_country":  "description",
    "hq_city":     "description",
    "industry":    "description",
    "website":     "description",
    "employees":   "headcount",
}

# Minimum expected fields per company tier
TIER_FIELDS: dict[str, set[str]] = {
    "public":  {"name", "description", "founded", "hq_country", "hq_city", "employees", "industry", "website"},
    "private": {"name", "description", "founded", "hq_country", "industry", "website"},
    "shell":   {"name", "hq_country"},
}


def _infer_tier(company: Company) -> str:
    if "cik" in company.identifiers or "isin" in company.identifiers:
        return "public"
    if company.employees and (company.employees.value or 0) > 10:
        return "private"
    return "shell"


def _all_provenance_fields(company: Company) -> list[tuple[str, ProvenanceField]]:
    return [
        (name, getattr(company, name))
        for name in FIELD_TTL
        if getattr(company, name) is not None
    ]


def _accuracy(fields: list[tuple[str, ProvenanceField]]) -> float:
    if not fields:
        return 0.0
    return sum(f.confidence for _, f in fields) / len(fields)


def _completeness(company: Company, fields: list[tuple[str, ProvenanceField]]) -> float:
    tier = _infer_tier(company)
    expected = TIER_FIELDS[tier]
    filled = {name for name, _ in fields}
    return len(filled & expected) / len(expected)


def _timeliness(fields: list[tuple[str, ProvenanceField]]) -> float:
    if not fields:
        return 0.0
    now = datetime.now(timezone.utc)
    scores = []
    for name, field in fields:
        ttl = TTL_DAYS.get(FIELD_TTL.get(name, "description"), 180)
        scraped = field.scraped_at
        if scraped.tzinfo is None:
            scraped = scraped.replace(tzinfo=timezone.utc)
        age_days = (now - scraped).days
        scores.append(1.0 if age_days <= ttl else 0.0)
    return sum(scores) / len(scores)


def score(company: Company) -> float:
    """Return a quality score in [0.0, 1.0]."""
    fields = _all_provenance_fields(company)
    acc  = _accuracy(fields)
    comp = _completeness(company, fields)
    time = _timeliness(fields)
    return round(0.4 * acc + 0.4 * comp + 0.2 * time, 4)


def score_breakdown(company: Company) -> dict:
    """Return the three dimensions individually for debugging."""
    fields = _all_provenance_fields(company)
    return {
        "accuracy":     round(_accuracy(fields), 4),
        "completeness": round(_completeness(company, fields), 4),
        "timeliness":   round(_timeliness(fields), 4),
        "overall":      score(company),
        "tier":         _infer_tier(company),
        "fields_found": len(fields),
    }
