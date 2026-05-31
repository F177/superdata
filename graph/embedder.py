"""Company embeddings: financial features + optional Ollama text → Qdrant.

Vector layout (128 dims):
  [0:4]   — log-normalized financial metrics (revenue, net_income, eps, pad)
  [4:12]  — SHA-256 name hash (8 dims, deterministic)
  [12:128] — Ollama text embedding truncated to 116 dims (zeros if unavailable)

GCN aggregation (one layer):
  H = ReLU(D^{-1/2} A D^{-1/2} × X)
where A includes self-loops and edges from COMPETES_WITH + SUBSIDIARY_OF.
"""
from __future__ import annotations

import hashlib
import math
import os
import uuid
from typing import Optional

import numpy as np
from qdrant_client.models import Distance, VectorParams, PointStruct

from core.db.qdrant_db import get_client
from core.db.neo4j_db import get_driver
from graph.schema import VECTOR_SIZE, COMPANIES_COLLECTION, COMPANY, COMPETES_WITH, SUBSIDIARY_OF

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://ollama:11434")
EMBED_MODEL = os.getenv("OLLAMA_EMBED_MODEL", "nomic-embed-text")
_TEXT_DIMS = 116


def _ensure_collection() -> None:
    client = get_client()
    existing = {c.name for c in client.get_collections().collections}
    if COMPANIES_COLLECTION not in existing:
        client.create_collection(
            COMPANIES_COLLECTION,
            vectors_config=VectorParams(size=VECTOR_SIZE, distance=Distance.COSINE),
        )


def _point_id(company_id: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, f"superdata:company:{company_id}"))


def _financial_features(company_id: str) -> np.ndarray:
    feat = np.zeros(4, dtype=np.float32)
    try:
        from core.db.timescale import get_conn
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT metric, value FROM financial_ts
                    WHERE company_id = %s
                      AND metric IN ('revenue', 'net_income', 'eps')
                    ORDER BY period DESC LIMIT 20
                    """,
                    (company_id,),
                )
                rows = cur.fetchall()
        metrics: dict[str, float] = {}
        for metric, value in rows:
            if metric not in metrics:
                metrics[metric] = float(value)

        if "revenue" in metrics and metrics["revenue"] > 0:
            feat[0] = math.log10(metrics["revenue"]) / 15.0
        if "net_income" in metrics:
            ni = metrics["net_income"]
            feat[1] = math.copysign(math.log10(abs(ni) + 1), ni) / 14.0
        if "eps" in metrics:
            eps = metrics["eps"]
            feat[2] = math.copysign(math.log10(abs(eps) + 1), eps) / 6.0
    except Exception:
        pass
    return feat


def _name_hash_features(name: str) -> np.ndarray:
    digest = hashlib.sha256(name.lower().encode()).digest()
    arr = np.frombuffer(digest[:8], dtype=np.uint8).astype(np.float32)
    return arr / 255.0


def _ollama_embed(text: str) -> Optional[np.ndarray]:
    try:
        import httpx
        resp = httpx.post(
            f"{OLLAMA_URL}/api/embeddings",
            json={"model": EMBED_MODEL, "prompt": text[:2000]},
            timeout=30,
        )
        if resp.status_code != 200:
            return None
        raw = np.array(resp.json()["embedding"], dtype=np.float32)
        # Truncate or pad to _TEXT_DIMS
        if len(raw) >= _TEXT_DIMS:
            raw = raw[:_TEXT_DIMS]
        else:
            raw = np.pad(raw, (0, _TEXT_DIMS - len(raw)))
        norm = np.linalg.norm(raw)
        return raw / norm if norm > 0 else raw
    except Exception:
        return None


def build_feature_vector(
    company_id: str,
    company_name: str,
    description: str = "",
) -> np.ndarray:
    vec = np.zeros(VECTOR_SIZE, dtype=np.float32)
    vec[0:4] = _financial_features(company_id)
    vec[4:12] = _name_hash_features(company_name)
    if description:
        text_emb = _ollama_embed(description)
        if text_emb is not None:
            vec[12:128] = text_emb
    return vec


def store_embedding(company_id: str, vec: np.ndarray, payload: Optional[dict] = None) -> None:
    _ensure_collection()
    get_client().upsert(
        COMPANIES_COLLECTION,
        points=[PointStruct(
            id=_point_id(company_id),
            vector=vec.tolist(),
            payload={"company_id": company_id, **(payload or {})},
        )],
    )


def embed_and_store(
    company_id: str,
    company_name: str,
    description: str = "",
) -> list[float]:
    vec = build_feature_vector(company_id, company_name, description)
    store_embedding(company_id, vec, {"name": company_name})
    return vec.tolist()


def get_embedding(company_id: str) -> Optional[np.ndarray]:
    try:
        results = get_client().retrieve(
            COMPANIES_COLLECTION,
            ids=[_point_id(company_id)],
            with_vectors=True,
        )
        if results:
            return np.array(results[0].vector, dtype=np.float32)
    except Exception:
        pass
    return None


def apply_gcn(company_ids: list[str]) -> dict[str, list[float]]:
    """
    One GCN aggregation pass over the Neo4j relationship graph.
    Returns updated embeddings keyed by company_id.
    """
    if not company_ids:
        return {}

    n = len(company_ids)
    idx = {cid: i for i, cid in enumerate(company_ids)}

    # Feature matrix X [N × VECTOR_SIZE]
    X = np.zeros((n, VECTOR_SIZE), dtype=np.float32)
    for cid, i in idx.items():
        vec = get_embedding(cid)
        if vec is not None:
            X[i] = vec

    # Adjacency matrix with self-loops
    A = np.eye(n, dtype=np.float32)
    driver = get_driver()
    with driver.session() as session:
        for rel in (COMPETES_WITH, SUBSIDIARY_OF):
            rows = session.run(
                f"MATCH (a:{COMPANY})-[:{rel}]->(b:{COMPANY}) "
                "RETURN a.company_id AS src, b.company_id AS dst"
            )
            for row in rows:
                i, j = idx.get(row["src"]), idx.get(row["dst"])
                if i is not None and j is not None:
                    A[i, j] = 1.0
                    A[j, i] = 1.0

    # Symmetric normalized Laplacian: D^{-1/2} A D^{-1/2}
    deg = A.sum(axis=1)
    deg_inv_sqrt = np.where(deg > 0, deg ** -0.5, 0.0)
    D = np.diag(deg_inv_sqrt)
    A_norm = D @ A @ D

    # GCN layer: H = ReLU(A_norm × X)
    H = np.maximum(0.0, A_norm @ X)

    out: dict[str, list[float]] = {}
    for cid, i in idx.items():
        store_embedding(cid, H[i])
        out[cid] = H[i].tolist()

    return out
