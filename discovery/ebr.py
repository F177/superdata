"""EBR (European Business Register) seed.

Full EBR integration requires per-country API keys / agreements.
This module implements Denmark's CVR (open REST API) as the reference connector
and provides the framework for adding other EBR member states.
"""
import httpx

from .priority import score
from .queue import enqueue

CVR_SEARCH_URL = "https://cvrapi.dk/api"


def run_denmark(limit: int = 500) -> int:
    """Fetch Danish companies from the open CVR API. Returns count added."""
    added = 0
    # CVR free API: search by name prefix — 'a' returns the first page of results
    for letter in "abcdefghijklmnopqrstuvwxyz":
        if added >= limit:
            break
        try:
            resp = httpx.get(
                CVR_SEARCH_URL,
                params={"search": letter, "country": "dk"},
                headers={"User-Agent": "SuperData Research admin@superdata.io"},
                timeout=15,
            )
            if resp.status_code != 200:
                continue
            data = resp.json()
            rows = data if isinstance(data, list) else [data]
            for c in rows:
                stub = {
                    "name": c.get("name", ""),
                    "country": "DK",
                    "jurisdiction": "dk",
                    "vat": str(c.get("vat", "")),
                    "source": "ebr_dk",
                }
                if stub["name"] and enqueue(stub, score(stub)):
                    added += 1
        except Exception:
            continue

    return added


def run() -> int:
    """Run all available EBR connectors."""
    return run_denmark()
