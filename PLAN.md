# SuperData — Autonomous Company Intelligence System
## Architecture & Implementation Plan

> Methodology: SKILL.md (Karpathy Guidelines) — state assumptions, simplicity first, surgical changes, verifiable success criteria per phase.

---

## Assumptions (explicit, per SKILL.md §1)

1. Qwen runs locally via **Ollama** (`qwen2.5:72b` or `qwen2.5-coder:32b`). No API costs.
2. "All public information" means no login-walled or paywalled content.
3. Residential proxy pool is user-supplied (Bright Data, Oxylabs, or self-hosted with Gluetun). The system manages rotation; procurement is out of scope.
4. Scale target: **≥50,000 companies** at launch, eventually all public registries worldwide.
5. Scrapers respect `robots.txt` and rate limits — ethical scraping only.
6. No PII storage; LinkedIn agent is headcount-only (public aggregate).
7. Windows host → Docker Desktop runs all services; Python workers run in containers.

---

## Top-Level Repository Layout

```
superdata/
├── PLAN.md                  ← this file
├── SKILL.md
├── docker-compose.yml       ← all 6 services
├── .env.example
├── Makefile                 ← shortcuts: make up, make test, make seed
│
├── config/
│   └── settings.py          ← pydantic-settings, reads .env
│
├── core/                    ← shared models, DB clients, provenance
│   ├── db/
│   │   ├── mongo.py
│   │   ├── timescale.py
│   │   ├── qdrant.py
│   │   ├── neo4j.py
│   │   └── redis.py
│   ├── models/
│   │   ├── company.py       ← canonical Company Pydantic model
│   │   ├── financial.py     ← FinancialRow (time-series)
│   │   └── provenance.py    ← ProvenanceField wrapper
│   └── quality.py           ← data quality scorer
│
├── scrapers/                ← Phase 3 HTTP layer
│   ├── http_client.py       ← curl_cffi wrapper (Tier 1)
│   ├── browser.py           ← Camoufox wrapper (Tier 3)
│   ├── proxy_pool.py        ← rotation + ban detection
│   ├── rate_limiter.py      ← token bucket per domain
│   ├── robots.py            ← robots.txt checker
│   └── archiver.py          ← raw response storage → MongoDB
│
├── discovery/               ← Phase 4 seed agents
│   ├── edgar_seed.py
│   ├── opencorporates.py
│   ├── wikidata.py
│   ├── companies_house.py
│   ├── ebr.py
│   └── link_extractor.py
│
├── agents/                  ← Phase 5 domain scrapers
│   ├── sec_agent.py
│   ├── ir_agent.py
│   ├── website_agent.py
│   ├── news_agent.py
│   ├── linkedin_agent.py
│   ├── patent_agent.py
│   └── jobs_agent.py
│
├── extraction/              ← Phase 5 LLM extraction
│   ├── llm_client.py        ← Qwen via Ollama httpx client
│   ├── schemas.py           ← Pydantic output schemas
│   └── extractor.py         ← Crawl4AI + Qwen pipeline
│
├── graph/                   ← Phase 6 Neo4j + GNN
│   ├── builder.py           ← populate nodes/edges from extracted data
│   ├── disambiguator.py     ← entity linking
│   ├── embeddings.py        ← Node2Vec / GraphSAGE
│   └── graphrag.py          ← LangChain Neo4j retriever
│
├── quality/                 ← Phase 7 R³A loop
│   ├── contradiction.py
│   ├── confidence.py
│   ├── anomaly.py           ← TimescaleDB time-series anomaly
│   ├── ttl.py               ← staleness checker + re-queue
│   └── r3a_loop.py          ← Retrieve → Reason → Reflect → Act
│
├── api/                     ← Phase 8 FastAPI
│   ├── main.py
│   └── routers/
│       ├── company.py
│       ├── financials.py
│       ├── search.py        ← vector + GraphRAG
│       └── export.py
│
├── workers/                 ← Celery task definitions
│   ├── celery_app.py
│   ├── discovery_tasks.py
│   ├── scrape_tasks.py
│   ├── extract_tasks.py
│   ├── graph_tasks.py
│   └── quality_tasks.py
│
└── eval/                    ← Phase 8 evaluation
    ├── ground_truth.json    ← 100-company benchmark
    └── benchmark.py
```

---

## Phase 1 — Infrastructure

### docker-compose.yml services

