"""Jobs agent — open job listings from career pages and ATS platforms.

Targets three sources (in priority order):
  1. Greenhouse.io API — boards-api.greenhouse.io (no auth required)
  2. Lever.co API — api.lever.co (no auth required)
  3. Company career page — /{careers,jobs,en/careers} via HTML scraping
"""
from __future__ import annotations

from datetime import date, datetime

import httpx
from extraction.schemas import JobPostingExtract
from scrapers.http_client import fetch
from scrapers.http_client import FetchError, RobotsDisallowed


def _from_greenhouse(slug: str) -> list[JobPostingExtract]:
    """Fetch jobs from Greenhouse boards API."""
    try:
        resp = httpx.get(
            f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs",
            timeout=15,
        )
        resp.raise_for_status()
    except Exception:
        return []

    jobs = []
    for j in (resp.json().get("jobs") or [])[:50]:
        jobs.append(JobPostingExtract(
            title=j.get("title", ""),
            location=j.get("location", {}).get("name"),
            department=(j.get("departments") or [{}])[0].get("name"),
            url=j.get("absolute_url"),
            employment_type="full_time",
        ))
    return jobs


def _from_lever(slug: str) -> list[JobPostingExtract]:
    """Fetch jobs from Lever postings API."""
    try:
        resp = httpx.get(
            f"https://api.lever.co/v0/postings/{slug}",
            timeout=15,
        )
        resp.raise_for_status()
    except Exception:
        return []

    jobs = []
    for j in (resp.json() or [])[:50]:
        jobs.append(JobPostingExtract(
            title=j.get("text", ""),
            location=j.get("categories", {}).get("location"),
            department=j.get("categories", {}).get("team"),
            url=j.get("hostedUrl"),
            employment_type=j.get("categories", {}).get("commitment", "").lower().replace(" ", "_") or None,
        ))
    return jobs


CAREER_SLUGS = ["/careers", "/jobs", "/en/careers", "/about/careers", "/work-with-us"]


def _from_career_page(website_url: str) -> list[JobPostingExtract]:
    """Scrape company career page for job titles."""
    from urllib.parse import urlparse, urljoin
    from bs4 import BeautifulSoup
    import re

    base = f"{urlparse(website_url).scheme}://{urlparse(website_url).netloc}"
    html = None
    for slug in CAREER_SLUGS:
        try:
            resp = fetch(base + slug, store=False)
            if resp.status_code == 200 and len(resp.text) > 200:
                html = resp.text
                break
        except (FetchError, RobotsDisallowed, Exception):
            continue

    if not html:
        return []

    soup = BeautifulSoup(html, "lxml")
    # Look for job titles in common patterns
    jobs = []
    for tag in soup.find_all(["h2", "h3", "a"], limit=100):
        text = tag.get_text(strip=True)
        if 10 < len(text) < 100 and any(
            kw in text.lower() for kw in ["engineer", "manager", "analyst", "designer", "scientist", "director"]
        ):
            href = tag.get("href", "")
            jobs.append(JobPostingExtract(
                title=text,
                url=urljoin(base, href) if href else None,
            ))
        if len(jobs) >= 20:
            break
    return jobs


def run(company_id: str, website_url: str, ats_slug: str | None = None) -> list[JobPostingExtract]:
    """
    Try Greenhouse → Lever → career page scraping.
    ats_slug: the company's ATS slug (e.g. "apple" for Greenhouse).
    """
    if ats_slug:
        jobs = _from_greenhouse(ats_slug)
        if not jobs:
            jobs = _from_lever(ats_slug)
        if jobs:
            return jobs

    return _from_career_page(website_url)
