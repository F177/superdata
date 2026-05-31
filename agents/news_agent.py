"""News agent — RSS press wire feeds → NewsEventExtract via regex + LLM.

Monitors PR Newswire, BusinessWire, and EDGAR for company-specific news.
"""
import re

import feedparser
from extraction.extractor import extract_from_html
from extraction.schemas import NewsEventExtract
from scrapers.http_client import fetch

# Free RSS feeds from major press wire services
PRESS_WIRE_FEEDS = [
    "https://www.prnewswire.com/rss/news-releases-list.rss",
    "https://feed.businesswire.com/rss/home/?rss=G22",
    "https://globenewswire.com/RssFeed/bizwire",
]

# EDGAR filing notification RSS (8-K = material events like M&A)
EDGAR_RSS = "https://www.sec.gov/cgi-bin/browse-edgar?action=getcurrent&type=8-K&dateb=&owner=include&count=40&search_text=&output=atom"

MA_KEYWORDS = re.compile(
    r"\b(acqui(?:re|red|sition)|merger|merge[sd]|buyout|takeover|deal)\b",
    re.IGNORECASE,
)


def fetch_feed(url: str) -> list[dict]:
    """Parse an RSS/Atom feed and return entry dicts."""
    try:
        resp = fetch(url, store=False)
        if resp.status_code != 200:
            return []
    except Exception:
        return []

    parsed = feedparser.parse(resp.text)
    return [
        {
            "title": e.get("title", ""),
            "link": e.get("link", ""),
            "summary": e.get("summary", ""),
            "published": e.get("published", ""),
        }
        for e in parsed.entries[:20]
    ]


def search_company_news(company_name: str) -> list[dict]:
    """Return news entries mentioning the company from all press wire RSS feeds."""
    name_lower = company_name.lower()
    results = []
    for feed_url in PRESS_WIRE_FEEDS:
        for entry in fetch_feed(feed_url):
            text = (entry["title"] + " " + entry["summary"]).lower()
            if name_lower in text:
                results.append(entry)
    return results


def extract_ma_event(entry: dict) -> NewsEventExtract | None:
    """Use LLM to extract M&A fields from a press release summary."""
    combined = f"{entry['title']}\n\n{entry['summary']}"
    from extraction.extractor import html_to_text
    return extract_from_html(combined, NewsEventExtract)


def run(company_id: str, company_name: str) -> list[dict]:
    """
    Search for news about company_name and extract structured events.
    Returns list of event dicts.
    """
    entries = search_company_news(company_name)
    events = []
    for entry in entries:
        combined_text = entry["title"] + " " + entry["summary"]
        if MA_KEYWORDS.search(combined_text):
            extracted = extract_ma_event(entry)
            events.append({
                "title": entry["title"],
                "link": entry["link"],
                "published": entry["published"],
                "is_ma": True,
                "extracted": extracted.model_dump() if extracted else None,
            })
        else:
            events.append({
                "title": entry["title"],
                "link": entry["link"],
                "published": entry["published"],
                "is_ma": False,
                "extracted": None,
            })
    return events