| Service | Image | Port | Purpose |
|---------|-------|------|---------|
| MongoDB | `mongo:7` | 27017 | Company documents + raw archive |
| TimescaleDB | `timescale/timescaledb:latest-pg16` | 5432 | Financial time-series |
| Qdrant | `qdrant/qdrant:v1.9` | 6333 | Embeddings + semantic search |
| Neo4j | `neo4j:5.18-community` | 7687/7474 | Knowledge graph |
| Redis | `redis:7-alpine` | 6379 | Celery broker + dedup cache |
| Celery | custom `Dockerfile` | — | Workers (discovery/scrape/extract/graph/quality) |

### MongoDB Schema

```python
# core/models/company.py
class ProvenanceField(BaseModel):
    value: Any
    source: str           # "sec_edgar" | "companies_house" | ...
    scraped_at: datetime
    confidence: float     # 0.0–1.0
    history: list[dict]   # [{value, source, scraped_at}]

class Company(BaseModel):
    _id: str              # internal UUID
    identifiers: dict     # {lei, cik, isin, vat, companies_house_id, ...}
    name: ProvenanceField
    description: ProvenanceField
    founded: ProvenanceField
    hq_country: ProvenanceField
    employees: ProvenanceField
    industry: ProvenanceField
    # ... all fields are ProvenanceField, not raw values
    raw_sources: list[str]    # gridfs or s3 keys for raw responses
    data_quality_score: float
    last_updated: datetime
```

### TimescaleDB Schema

```sql
CREATE TABLE financial_ts (
    company_id TEXT NOT NULL,
    metric     TEXT NOT NULL,       -- 'revenue', 'net_income', 'ebitda', ...
    value      NUMERIC,
    currency   CHAR(3),
    period     DATE NOT NULL,       -- quarter-end date
    source     TEXT,
    confidence FLOAT,
    ingested_at TIMESTAMPTZ DEFAULT NOW()
);
SELECT create_hypertable('financial_ts', 'period');
CREATE INDEX ON financial_ts (company_id, metric, period DESC);
```

### Qdrant Collection

```python
# One collection: "companies"
# Vectors: 1536-dim (Qwen text embeddings)
# Payload: {company_id, name, description_chunk, source, chunk_index}
```

### Neo4j Schema

```cypher
// Nodes
(:Company {id, name, cik, lei})
(:Person {id, name, canonical_name})
(:Location {id, city, country})
(:Product {id, name})
(:Event {id, type, date, description})

// Edges
(:Company)-[:HAS_CEO {valid_from, valid_to, source, confidence}]->(:Person)
(:Company)-[:SUBSIDIARY_OF {valid_from, valid_to, source}]->(:Company)
(:Company)-[:ACQUIRED {date, value_usd, source}]->(:Company)
(:Company)-[:HEADQUARTERED_IN]->(:Location)
(:Company)-[:MAKES]->(:Product)
(:Person)-[:SITS_ON_BOARD_OF {valid_from, valid_to}]->(:Company)
```

### Validation Gate 1 (verifiable checklist)

```
[ ] docker compose up → all 6 services healthy (check with: docker compose ps)
[ ] mongo_test.py: insert 10 company docs, read back → assert equal
[ ] timescale_test.py: insert 100 rows, SELECT avg(value) GROUP BY metric → correct
[ ] qdrant_test.py: embed 50 chunks, search → top-1 is correct chunk
[ ] neo4j_test.py: CREATE (:Company)-[:HAS_CEO]->(:Person), MATCH traversal → returns edge
[ ] celery_test.py: enqueue dummy task → worker ACKs within 5 seconds (check Redis LLEN)
```

---

## Phase 2 — Canonical Data Model & Provenance

### Key Design Decisions

**Source priority chain** (highest to lowest confidence):
```python
SOURCE_PRIORITY = {
    "sec_edgar": 1.0,
    "companies_house": 0.95,
    "lei_gleif": 0.93,
    "company_website": 0.75,
    "news_wire": 0.60,
    "llm_extracted": 0.50,
}
```

**Deduplication strategy** — two companies are the same if:
1. Identical LEI, OR
2. Identical CIK, OR
3. Fuzzy name match (RapidFuzz token_sort_ratio ≥ 92) + same country + incorporated within 5 years

