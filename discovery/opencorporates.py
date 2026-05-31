"""OpenCorporates seed — searches public company registry via REST API.

Free tier: ~50 requests/day without an API key.
Strategy: one paginated search per jurisdiction, collect 100–500 companies each.
Set OC_API_KEY env var to lift rate limits.
"""
import os

import httpx

from .priority import score
from .queue import enqueue

API_BASE = "https://api.opencorporates.com/v0.4"

# Default jurisdictions — country-level codes used by OpenCorporates
DEFAULT_JURISDICTIONS = ["us_de", "gb", "de", "fr", "ca", "au", "sg", "nl"]


# Generic search terms that return broad results across jurisdictions.
# Empty q= is not supported by OC — a search term is required.
_SEARCH_TERMS = ["limited", "holdings", "group", "services", "international"]


def _search(jurisdiction: str, page: int = 1, per_page: int = 100) -> list[dict]:
    # Rotate through search terms to maximize breadth
    term = _SEARCH_TERMS[(page - 1) % len(_SEARCH_TERMS)]
    params: dict = {
        "q": term,
        "jurisdiction_code": jurisdiction,
        "per_page": per_page,
        "page": page,
        "format": "json",
    }
    api_key = os.getenv("OC_API_KEY")
    if api_key:
        params["api_token"] = api_key

    try:
        resp = httpx.get(
            f"{API_BASE}/companies/search",
            params=params,
            headers={"User-Agent": "SuperData Research admin@superdata.io"},
            timeout=30,
        )
        resp.raise_for_status()
    except Exception:
        return []

    companies = resp.json().get("results", {}).get("companies", [])
    stubs = []
    for item in companies:
        c = item.get("company", {})
        if not c.get("name"):
            continue
        stubs.append({
            "name": c["name"],
            "country": jurisdiction.split("_")[0].upper(),
            "jurisdiction": jurisdiction,
            "opencorporates_url": c.get("opencorporates_url"),
            "company_number": c.get("company_number"),
            "source": "opencorporates",
        })
    return stubs


def run(jurisdictions: list[str] | None = None, pages_per_jur: int = 5) -> int:
    """Fetch companies from multiple jurisdictions. Returns count added."""
    jurs = jurisdictions or DEFAULT_JURISDICTIONS
    added = 0
    for jur in jurs:
        for page in range(1, pages_per_jur + 1):
            stubs = _search(jur, page=page)
            if not stubs:
                break
            for stub in stubs:
                if enqueue(stub, score(stub)):
                    added += 1
    return added
