"""BFS link extractor — discovers IR pages and related entities from a seed URL.

Walks the domain up to MAX_DEPTH levels, collecting links that look like
investor-relations sub-sites (investor.*, ir.*, /investors/, etc.).
Each discovered IR site is enqueued as a new stub linked to the parent.
"""
import re
from urllib.parse import urljoin, urlparse

from scrapers.circuit_breaker import CircuitOpen
from scrapers.http_client import FetchError, RobotsDisallowed
from scrapers.http_client import fetch as _http_fetch

from .priority import score
from .queue import enqueue

IR_PATTERN = re.compile(
    r"(investor[s]?|[\./]ir[\./]|/ir$|relations|annual.?report|sec.filing|press.release)",
    re.IGNORECASE,
)
HREF_RE = re.compile(r'href=["\']([^"\'#?][^"\']*)["\']', re.IGNORECASE)

MAX_DEPTH = 2
MAX_LINKS_PER_PAGE = 500  # Apple homepage alone has 163 hrefs (locale variants fill the top)


def _root_domain(url: str) -> str:
    """Extract registrable domain (e.g. 'apple.com' from 'investor.apple.com')."""
    netloc = urlparse(url).netloc.lstrip("www.")
    parts = netloc.split(".")
    return ".".join(parts[-2:]) if len(parts) >= 2 else netloc


def _extract_links(html: str, base_url: str) -> list[str]:
    links = []
    for m in HREF_RE.finditer(html):
        href = m.group(1)
        if href.startswith(("mailto:", "javascript:", "tel:")):
            continue
        full = urljoin(base_url, href)
        parsed = urlparse(full)
        if parsed.scheme in ("http", "https") and parsed.netloc:
            links.append(full)
    return links[:MAX_LINKS_PER_PAGE]


def extract(seed_url: str, company_name: str) -> list[dict]:
    """
    BFS from seed_url — follows only subdomain hops, not same-domain path variants.
    This avoids crawling hundreds of locale pages (apple.com/ae/, apple.com/au/, ...).

    Strategy:
      1. Fetch the seed page and scan all hrefs for IR-like links.
      2. Only add links with a *different* subdomain prefix to the BFS queue.
      3. Repeat for discovered subdomains up to MAX_DEPTH.
    """
    root = _root_domain(seed_url)
    seed_netloc = urlparse(seed_url).netloc
    visited_netlocs: set[str] = {seed_netloc}
    visited_urls: set[str] = {seed_url}
    queue: list[tuple[str, int]] = [(seed_url, 0)]
    discovered: list[dict] = []

    while queue:
        url, depth = queue.pop(0)
        try:
            resp = _http_fetch(url)
            html = resp.text
        except (FetchError, RobotsDisallowed, CircuitOpen, Exception):
            continue  # skip cloudflare/blocked URLs — IR stubs already captured from parent page

        for link in _extract_links(html, url):
            if link in visited_urls:
                continue
            visited_urls.add(link)

            link_parsed = urlparse(link)
            link_netloc = link_parsed.netloc
            link_path = link_parsed.path

            if _root_domain(link) != root:
                continue  # off-domain entirely

            # Check if this is an IR page (subdomain OR path pattern)
            if IR_PATTERN.search(link_netloc) or IR_PATTERN.search(link_path):
                stub = {
                    "name": f"{company_name} — IR",
                    "website": link,
                    "parent_website": seed_url,
                    "country": "US",
                    "source": "link_extractor",
                }
                if enqueue(stub, score(stub)):
                    discovered.append(stub)

            # Only BFS into different subdomains — skip same-netloc path variations
            if depth < MAX_DEPTH and link_netloc != seed_netloc and link_netloc not in visited_netlocs:
                visited_netlocs.add(link_netloc)
                queue.append((link, depth + 1))

    return discovered