**Temporal versioning** — every ProvenanceField has `history: list[dict]`. When a field update arrives:
```python
def update_field(company, field_name, new_value, source, confidence):
    field = getattr(company, field_name)
    field.history.append({value: field.value, source: field.source, scraped_at: field.scraped_at})
    if SOURCE_PRIORITY[source] >= SOURCE_PRIORITY[field.source]:
        field.value = new_value
        field.source = source
        field.confidence = confidence
    # else: store in history only, don't promote
```

**Data quality scorer** (Reis & Housley dimensions):
```python
def score_company(company) -> float:
    accuracy    = mean(f.confidence for f in company.fields)
    completeness = filled_fields / total_fields
    timeliness  = mean(1 / (days_since_scraped(f) / TTL[f]) for f in company.fields)
    return 0.4 * accuracy + 0.4 * completeness + 0.2 * timeliness
```

### Validation Gate 2

```
[ ] Same company from EDGAR + Companies House → deduplicated into 1 doc, not 2
[ ] Field conflict: EDGAR revenue != press release revenue → EDGAR value promoted, PR stored in history
[ ] Historical update: CEO change → old CEO in history with valid_to date set
[ ] Quality score for 10 companies → manual spot-check matches within ±0.05
[ ] LEI lookup + CIK lookup → resolve to same MongoDB _id
```

---

## Phase 3 — Anti-Bot HTTP Layer

### Decision Tree (per scraping guide)

```
For each URL:
1. Check if mobile API exists (HTTPToolkit) → use JSON endpoint directly
2. Check for __NEXT_DATA__ in HTML → parse with chompjs, no JS needed
3. Try curl_cffi chrome131 + residential proxy (handles ~80% of targets)
4. If Cloudflare detected → Camoufox with geoip=True
5. If Akamai detected → CloakBrowser (or managed API)
6. Circuit breaker open → skip, log, retry after cooldown
```

### http_client.py (Tier 1)

```python
# scrapers/http_client.py
import curl_cffi.requests as cffi_requests
from .rate_limiter import RateLimiter
from .proxy_pool import ProxyPool
from .archiver import archive_response

class HTTPClient:
    def get(self, url: str, **kwargs):
        proxy = ProxyPool.get(url)
        RateLimiter.wait(url)
        resp = cffi_requests.get(
            url,
            impersonate="chrome131",
            proxy=proxy,
            timeout=30,
            **kwargs,
        )
        archive_response(url, resp)   # always archive raw
        return resp
```

### rate_limiter.py (token bucket)

```python
# scrapers/rate_limiter.py
# Token bucket: 24 req/min default (Akamai safe rate)
# Per-domain state stored in Redis with TTL
```

### Anti-bot detector

```python
# scrapers/detector.py
def detect_protection(response) -> str:
    if "_abck" in response.cookies: return "akamai"
    if "cf_clearance" in response.cookies: return "cloudflare"
    if "__ddg" in response.cookies: return "datadome"
    if response.status_code == 429: return "rate_limited"
    return "none"
```

### archiver.py — raw storage

Every HTTP response → stored to MongoDB `raw_archive` collection:
```python
{url, timestamp, status_code, headers, body_bytes, request_metadata}
```
This enables replay without re-scraping.

### Validation Gate 3

```
[ ] curl_cffi GET https://efts.sec.gov/LATEST/search-index → 200 OK, JA4 passes
[ ] Camoufox fetches Cloudflare-protected IR page → cf_clearance in cookies
[ ] Proxy rotation: 20 requests → logs show ≥5 distinct exit IPs
[ ] Detector: run against 5 known-protected sites → correct label each
[ ] Rate limiter: 100 rapid requests same domain → Redis token bucket throttles after burst
[ ] Circuit breaker: mock 503 storm (10 consecutive) → breaker opens; after 60s cooldown → reopens
[ ] Archiver: every request retrievable by (url, timestamp) from raw_archive
```

---

## Phase 4 — Company Discovery

### Seed Sources & Expected Yield

| Source | Method | Expected Yield |
|--------|--------|---------------|
| SEC EDGAR | Full-text search API + bulk download | ~10,000 public US filers |
| OpenCorporates | REST API (free tier: 50 req/day) | ~1,000+/day across jurisdictions |
| Wikidata SPARQL | `SELECT ?company WHERE { ?company wdt:P31 wd:Q4830453 }` | ~100,000 entities |
| Companies House UK | Bulk CSV download (free, monthly) | ~5M UK companies |
| EBR (EU) | XML feeds per member state | varies |
| Link extractor | BFS from known IR pages | subsidiary discovery |

