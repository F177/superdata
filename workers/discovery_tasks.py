"""Celery tasks for Phase 4 company discovery."""
from celery import group

from .celery_app import app


@app.task(name="discovery.run_edgar_seed", time_limit=300)
def run_edgar_seed() -> dict:
    from discovery.edgar_seed import run
    added = run()
    return {"source": "edgar", "added": added}


@app.task(name="discovery.run_wikidata", time_limit=300)
def run_wikidata(limit: int = 10_000) -> dict:
    from discovery.wikidata import run
    added = run(limit)
    return {"source": "wikidata", "added": added}


@app.task(name="discovery.run_opencorporates", time_limit=600)
def run_opencorporates(jurisdictions: list[str] | None = None) -> dict:
    from discovery.opencorporates import run
    added = run(jurisdictions)
    return {"source": "opencorporates", "added": added}


@app.task(name="discovery.run_companies_house", time_limit=1800)
def run_companies_house(limit: int = 50_000) -> dict:
    from discovery.companies_house import run
    added = run(limit)
    return {"source": "companies_house", "added": added}


@app.task(name="discovery.run_ebr", time_limit=300)
def run_ebr() -> dict:
    from discovery.ebr import run
    added = run()
    return {"source": "ebr", "added": added}


@app.task(name="discovery.extract_links", time_limit=120)
def extract_links(seed_url: str, company_name: str) -> dict:
    from discovery.link_extractor import extract
    found = extract(seed_url, company_name)
    return {"seed": seed_url, "discovered": len(found)}


def run_all_seeds() -> object:
    """Kick off all quick discovery seeds in parallel (excludes Companies House bulk)."""
    return group(
        run_edgar_seed.s(),
        run_wikidata.s(),
        run_opencorporates.s(),
        run_ebr.s(),
    ).apply_async()
