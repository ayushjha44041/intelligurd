"""Celery app for the AI worker. It needs only the broker address, so the AI container
gets no database password or application secrets."""

import os

from celery import Celery

AI_QUEUE = "ai"

celery = Celery(
    "intelliguard-ai",
    broker=os.environ.get("REDIS_URL", "redis://localhost:6379/0"),
    include=["app.ai.tasks"],
)
celery.conf.update(
    task_default_queue=AI_QUEUE,
    task_routes={"intelliguard.ai.*": {"queue": AI_QUEUE}},
    task_ignore_result=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,  # one job at a time on a 4 GB GPU
    broker_connection_retry_on_startup=True,
)
