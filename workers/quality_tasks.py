"""Celery tasks for Phase 7 R³A quality loop."""
from .celery_app import app


@app.task(name="quality.run_r3a", time_limit=120)
def run_r3a_task(company_id: str) -> dict:
    from quality.r3a import run_r3a
    return run_r3a(company_id)


@app.task(name="quality.run_batch", time_limit=600)
def run_r3a_batch(company_ids: list[str]) -> list[dict]:
    from quality.r3a import run_r3a
    return [run_r3a(cid) for cid in company_ids]
