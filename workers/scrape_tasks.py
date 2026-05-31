"""Celery tasks for Phase 5 domain agents."""
from .celery_app import app


@app.task(name="agents.run_sec", time_limit=120)
def run_sec(company_id: str, cik: str) -> dict:
    from agents.sec_agent import run
    return run(company_id, cik)


@app.task(name="agents.run_website", time_limit=60)
def run_website(company_id: str, website_url: str) -> dict | None:
    from agents.website_agent import run
    result = run(company_id, website_url)
    return result.model_dump() if result else None


@app.task(name="agents.run_ir", time_limit=120)
def run_ir(company_id: str, website_url: str) -> dict | None:
    from agents.ir_agent import run
    return run(company_id, website_url)


@app.task(name="agents.run_news", time_limit=120)
def run_news(company_id: str, company_name: str) -> list[dict]:
    from agents.news_agent import run
    return run(company_id, company_name)


@app.task(name="agents.run_patents", time_limit=60)
def run_patents(company_id: str, assignee_name: str) -> list[dict]:
    from agents.patent_agent import run
    return [p.model_dump() for p in run(company_id, assignee_name)]


@app.task(name="agents.run_jobs", time_limit=60)
def run_jobs(company_id: str, website_url: str, ats_slug: str | None = None) -> list[dict]:
    from agents.jobs_agent import run
    return [j.model_dump() for j in run(company_id, website_url, ats_slug)]


@app.task(name="agents.run_linkedin", time_limit=30)
def run_linkedin(company_id: str, company_name: str) -> dict | None:
    from agents.linkedin_agent import run
    return run(company_id, company_name)


def run_all_agents(company_id: str, company_data: dict):
    """
    Fire all domain agents in parallel for a single company.
    company_data: {cik, website_url, company_name, ats_slug}
    """
    from celery import group
    tasks = []

    if company_data.get("cik"):
        tasks.append(run_sec.s(company_id, company_data["cik"]))
    if company_data.get("website_url"):
        tasks.append(run_website.s(company_id, company_data["website_url"]))
        tasks.append(run_ir.s(company_id, company_data["website_url"]))
        tasks.append(run_jobs.s(company_id, company_data["website_url"],
                                company_data.get("ats_slug")))
    if company_data.get("company_name"):
        tasks.append(run_news.s(company_id, company_data["company_name"]))
        tasks.append(run_linkedin.s(company_id, company_data["company_name"]))
        tasks.append(run_patents.s(company_id, company_data["company_name"]))

    if tasks:
        return group(tasks).apply_async()