### Priority Scorer

```python
def priority_score(company_stub) -> float:
    score = 0
    if company_stub.get("cik"): score += 3      # SEC filer → lots of data
    if company_stub.get("lei"): score += 2
    if company_stub.get("isin"): score += 2      # listed company
    if company_stub.get("employees_est", 0) > 1000: score += 1
    # Dormant/shell companies score low → processed last
    return score
```

Companies enqueued into Redis sorted set by `priority_score` (Celery priority queue).

### Validation Gate 4

```
[ ] EDGAR seed: ≥10,000 unique CIKs in discovery queue after edgar_seed.py run
[ ] OpenCorporates: ≥1,000 companies from 3 jurisdictions (US, UK, DE minimum)
[ ] Wikidata: ≥5,000 entities each with ≥1 external identifier
[ ] Dedup: Apple Inc via EDGAR + Wikidata → 1 MongoDB doc, not 2
[ ] Priority: FAANG companies all score ≥6, dormant shells score ≤1
[ ] Link extractor: from apple.com → discovers investor.apple.com as related entity
```

---

## Phase 5 — Domain Agents + LLM Extraction

### Agent Architecture

Each agent is a Celery task that receives `(company_id, url)` and outputs structured data:

```
Celery task → HTTP fetch (Phase 3 client) → raw archive
           → parser (SEC XML / RSS / HTML)
           → LLM extractor (Qwen) if unstructured
           → Pydantic validation
           → write to MongoDB with provenance
           → enqueue graph_tasks.update_graph
```

### LLM Client (Qwen via Ollama)

```python
# extraction/llm_client.py
import httpx

OLLAMA_URL = "http://ollama:11434/api/generate"
MODEL = "qwen2.5:72b"   # or qwen2.5-coder:32b for structured extraction

def extract_structured(html: str, schema: type[BaseModel]) -> BaseModel:
    prompt = f"""Extract the following JSON from the HTML. 
    Schema: {schema.model_json_schema()}
    HTML: {html[:8000]}
    Return ONLY valid JSON matching the schema."""
    
    resp = httpx.post(OLLAMA_URL, json={"model": MODEL, "prompt": prompt, "stream": False})
    return schema.model_validate_json(resp.json()["response"])
```

### Key Extraction Schemas (Pydantic)

```python
# extraction/schemas.py
class SECFilingExtract(BaseModel):
    revenue: float | None
    net_income: float | None
    eps: float | None
    period_end: date
    executives: list[dict]      # [{name, title}]
    subsidiaries: list[str]
    risk_factors: list[str]

class NewsEventExtract(BaseModel):
    event_type: str             # "M&A" | "executive_change" | "earnings"
    acquirer: str | None
    target: str | None
    deal_value_usd: float | None
    date: date
    companies_mentioned: list[str]

class CompanyPageExtract(BaseModel):
    description: str
    founded_year: int | None
    hq_city: str | None
    hq_country: str | None
    products: list[str]
    employee_count: int | None
```

### SEC Agent (most data-rich)

```python
# agents/sec_agent.py
# EDGAR XBRL API: structured financials without LLM
# Full-text: LLM extraction for risk factors, executive bios
# Rate limit: EDGAR allows 10 req/s with User-Agent header
```

### Validation Gate 5

```
[ ] SEC agent: Apple 10-K → revenue matches known value ±1%
[ ] IR agent: any earnings press release → revenue guidance extracted
[ ] LLM extractor: 'About' page of 3 companies → description, founding year, HQ all correct
[ ] News agent: M&A announcement → acquirer, target, deal value parsed
[ ] Patent agent: Tesla → ≥5 patents with inventor names
[ ] End-to-end: 1 company: discovery → scrape → extract → stored in <5 min
[ ] Contradiction detector: same metric from 2 sources differs >5% → flagged in MongoDB
```

---

## Phase 6 — Knowledge Graph

### Graph Population Strategy

```python
# graph/builder.py
# After each extraction, run:
def update_graph(company_id: str, extracted: dict):
    # 1. Upsert Company node
    # 2. For each executive: upsert Person node, create HAS_CEO/HAS_CFO edge with valid_from
    # 3. For each subsidiary: upsert Company node, create SUBSIDIARY_OF edge
    # 4. For each M&A event: create ACQUIRED edge with date + value
    # All edges tagged: {source, confidence, valid_from, valid_to=None}
```

