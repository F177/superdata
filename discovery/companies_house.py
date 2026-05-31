"""Companies House UK — streaming bulk CSV download.

Free monthly snapshot at download.companieshouse.gov.uk.
The file is ~400MB zipped; we stream and parse on-the-fly up to `limit` rows.
"""
import csv
import io
import zipfile

import httpx

from .priority import score
from .queue import enqueue

# Landing page: https://download.companieshouse.gov.uk/en_output.html
# URL pattern changes monthly — fetch the index page to discover the latest link.
INDEX_URL = "https://download.companieshouse.gov.uk/en_output.html"


def _latest_zip_url() -> str:
    """Scrape the Companies House index page for the current bulk download URL."""
    import re

    resp = httpx.get(
        INDEX_URL,
        headers={"User-Agent": "SuperData Research admin@superdata.io"},
        timeout=30,
        follow_redirects=True,
    )
    resp.raise_for_status()
    # Find first .zip link in the page
    match = re.search(r'href="([^"]+BasicCompanyData[^"]+\.zip)"', resp.text)
    if not match:
        raise RuntimeError("Could not find Companies House bulk ZIP URL on index page")
    href = match.group(1)
    if href.startswith("http"):
        return href
    return f"https://download.companieshouse.gov.uk/{href.lstrip('/')}"


def run(limit: int = 50_000) -> int:
    """Download and stream Companies House CSV. Returns count added."""
    zip_url = _latest_zip_url()

    with httpx.stream(
        "GET",
        zip_url,
        headers={"User-Agent": "SuperData Research admin@superdata.io"},
        timeout=600,
        follow_redirects=True,
    ) as r:
        r.raise_for_status()
        content = r.read()

    added = 0
    with zipfile.ZipFile(io.BytesIO(content)) as zf:
        csv_name = next(n for n in zf.namelist() if n.endswith(".csv"))
        with zf.open(csv_name) as f:
            reader = csv.DictReader(io.TextIOWrapper(f, encoding="utf-8-sig"))
            for i, row in enumerate(reader):
                if i >= limit:
                    break
                status = row.get("CompanyStatus", "")
                stub = {
                    "name": row.get("CompanyName", "").strip(),
                    "company_number": row.get("CompanyNumber", "").strip(),
                    "country": "GB",
                    "jurisdiction": "gb",
                    "status": status,
                    "source": "companies_house",
                }
                if not stub["name"]:
                    continue
                if enqueue(stub, score(stub)):
                    added += 1

    return added
