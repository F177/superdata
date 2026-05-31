from celery import Celery
from config.settings import settings

app = Celery(
    "superdata",
    broker=settings.redis_url,
    backend=settings.redis_url,
)
app.conf.task_serializer = "json"
app.conf.result_serializer = "json"
app.conf.accept_content = ["json"]


@app.task(name="workers.celery_app.ping")
def ping() -> str:
    return "pong"
