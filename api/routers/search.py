import hashlib
import numpy as np

from fastapi import APIRouter
from api.schemas import SearchQuery, SearchResult
from core.db.qdrant_db import get_client
from graph.schema import COMPANIES_COLLECTION, VECTOR_SIZE

router = APIRouter(prefix="/search", tags=["search"])


@router.post("/companies", response_model=list[SearchResult])
def search_companies(body: SearchQuery):
    """Semantic company search using Qdrant vector similarity."""

    # Build query vector: try Ollama with a short connect timeout, fall back to hash
    query_vec: np.ndarray | None = None
    try:
        import os
        import httpx as _httpx
        _ollama_url = os.getenv("OLLAMA_URL", "http://ollama:11434")
        _embed_model = os.getenv("OLLAMA_EMBED_MODEL", "nomic-embed-text")
        _resp = _httpx.post(
            f"{_ollama_url}/api/embeddings",
            json={"model": _embed_model, "prompt": body.query[:2000]},
            timeout=_httpx.Timeout(connect=0.5, read=30.0, write=5.0, pool=5.0),
        )
        if _resp.status_code == 200:
            raw = np.array(_resp.json()["embedding"], dtype=np.float32)
            if len(raw) >= VECTOR_SIZE:
                query_vec = raw[:VECTOR_SIZE]
            else:
                query_vec = np.pad(raw, (0, VECTOR_SIZE - len(raw)))
    except Exception:
        pass

    if query_vec is None:
        h = hashlib.sha256(body.query.lower().encode()).digest()
        query_vec = np.zeros(VECTOR_SIZE, dtype=np.float32)
        raw = np.frombuffer(h[:8], dtype=np.uint8).astype(np.float32) / 255.0
        query_vec[4:12] = raw

    result = get_client().query_points(
        COMPANIES_COLLECTION,
        query=query_vec.tolist(),
        limit=body.top_k,
        with_payload=True,
    )

    return [
        SearchResult(
            company_id=hit.payload.get("company_id"),
            name=hit.payload.get("name") or "",
            score=hit.score,
        )
        for hit in result.points
    ]
