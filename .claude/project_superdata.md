---
name: superdata-project
description: SuperData — autonomous company intelligence system, upgrade of Compustat/Orbis, open-source stack
type: project
---

SuperData is an autonomous system to discover, scrape, and interpret public data for every company possible. Goal: surpass Compustat and Orbis in coverage and freshness using only open-source tools.

**Stack:** Docker Compose — MongoDB, TimescaleDB, Qdrant, Neo4j, Redis, Celery. LLM: Qwen (qwen2.5:72b via Ollama). Python workers.

**Scraping:** curl_cffi (chrome131 impersonation, Tier 1 ~80% coverage), Camoufox (Cloudflare/JS-heavy, Tier 3), residential proxies. Decision: always try mobile API → JSON-in-HTML → curl_cffi before Camoufox. Anti-bot guide: https://asadfix.github.io/scraping-guide/

**Data model:** Every field wrapped in ProvenanceField {value, source, scraped_at, confidence, history[]}. Source priority: SEC EDGAR (1.0) > Companies House (0.95) > LEI/GLEIF (0.93) > website (0.75) > news (0.60) > LLM (0.50).

**8 phases:** (1) Infra, (2) Canonical model + provenance, (3) Anti-bot HTTP layer, (4) Company discovery seeds, (5) Domain agents + LLM extraction, (6) Neo4j knowledge graph + GNN, (7) R³A quality loop, (8) FastAPI + eval.

**Plan document:** c:\Users\felip\Desktop\superdata\PLAN.md

**Phases completed:** ALL 8 PHASES COMPLETE
- Phase 1: infra 5/5
- Phase 2: provenance/dedup 5/5
- Phase 3: anti-bot HTTP 7/7
- Phase 4: discovery 7/7 (EDGAR 7996 CIKs; Wikidata SKIP rate-limit; OC SKIP needs API key)
- Phase 5: domain agents 7/7 (2 SKIP — patent API deprecated, Ollama not running)
- Phase 6: Neo4j knowledge graph + GNN 6/6
- Phase 7: R³A quality loop 6/6
- Phase 8: FastAPI + eval 6/6

**Key learnings (Phases 3-8):**
- Python robotparser treats 403 on robots.txt as disallow_all — use custom HTTP fetch, map 403→allow_all
- Wikidata SPARQL: property-index queries (wdt:P946/P1278/P5285) not class-scan (504 timeout). 2s delays
- OpenCorporates requires API key (OC_API_KEY env var)
- camoufox auto-downloads 713MB Firefox — link extractor must use http_client (Tier 1) only
- `from __future__ import annotations` breaks Pydantic v2 models with `date | None` — use `Optional[date]`
- psycopg2 returns Decimal for NUMERIC columns — cast to float() before MongoDB insert_one
- PatentsView API (api.patentsview.org) deprecated 2024 → now needs LENS_API_TOKEN or EPO_OPS_KEY
- qdrant-client ≥1.12 removed `.search()` method → use `.query_points()` (returns `.points` list)
- Ollama TCP connection hangs ~3.5s in Docker even with short httpx timeout (firewall drops packets silently)

**Production gaps requiring API keys:** LENS_API_TOKEN (patents), OC_API_KEY (OpenCorporates), OLLAMA_URL (LLM/embeddings)

**Why:** Build Compustat/Orbis alternative using public data only. Scale target ≥50,000 companies at launch.

**Why:** Build Compustat/Orbis alternative using public data only. Scale target ≥50,000 companies at launch.

**How to apply:** Every phase has a validation gate — must pass before proceeding. Follow SKILL.md methodology (Karpathy guidelines). No features beyond what the phase requires.
