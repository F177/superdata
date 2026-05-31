"""Investor Relations agent — earnings press releases → revenue guidance.

Looks for the IR page (investor.*/ir.*), finds the latest press releases,
and extracts earnings data using both regex (fast) and LLM (fallback).
"""
from __future__ import annotations

import re
from urllib.parse import urlparse

from extraction.extractor import extract_from_html
from extraction.schemas import NewsEventExtract
from scrapers.http_client import fetch
from scrapers.http_client import FetchError, RobotsDisallowed

IR_SUBDOMAINS = ["investor", "ir", "investors"]
PRESS_RELEASE_PATTERNS = re.compile(
    r'href=["\']([^"\']*(?:press-release|news-release|earnings)[^"\']*)["\']',
    re.IGNORECASE,
)

# Regex for common revenue patterns in press releases
REVENUE_RE = re.compile(
    r"(?:revenue|net\s+revenue|total\s+revenue)[s]?\s+(?:of\s+|was\s+|were\s+)?"
    r"\$?\s*([\d,]+(?:\.\d+)?)\s*(billion|million|thousand)?",
    re.IGNORECASE,
)


def _find_ir_url(base_domain: str) -> str | None:
    """Try common IR subdomain patterns."""
    parsed = urlparse(base_domain)
    root = parsed.netloc.lstrip("www.")
    scheme = parsed.scheme or "https"

    for sub in IR_SUBDOMAINS:
        url = f"{scheme}://{sub}.{root}"
        try:
            resp = fetch(url, store=False)
            if resp.status_code == 200:
                return url
        except (FetchError, RobotsDisallowed, Exception):
            continue
    return None


def _find_press_release_links(ir_html: str, ir_url: str) -> list[str]:
    """Extract press release URLs from IR page."""
    from urllib.parse import urljoin
    links = []
    for m in PRESS_RELEASE_PATTERNS.finditer(ir_html):
        href = m.group(1)
        full = urljoin(ir_url, href)
        if full not in links:
            links.append(full)
    return links[:5]


def extract_revenue_regex(text: str) -> float | None:
    """Fast regex extraction of revenue figure from press release text."""
    m = REVENUE_RE.search(text)
    if not m:
        return None
    value_str = m.group(1).replace(",", "")
    multiplier = {"billion": 1e9, "million": 1e6, "thousand": 1e3}.get(
        (m.group(2) or "").lower(), 1
    )
    try:
        return float(value_str) * multiplier
    except ValueError:
        return None


def run(company_id: str, website_url: str) -> dict | None:
    """
    Find IR page, grab latest press release, extract earnings data.
    Returns dict with revenue (float|None) and llm_extract (NewsEventExtract|None).
    """
    ir_url = _find_ir_url(website_url)
    if not ir_url:
        return None

    try:
        ir_resp = fetch(ir_url, store=False)
        if ir_resp.status_code != 200:
            return None
    except (FetchError, RobotsDisallowed, Exception):
        return None

    pr_links = _find_press_release_links(ir_resp.text, ir_url)
    if not pr_links:
        return {"ir_url": ir_url, "press_releases": [], "revenue": None, "llm_extract": None}

    # Try the first press release
    try:
        pr_resp = fetch(pr_links[0], store=True)
        html = pr_resp.text
    except Exception:
        return {"ir_url": ir_url, "press_releases": pr_links, "revenue": None, "llm_extract": None}

    from bs4 import BeautifulSoup
    text = BeautifulSoup(html, "lxml").get_text(separator=" ", strip=True)

    revenue = extract_revenue_regex(text)
    llm_extract = extract_from_html(html, NewsEventExtract)

    return {
        "ir_url": ir_url,
        "press_releases": pr_links,
        "revenue": revenue,
        "llm_extract": llm_extract.model_dump() if llm_extract else None,
    }
