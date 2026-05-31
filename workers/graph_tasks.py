"""Celery tasks for Phase 6: knowledge graph population and GNN embeddings."""
from .celery_app import app


@app.task(name="graph.load_company", time_limit=30)
def load_company_to_graph(company_id: str, props: dict) -> bool:
    from graph.loader import upsert_company
    upsert_company(company_id, props)
    return True


@app.task(name="graph.embed_company", time_limit=120)
def embed_company_task(company_id: str, company_name: str, description: str = "") -> list[float]:
    from graph.embedder import embed_and_store
    return embed_and_store(company_id, company_name, description)


@app.task(name="graph.apply_gcn", time_limit=300)
def apply_gcn_task(company_ids: list[str]) -> dict:
    from graph.embedder import apply_gcn
    return apply_gcn(company_ids)


@app.task(name="graph.link_relationship", time_limit=15)
def link_relationship_task(from_id: str, to_id: str, rel_type: str) -> bool:
    from graph.loader import link_companies
    link_companies(from_id, to_id, rel_type)
    return True


def run_graph_pipeline(company_ids: list[str], company_data: dict) -> None:
    """
    Parallel pipeline: load companies into Neo4j, then embed each, then GCN pass.
    company_data: {company_id: {name, description, ...}}
    """
    from celery import group, chain

    load_group = group(
        load_company_to_graph.s(cid, company_data.get(cid, {}))
        for cid in company_ids
    )
    embed_group = group(
        embed_company_task.s(
            cid,
            company_data.get(cid, {}).get("name", cid),
            company_data.get(cid, {}).get("description", ""),
        )
        for cid in company_ids
    )

    chain(load_group, embed_group, apply_gcn_task.s(company_ids)).apply_async()
