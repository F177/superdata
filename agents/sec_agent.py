"""SEC EDGAR agent — structured financials via XBRL API + full-text via LLM.

XBRL Company Facts API returns every financial fact ever reported to EDGAR
in machine-readable form, with no LLM required.  LLM extraction is used only
for qualitative fields (risk factors, executive bios).

EDGAR rate limit: 10 req/s with descriptive User-Agent.
"""
from __future__ import annotations

import json
from datetime import date, datetime
from typing import Any

from scrapers.http_client import fetch
from core.db.timescale import get_conn
from core.db.mongo import get_db

EDGAR_HEADERS = {"User-Agent": "SuperData Research admin@superdata.io"}

# XBRL concepts that map to "revenue" across filers
REVENUE_CONCEPTS = [
    "RevenueFromContractWithCustomerExcludingAssessedTax",
    "Revenues",
    "SalesRevenueNet",
    "SalesRevenueGoodsNet",
    "RevenueFromContractWithCustomerIncludingAssessedTax",
]
NET_INCOME_CONCEPTS = [
    "NetIncomeLoss",
    "ProfitLoss",
    "NetIncomeLossAvailableToCommonStockholdersBasic",
]
EPS_CONCEPTS = [
    "EarningsPerShareBasic",
    "EarningsPerShareDiluted",
]


def _latest_annual(facts: dict, concepts: list[str]) -> tuple[float | None, str | None]:
    """Return (value, period_end_str) for the most recent annual 10-K filing."""
    for concept in concepts:
        entries = (
            facts.get("us-gaap", {})
            .get(concept, {})
            .get("units", {})
            .get("USD", [])
        )
        annual = [e for e in entries if e.get("form") in ("10-K", "10-K/A")]
        if annual:
            latest = max(annual, key=lambda e: e.get("end", ""))
            return latest["val"], latest["end"]
    return None, None


def fetch_xbrl_facts(cik: str) -> dict:
    """Download full XBRL company facts for a CIK."""
    cik_padded = str(int(cik)).zfill(10)
    url = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik_padded}.json"
    resp = fetch(url, store=False, headers=EDGAR_HEADERS)
    resp.raise_for_status()
    return json.loads(resp.text)


def extract_financials(cik: str) -> dict[str, Any]:
    """
    Extract the latest annual revenue, net income, and EPS for a company.
    Returns a dict with keys: revenue, net_income, eps, period_end, currency.
    """
    data = fetch_xbrl_facts(cik)
    facts = data.get("facts", {})

    revenue, rev_end = _latest_annual(facts, REVENUE_CONCEPTS)
    net_income, ni_end = _latest_annual(facts, NET_INCOME_CONCEPTS)

    # EPS may be in USD/shares — not USD
    eps_val = None
    for concept in EPS_CONCEPTS:
        entries = (
            facts.get("us-gaap", {})
            .get(concept, {})
            .get("units", {})
            .get("USD/shares", [])
        )
        annual = [e for e in entries if e.get("form") in ("10-K", "10-K/A")]
        if annual:
            eps_val = max(annual, key=lambda e: e.get("end", ""))["val"]
            break

    return {
        "cik": cik,
        "entity": data.get("entityName", ""),
        "revenue": revenue,
        "net_income": net_income,
        "eps": eps_val,
        "period_end": rev_end or ni_end,
        "currency": "USD",
        "source": "sec_edgar",
    }


def store_financials(company_id: str, financials: dict[str, Any]) -> None:
    """Write financial metrics to TimescaleDB."""
    period_end = financials.get("period_end")
    if not period_end:
        return

    period = date.fromisoformat(period_end)
    now = datetime.utcnow()

    rows = [
        (company_id, "revenue",    financials["revenue"],    "USD", period, "sec_edgar", 1.0),
        (company_id, "net_income", financials["net_income"], "USD", period, "sec_edgar", 1.0),
        (company_id, "eps",        financials["eps"],        "USD", period, "sec_edgar", 1.0),
    ]
    rows = [(r[0], r[1], r[2], r[3], r[4], r[5], r[6]) for r in rows if r[2] is not None]

    if not rows:
        return

    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.executemany(
                """
                INSERT INTO financial_ts
                    (company_id, metric, value, currency, period, source, confidence)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT DO NOTHING
                """,
                rows,
            )
        conn.commit()


def run(company_id: str, cik: str) -> dict[str, Any]:
    """Full SEC agent pipeline for one company. Returns extracted financials."""
    financials = extract_financials(cik)
    store_financials(company_id, financials)
    return financials
