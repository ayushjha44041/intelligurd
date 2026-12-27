"""The one place the API hands work to Celery."""

import logging

from app.workers.tasks import check_connection_task, run_job_task

log = logging.getLogger("uvicorn.error")

_TASKS = {"job": run_job_task, "connection": check_connection_task}


def enqueue(kind: str, identifier: str) -> bool:
    """False when the broker cannot be reached, so the caller can record that."""
    try:
        _TASKS[kind].delay(identifier)
        return True
    except Exception as error:
        log.error("Could not queue %s task: %s", kind, type(error).__name__)
        return False
