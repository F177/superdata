# SuperData

Autonomous company intelligence system — open-source alternative to Compustat / Refinitiv Orbis.

## What it does

Discovers, scrapes, reconciles, and scores public data for millions of companies worldwide using only free, open-source tools. Stores results across a multi-database stack with full provenance tracking on every field.

## Stack

| Layer | Technology |
|---|---|
| Document store | MongoDB |
| Time-series financials | TimescaleDB |
| Vector similarity | Qdrant |
| Knowledge graph | Neo4j |
| Task queue | Redis + Celery |
| LLM extraction | Qwen 2.5 72B via Ollama |
| API | FastAPI |

## Data sources

- **GLEIF** — 3.3M legal entity records (full LEI-CDF v3.1 local file)
- **SEC EDGAR** — 7,996+ US company CIKs, financial filings
- **Companies House** — UK registry (5M companies, no API key needed)
- **Wikidata** — cross-reference identifiers
- **News / web** — LLM-extracted structured data

## Architecture

Every field is stored as a `ProvenanceField` — `{value, source, confidence, scraped_at, history[]}`. Source confidence hierarchy: SEC EDGAR (1.0) > GLEIF (0.95) > website (0.75) > news (0.60) > LLM (0.50).

Quality is assessed via the **R³A loop**: Retrieve → Reason → Reconcile → Assess.

## Dashboard

Refinitiv Eikon-style terminal at `http://localhost:8000` — searchable grid of all companies with a full detail drawer, country/category filters, and quality scores.

## Phases completed

- Phase 1: Docker infrastructure
- Phase 2: Canonical model + provenance
- Phase 3: Anti-bot HTTP layer (curl_cffi + Camoufox)
- Phase 4: Company discovery seeds
- Phase 5: Domain agents + LLM extraction
- Phase 6: Neo4j knowledge graph + GNN embeddings
- Phase 7: R³A quality loop
- Phase 8: FastAPI + evaluation

## Quick start

```bash
docker compose up -d
# Open http://localhost:8000
```
