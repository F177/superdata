"""Load company / person data into Neo4j knowledge graph."""
from __future__ import annotations

from core.db.neo4j_db import get_driver, run as neo4j_run
from graph.schema import COMPANY, PERSON, SUBSIDIARY_OF, COMPETES_WITH, EMPLOYED_BY


def upsert_company(company_id: str, props: dict) -> None:
    driver = get_driver()
    clean = {k: v for k, v in props.items() if v is not None and v != ""}
    with driver.session() as session:
        session.run(
            f"MERGE (c:{COMPANY} {{company_id: $id}}) SET c += $props",
            id=company_id,
            props=clean,
        )


def upsert_person(person_id: str, props: dict) -> None:
    driver = get_driver()
    clean = {k: v for k, v in props.items() if v is not None and v != ""}
    with driver.session() as session:
        session.run(
            f"MERGE (p:{PERSON} {{person_id: $id}}) SET p += $props",
            id=person_id,
            props=clean,
        )


def link_companies(from_id: str, to_id: str, rel_type: str, props: dict | None = None) -> None:
    driver = get_driver()
    with driver.session() as session:
        session.run(
            f"MATCH (a:{COMPANY} {{company_id: $from_id}}) "
            f"MATCH (b:{COMPANY} {{company_id: $to_id}}) "
            f"MERGE (a)-[r:{rel_type}]->(b) SET r += $props",
            from_id=from_id,
            to_id=to_id,
            props=props or {},
        )


def link_person_to_company(person_id: str, company_id: str, title: str = "") -> None:
    driver = get_driver()
    with driver.session() as session:
        session.run(
            f"MATCH (p:{PERSON} {{person_id: $pid}}) "
            f"MATCH (c:{COMPANY} {{company_id: $cid}}) "
            f"MERGE (p)-[r:{EMPLOYED_BY}]->(c) SET r.title = $title",
            pid=person_id,
            cid=company_id,
            title=title,
        )


def company_count() -> int:
    rows = neo4j_run("MATCH (c:Company) RETURN count(c) AS n")
    return rows[0]["n"]


def relationship_types() -> list[str]:
    rows = neo4j_run(
        "CALL db.relationshipTypes() YIELD relationshipType RETURN relationshipType"
    )
    return [r["relationshipType"] for r in rows]


def find_reachable(start_id: str, rel_type: str, max_hops: int = 3) -> list[str]:
    """Return company_ids reachable from start_id via rel_type within max_hops."""
    rows = neo4j_run(
        f"MATCH (a:{COMPANY} {{company_id: $id}})"
        f"-[:{rel_type}*1..{max_hops}]->(b:{COMPANY}) "
        "RETURN DISTINCT b.company_id AS cid",
        id=start_id,
    )
    return [r["cid"] for r in rows]


def load_from_mongo(limit: int = 500) -> int:
    """Bulk-load companies from MongoDB → Neo4j. Returns count upserted."""
    from core.db.mongo import get_db
    db = get_db()
    count = 0
    for doc in db["companies"].find({}, {"_id": 0}).limit(limit):
        company_id = doc.get("company_id") or doc.get("cik", "")
        if not company_id:
            continue
        upsert_company(str(company_id), {
            "name": doc.get("name", ""),
            "cik": doc.get("cik", ""),
            "lei": doc.get("lei", ""),
            "website": doc.get("website_url", ""),
            "country": doc.get("country", ""),
        })
        count += 1
    return count
