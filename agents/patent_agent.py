"""Patent agent — USPTO/global patents via Lens.org API or EPO OPS.

PatentsView (api.patentsview.org) was deprecated in 2024.

Priority:
  1. Lens.org API — free, scholarly-use tier, requires LENS_API_TOKEN env var
     Register at: https://www.lens.org/lens/user/subscriptions
  2. EPO OPS — free with registration (EPO_OPS_KEY + EPO_OPS_SECRET)
     Register at: https://developers.epo.org/

Set LENS_API_TOKEN or EPO_OPS_KEY in docker-compose .env to enable.
"""
from __future__ import annotations

import json
import os
from datetime import date

import httpx
from extraction.schemas import PatentExtract

LENS_API_URL = "https://api.lens.org/patent/search"
EPO_OPS_URL = "https://ops.epo.org/3.2/rest-services/published-data/search"


def _fetch_via_lens(assignee_name: str, limit: int) -> list[PatentExtract]:
    token = os.getenv("LENS_API_TOKEN", "")
    if not token:
        raise RuntimeError("LENS_API_TOKEN not set")

    body = {
        "query": {"match": {"applicant.name": assignee_name}},
        "size": min(limit, 50),
        "include": [
            "lens_id", "title", "date_published", "date_published",
            "inventor", "applicant", "abstract",
        ],
    }
    resp = httpx.post(
        LENS_API_URL,
        json=body,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
        timeout=30,
    )
    resp.raise_for_status()
    data = resp.json()
    results = []
    for hit in data.get("data") or []:
        inventors = [
            inv.get("name", "") for inv in (hit.get("inventor") or [])
            if inv.get("name")
        ]
        grant_date = None
        raw_date = hit.get("date_published")
        if raw_date:
            try:
                grant_date = date.fromisoformat(raw_date[:10])
            except ValueError:
                pass
        results.append(PatentExtract(
            title=hit.get("title", [{}])[0].get("text", "") if hit.get("title") else "",
            patent_number=hit.get("lens_id", ""),
            filing_date=None,
            grant_date=grant_date,
            inventors=inventors,
            assignee=assignee_name,
            abstract=(hit.get("abstract", [{}])[0].get("text", ""))[:500] if hit.get("abstract") else "",
        ))
    return results


def _fetch_via_epo(assignee_name: str, limit: int) -> list[PatentExtract]:
    key = os.getenv("EPO_OPS_KEY", "")
    secret = os.getenv("EPO_OPS_SECRET", "")
    if not key or not secret:
        raise RuntimeError("EPO_OPS_KEY/EPO_OPS_SECRET not set")

    # OAuth2 token
    token_resp = httpx.post(
        "https://ops.epo.org/3.2/auth/accesstoken",
        data={"grant_type": "client_credentials"},
        auth=(key, secret),
        timeout=15,
    )
    token_resp.raise_for_status()
    access_token = token_resp.json()["access_token"]

    resp = httpx.get(
        EPO_OPS_URL,
        params={"q": f"pa={assignee_name} AND pn=US", "Range": f"1-{min(limit, 25)}"},
        headers={
            "Authorization": f"Bearer {access_token}",
            "Accept": "application/json",
        },
        timeout=30,
    )
    resp.raise_for_status()
    data = resp.json()
    ops = (
        data.get("ops:world-patent-data", {})
            .get("ops:biblio-search", {})
            .get("ops:search-result", {})
            .get("exchange-documents") or []
    )
    if isinstance(ops, dict):
        ops = [ops]
    results = []
    for doc in ops:
        doc = doc.get("exchange-document", doc)
        bib = doc.get("bibliographic-data", {})
        title_raw = bib.get("invention-title", {})
        title = (
            title_raw[0].get("$", "") if isinstance(title_raw, list)
            else title_raw.get("$", "")
        )
        pn = doc.get("@doc-number", "")
        inventors_raw = (
            bib.get("parties", {}).get("inventors", {}).get("inventor") or []
        )
        if isinstance(inventors_raw, dict):
            inventors_raw = [inventors_raw]
        inventors = []
        for inv in inventors_raw:
            name = inv.get("inventor-name", {}).get("name", {}).get("$", "")
            if name:
                inventors.append(name)
        results.append(PatentExtract(
            title=title,
            patent_number=pn,
            inventors=inventors,
            assignee=assignee_name,
        ))
    return results


def fetch_patents(assignee_name: str, limit: int = 25) -> list[PatentExtract]:
    """
    Fetch patents assigned to a company. Tries Lens.org, then EPO OPS.
    Raises RuntimeError if neither API is configured.
    """
    errors = []
    for fn in (_fetch_via_lens, _fetch_via_epo):
        try:
            return fn(assignee_name, limit)
        except RuntimeError as e:
            errors.append(str(e))

    raise RuntimeError(
        f"No patent API available. Configure LENS_API_TOKEN or EPO_OPS_KEY/EPO_OPS_SECRET. "
        f"Errors: {'; '.join(errors)}"
    )


def run(company_id: str, assignee_name: str) -> list[PatentExtract]:
    """Fetch and return patents for a company."""
    return fetch_patents(assignee_name)
