"""Celery worker untuk produksi.

celery -A app.worker worker -Q priority,default --concurrency 4
celery -A app.worker beat
"""
from celery import Celery

from .config import get_settings

celery = Celery("hoaxguard", broker=get_settings().REDIS_URL or "memory://")
celery.conf.update(
    task_acks_late=True,
    task_time_limit=900,
    worker_prefetch_multiplier=1,
    task_ignore_result=True,
    beat_schedule={"maintenance": {"task": "app.worker.run_maintenance", "schedule": 1800}},
    task_routes={"app.worker.run_maintenance": {"queue": "default"}},
)
app = celery


@celery.task
def run_analysis(analysis_id: str) -> None:
    from .jobs import execute

    execute(analysis_id)


@celery.task
def run_maintenance() -> None:
    from .jobs import maintenance

    maintenance()