### Relationship Extraction via Qwen

```python
# graph/disambiguator.py
# Input: "John Smith became CEO of Acme Corp in March 2023"
# Output: {subject: "Acme Corp", relation: "HAS_CEO", object: "John Smith", valid_from: "2023-03-01"}
# Entity disambiguation: fuzzy match against existing Company/Person nodes before creating new
```

### Graph Embeddings

```python
# graph/embeddings.py
# Node2Vec: random walks on Company graph → 128-dim embeddings → stored in Qdrant
# These power: "find companies similar to X" and GNN input features
```

### GNN (PyTorch Geometric)

```python
# graph/gnn.py
# GraphSAGE for:
#   - Link prediction: predict undisclosed subsidiary/supply chain relationships
#   - Node classification: infer industry sector from neighbourhood
# Training data: known relationships from EDGAR ownership filings
```

### GraphRAG Query Engine

```python
# graph/graphrag.py
# LangChain Neo4jGraph + Qwen
# "Who are Apple's main suppliers?" →
#   Cypher: MATCH (:Company {name:"Apple"})-[:SUPPLIED_BY]->(s) RETURN s.name →
#   Qwen synthesizes answer from Cypher results
```

### Validation Gate 6

```
[ ] Neo4j: Apple → Tim Cook (HAS_CEO) → Cook → other board seats → traversal correct
[ ] Relationship extraction: "Company A acquired Company B for $1B" → ACQUIRED edge exists
[ ] Temporal: ex-CEO with departure date → valid_to set on edge, successor linked
[ ] Disambiguation: "Apple" in news → resolved to Apple Inc., not Apple Records (wdt:Q312)
[ ] Graph embeddings: cosine(Apple, Samsung) > cosine(Apple, JPMorgan)
[ ] GNN link prediction: held-out known subsidiary → model predicts edge (AUC > 0.75)
[ ] GraphRAG: "Who are Apple's main suppliers?" → Foxconn, TSMC in answer
```

---

## Phase 7 — R³A Quality Loop

### R³A Loop (Devlin pattern)

```
RETRIEVE: new 8-K filing ingested via SEC EDGAR webhook
REASON:   compare new CEO name to existing company.ceo.value
REFLECT:  if different → contradiction detected → log with both values + sources
ACT:      if new source priority ≥ existing → update field, preserve history
          if new source priority < existing → store as alternate, flag for review
          if numerical field differs >5% from other source → enqueue human_review
```

### Contradiction Detector

```python
# quality/contradiction.py
NUMERIC_THRESHOLD = 0.05   # 5% divergence triggers flag
TEXT_SIMILARITY_THRESHOLD = 0.85  # below this → flag if same field

def check_contradiction(field_name, value_a, source_a, value_b, source_b):
    if is_numeric(field_name):
        if abs(value_a - value_b) / max(abs(value_a), 1) > NUMERIC_THRESHOLD:
            return ContradictionFlag(field_name, value_a, source_a, value_b, source_b)
```

### TTL Policy (per field type)

```python
# quality/ttl.py
TTL_DAYS = {
    "financials":   92,   # quarterly
    "news":          1,
    "leadership":   30,
    "description": 180,
    "headcount":    30,
    "patent":      365,
}
# Celery beat schedule: daily scan for stale fields → re-enqueue scrape tasks
```

### Anomaly Detection

```python
# quality/anomaly.py
# TimescaleDB query: 3 consecutive quarters of declining revenue
# Uses stats_agg from timescaledb toolkit
# Flag → human_review queue
```

### Validation Gate 7

```
[ ] Contradiction: 10-K revenue vs press release >5% diff → ContradictionFlag created
[ ] Confidence: SEC field confidence > news-extracted field confidence
[ ] R³A: new 8-K with CEO change → company.ceo updated, old value in history with valid_to
[ ] Financial ratios: P/E for 10 companies matches Bloomberg ±2%
[ ] Trend detector: 3 consecutive revenue declines → AnomalyFlag created
[ ] TTL: field scraped 95 days ago (>92 day TTL) → marked stale, re-queued
[ ] Human review queue: <5% of all fields in queue (measures automation quality)
```

---

## Phase 8 — API & Evaluation

### FastAPI Endpoints

