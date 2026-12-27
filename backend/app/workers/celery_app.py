from celery import Celery

from app.core.config import get_settings

celery = Celery(
    "intelliguard",
    broker=get_settings().redis_url or "redis://localhost:6379/0",
    include=["app.workers.tasks"],
)
celery.conf.update(
    task_ignore_result=True,  # PostgreSQL is the record of job state
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    worker_concurrency=1,  # one FFmpeg at a time on an 8 GB laptop
    worker_max_tasks_per_child=50,
    task_soft_time_limit=1900,
    task_time_limit=2100,
    broker_connection_retry_on_startup=True,
    broker_transport_options={"socket_timeout": 5, "socket_connect_timeout": 2},
    task_publish_retry_policy={"max_retries": 1, "interval_start": 0.2},
)
