"""
Entity deduplication — two layers:
  1. Hard identifier match via Redis cache  (O(1), deterministic)
  2. Fuzzy name match via MongoDB           (within same country block)
"""
from rapidfuzz import fuzz

from core.db.mongo import get_db
from core.db.redis_db import get_client as get_redis

# Identifiers we index in Redis
KNOWN_ID_TYPES = {"lei", "cik", "isin", "vat", "companies_house_id", "wikidata_id", "opencorporates_id"}

FUZZY_AUTO_MERGE   = 92   # score >= this → merge automatically
FUZZY_REVIEW_FLOOR = 80   # score in [80,92) → flag for human review


# ── Redis identifier cache ────────────────────────────────────────────────────

def _redis_key(id_type: str, id_value: str) -> str:
    return f"id:{id_type}:{id_value.strip().upper()}"


def register(company_id: str, identifiers: dict[str, str]) -> None:
    """Store every known identifier → company_id in Redis."""
    r = get_redis()
    pipe = r.pipeline()
    for id_type, id_value in identifiers.items():
        if id_type in KNOWN_ID_TYPES and id_value:
            pipe.set(_redis_key(id_type, id_value), company_id)
    pipe.execute()


def _identifier_hit(identifiers: dict[str, str]) -> str | None:
    """Return existing company_id if any identifier matches, else None."""
    r = get_redis()
    for id_type, id_value in identifiers.items():
        if id_type not in KNOWN_ID_TYPES or not id_value:
            continue
        hit = r.get(_redis_key(id_type, id_value))
        if hit:
            return hit.decode() if isinstance(hit, bytes) else hit
    return None


# ── Fuzzy name match ──────────────────────────────────────────────────────────

def _fuzzy_score(name_a: str, name_b: str) -> float:
    """Weighted combination of token_sort (word-order agnostic) + partial (abbreviation-friendly)."""
    return (
        fuzz.token_sort_ratio(name_a, name_b) * 0.6
        + fuzz.partial_ratio(name_a, name_b) * 0.4
    )


def _fuzzy_hit(name: str, country: str | None) -> tuple[str | None, float]:
    """
    Search MongoDB for a name match within the same country block.
    Returns (company_id, score) or (None, 0).
    """
    if not name or not country:
        return None, 0.0

    db = get_db()
    query = {"hq_country.value": country}
    # Pull only the fields we need — avoids loading full documents
    candidates = db["companies"].find(query, {"_id": 1, "name.value": 1})

    best_id, best_score = None, 0.0
    for doc in candidates:
        candidate_name = (doc.get("name") or {}).get("value", "")
        if not candidate_name:
            continue
        score = _fuzzy_score(name, candidate_name)
        if score > best_score:
            best_score = score
            best_id = str(doc["_id"])

    if best_score >= FUZZY_AUTO_MERGE:
        return best_id, best_score
    return None, best_score


# ── Public API ────────────────────────────────────────────────────────────────

class DedupResult:
    __slots__ = ("company_id", "action", "score")

    def __init__(self, company_id: str | None, action: str, score: float = 0.0):
        self.company_id = company_id
        self.action = action   # "identifier_match" | "fuzzy_match" | "review" | "new"
        self.score = score


def find_existing(
    name: str,
    identifiers: dict[str, str],
    country: str | None = None,
) -> DedupResult:
    """
    Determine if this company already exists in the system.

    Actions:
      identifier_match — hard match on LEI/CIK/ISIN etc.
      fuzzy_match      — name similarity >= 92, same country
      review           — score in [80, 92), needs human check
      new              — no match found, safe to create
    """
    # Layer 1 — hard identifier match
    existing_id = _identifier_hit(identifiers)
    if existing_id:
        return DedupResult(existing_id, "identifier_match", 100.0)

    # Layer 2 — fuzzy name match
    matched_id, score = _fuzzy_hit(name, country)
    if matched_id:
        return DedupResult(matched_id, "fuzzy_match", score)

    if score >= FUZZY_REVIEW_FLOOR:
        return DedupResult(matched_id, "review", score)

    return DedupResult(None, "new", score)
