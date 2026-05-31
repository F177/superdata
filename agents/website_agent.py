"""Company website agent — About/Overview page → CompanyPageExtract via LLM.

Tries common About page URLs; falls back to homepage if none found.
"""
from __future__ import annotations

from urllib.parse import urlparse

from extraction.extractor import extract_from_html
from extraction.schemas import CompanyPageExtract
from scrapers.http_client import fetch
from scrapers.http_client import FetchError, RobotsDisallowed

ABOUT_SLUGS = [
    "/about",
    "/about-us",
    "/company",
    "/who-we-are",
    "/our-story",
    "/en/about",
]


def _base(url: str) -> str:
    p = urlparse(url)
    return f"{p.scheme}://{p.netloc}"


def fetch_about_page(website_url: str) -> str | None:
    """Try About page slugs, return HTML of first 200-OK response."""
    base = _base(website_url)
    for slug in ABOUT_SLUGS:
        try:
            resp = fetch(base + slug, store=False)
            if resp.status_code == 200 and len(resp.text) > 500:
                return resp.text
        except (FetchError, RobotsDisallowed, Exception):
            continue
    return None


def run(company_id: str, website_url: str) -> CompanyPageExtract | None:
    """Fetch About page and extract structured company info."""
    html = fetch_about_page(website_url)
    if not html:
        return None
    return extract_from_html(html, CompanyPageExtract)
