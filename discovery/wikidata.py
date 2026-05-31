"""Wikidata SPARQL seed — public companies with external identifiers.

Strategy: query by financial identifier (ISIN, LEI, CIK) rather than by
class (wd:Q4830453). Property-index queries run in <2 seconds; class-scan
queries time out because Wikidata has millions of businesses.
"""
import httpx

from .priority import score
from .queue import enqueue

SPARQL_ENDPOINT = "https://query.wikidata.org/sparql"
SPARQL_HEADERS = {
    "User-Agent": "SuperData Research admin@superdata.io",
    "Accept": "application/sparql-results+json",
}

# Each sub-query targets a single property index → fast (<2s each)
_QUERIES = {
    "isin": """
SELECT ?company ?companyLabel ?isin WHERE {
  ?company wdt:P946 ?isin .
  SERVICE wikibase:label { bd:serviceParam wikibase:language "en" }
}
LIMIT {n}
""",
    "lei": """
SELECT ?company ?companyLabel ?lei WHERE {
  ?company wdt:P1278 ?lei .
  SERVICE wikibase:label { bd:serviceParam wikibase:language "en" }
}
LIMIT {n}
""",
    "cik": """
SELECT ?company ?companyLabel ?cik WHERE {
  ?company wdt:P5285 ?cik .
  SERVICE wikibase:label { bd:serviceParam wikibase:language "en" }
}
LIMIT {n}
""",
}


def _sparql(query: str, timeout: int = 30) -> list[dict]:
    resp = httpx.get(
        SPARQL_ENDPOINT,
        params={"query": query, "format": "json"},
        headers=SPARQL_HEADERS,
        timeout=timeout,
    )
    resp.raise_for_status()
    return resp.json()["results"]["bindings"]


def run(limit: int = 10_000) -> int:
    """
    Run three fast property-index SPARQL queries and enqueue results.
    Returns count of newly added stubs.
    """
    import time

    per_query = max(1, limit // len(_QUERIES))
    seen_qids: set[str] = set()
    added = 0

    for i, (id_type, template) in enumerate(_QUERIES.items()):
        if i > 0:
            time.sleep(2)  # Wikidata public SPARQL rate limit: respect it
        query = template.replace("{n}", str(per_query))
        try:
            bindings = _sparql(query, timeout=60)
        except Exception:
            continue  # one slow endpoint shouldn't block others

        for b in bindings:
            name = b.get("companyLabel", {}).get("value", "")
            if not name or name.startswith("Q"):
                continue
            qid = b["company"]["value"].rsplit("/", 1)[-1]
            if qid in seen_qids:
                continue
            seen_qids.add(qid)

            stub = {
                "name": name,
                "wikidata_id": qid,
                id_type: b[id_type]["value"],
                "country": "",
                "source": "wikidata",
            }
            if enqueue(stub, score(stub)):
                added += 1

    return added