```
GET  /companies/{id}                    → Company document
GET  /companies/{id}/financials         → time-series from TimescaleDB
GET  /companies/search?q=...            → vector search (Qdrant)
POST /companies/graphrag                → {query: str} → LLM answer from Neo4j
GET  /companies/{id}/peers              → similar companies by graph embedding
GET  /export/parquet?filter=...         → bulk Parquet export
GET  /admin/coverage                    → companies count, field freshness stats
GET  /admin/agents                      → Celery worker health, queue depth
```

### Performance Targets

- Company lookup: <200ms p99 (MongoDB index on identifiers)
- Vector search: <100ms p99 (Qdrant HNSW)
- GraphRAG: <3s p99 (Cypher + Qwen inference)

### Evaluation Suite

```python
# eval/benchmark.py
# ground_truth.json: 100 companies × known fields (from Wikipedia + annual reports)
# Metrics:
#   accuracy    = correct_fields / total_fields_attempted
#   completeness = filled_fields / expected_fields
#   timeliness  = fields_within_ttl / total_fields
# Target: accuracy ≥ 90%, completeness ≥ 80%, timeliness ≥ 80%
```

### Benchmark vs Compustat/Orbis

Measure on publicly verifiable metrics (revenue, employee count, HQ country) for 1,000 EDGAR companies:
- Coverage: fields present vs Compustat
- Freshness: days since last update vs quarterly Compustat release
- Accuracy: vs reported 10-K values

### Validation Gate 8 (Launch)

```
[ ] Company lookup p99 <200ms (load test with locust: 100 concurrent users)
[ ] GraphRAG: 20 benchmark questions → ≥80% correct vs ground truth
[ ] Vector search: "German industrial manufacturers" → top 10 all correct
[ ] Eval suite: ≥90% accuracy on 100-company ground truth
[ ] Coverage: ≥50,000 companies with ≥10 fields each
[ ] Freshness: ≥80% financial fields updated within TTL
[ ] Raw archive: 100 random archived URLs replayable (content matches original)
```

---

## Build Order & Dependencies

```
Phase 1 → Phase 2 → Phase 3 ──────────────────────────────┐
                          ↓                                 │
                    Phase 4 (discovery) → Phase 5 (agents) ┘
                                               ↓
                                         Phase 6 (graph)
                                               ↓
                                         Phase 7 (quality)
                                               ↓
                                         Phase 8 (API + eval)
```

Phases 1–3 are infrastructure and can be built and validated before any scraping.
Phase 4 and 5 run in parallel once Phase 3 is validated.

---

## Key Open-Source Dependencies

| Purpose | Library | Version |
|---------|---------|---------|
| TLS spoofing | `curl_cffi` | latest |
| JS rendering | `camoufox` | latest |
| LLM extraction | `crawl4ai` | latest |
| LLM inference | Ollama + `qwen2.5:72b` | latest |
| Data validation | `pydantic` v2 | ≥2.7 |
| Task queue | `celery` + `redis` | ≥5.3 |
| Graph ML | `torch_geometric` | ≥2.5 |
| API | `fastapi` + `uvicorn` | ≥0.111 |
| Dedup fuzzy match | `rapidfuzz` | ≥3.9 |
| HTML parsing | `selectolax` | latest |
| JS object parsing | `chompjs` | latest |
| Anomaly detection | `adtk` | latest |

---

## Anti-Bot Strategy Summary (from scraping guide)

| Target | Detected By | Strategy |
|--------|------------|---------|
| SEC EDGAR | None | curl_cffi, User-Agent required, 10 req/s |
| Cloudflare | JA4+, Turnstile | Camoufox + geoip=True (100% pass rate 2026) |
| Akamai | 60 extension probes, session | Static ISP proxy, no rotation mid-session |
| DataDome | ML model per site | `__NEXT_DATA__` first, curl_cffi chrome124 + residential |
| General | TLS JA4 mismatch | curl_cffi chrome131 impersonation as default |

**Rule:** Never start at Camoufox. Always try the mobile/JSON/HTML path first (per guide's decision tree).

---

## What to Build First (Day 1)

1. `docker-compose.yml` with all 6 services
2. `config/settings.py` (pydantic-settings reading .env)
3. `core/db/*.py` (thin client wrappers for each DB)
4. `core/models/company.py` + `provenance.py`
5. Validation Gate 1 test scripts

Everything after that builds on this foundation. Start Phase 1, validate, then Phase 2, validate, etc. Never proceed past a gate with failing checks.
