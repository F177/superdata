"""Qdrant-based company similarity search."""
from __future__ import annotations

from core.db.qdrant_db import get_client
from graph.embedder import _point_id, get_embedding
from graph.schema import COMPANIES_COLLECTION


def find_similar(company_id: str, top_k: int = 5) -> list[dict]:
    """Return top_k companies most similar to company_id by cosine similarity."""
    vec = get_embedding(company_id)
    if vec is None:
        return []

    result = get_client().query_points(
        COMPANIES_COLLECTION,
        query=vec.tolist(),
        limit=top_k + 1,
        with_payload=True,
    )

    return [
        {
            "company_id": hit.payload.get("company_id", ""),
            "name": hit.payload.get("name", ""),
            "score": hit.score,
        }
        for hit in result.points
        if hit.payload.get("company_id") != company_id
    ][:top_k]
