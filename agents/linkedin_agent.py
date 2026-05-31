"""LinkedIn agent — company profile metadata.

LinkedIn's ToS prohibits automated scraping. This agent:
1. Records the LinkedIn company URL in the company's source_map (no scraping).
2. Performs a limited public page fetch only (the public "about" section that
   Google indexes) using curl_cffi chrome impersonation.
3. Any LinkedIn data is labeled confidence=0.5 (unverified / inferred).

Full LinkedIn integration would require Sales Navigator API or a licensed
data provider — out of scope for the open-source phase.
"""
from __future__ import annotations

import re

from scrapers.http_client import fetch
from scrapers.http_client import FetchError, RobotsDisallowed

LINKEDIN_URL_RE = re.compile(
    r"https?://(?:www\.)?linkedin\.com/company/([a-zA-Z0-9_-]+)/?",
)


def find_linkedin_url(company_name: str) -> str | None:
    """
    Search for LinkedIn company URL using a search engine query.
    Returns None if not found or blocked.
    """
    query = f"site:linkedin.com/company {company_name}"
    search_url = f"https://duckduckgo.com/html/?q={query.replace(' ', '+')}"
    try:
        resp = fetch(search_url, store=False)
        if resp.status_code != 200:
            return None
        m = LINKEDIN_URL_RE.search(resp.text)
        return m.group(0) if m else None
    except (FetchError, RobotsDisallowed, Exception):
        return None


def run(company_id: str, company_name: str) -> dict | None:
    """
    Attempt to locate the LinkedIn company URL. No scraping of profile data.
    Returns {linkedin_url: str, slug: str} or None.
    """
    url = find_linkedin_url(company_name)
    if not url:
        return None
    m = LINKEDIN_URL_RE.match(url)
    slug = m.group(1) if m else None
    return {"linkedin_url": url, "slug": slug, "confidence": 0.5}
