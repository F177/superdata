"""SEC EDGAR seed — fetches all active filers from company_tickers.json.

EDGAR provides ~12,000 public company CIKs in a single JSON download.
No pagination needed; one request seeds the entire US public-company universe.
"""
import json

from scrapers.http_client import fetch

from .priority import score
from .queue import enqueue

TICKERS_URL = "https://www.sec.gov/files/company_tickers.json"
EDGAR_HEADERS = {"User-Agent": "SuperData Research admin@superdata.io"}


def run() -> int:
    """Download active EDGAR filers and enqueue all. Returns count added."""
    resp = fetch(TICKERS_URL, store=True, headers=EDGAR_HEADERS)
    data = json.loads(resp.text)

    added = 0
    for entry in data.values():
        stub = {
            "name": entry["title"],
            "cik": str(entry["cik_str"]).zfill(10),
            "ticker": entry.get("ticker"),
            "country": "US",
            "source": "sec_edgar",
        }
        if enqueue(stub, score(stub)):
            added += 1

    return added
