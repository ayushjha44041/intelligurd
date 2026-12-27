from app.ai.celery_app import AI_QUEUE, celery
from app.ai.tasks import device_check
from app.workers.celery_app import celery as file_worker


def test_ai_tasks_use_their_own_queue():
    route = celery.amqp.router.route({}, "intelliguard.ai.device_check")
    assert route["queue"].name == AI_QUEUE
    assert file_worker.conf.task_default_queue != AI_QUEUE


def test_device_check_runs_on_cpu_without_loading_torch(monkeypatch):
    monkeypatch.setenv("AI_DEVICE", "cpu")
    assert device_check() == {"type": "cpu", "name": "CPU", "reason": "requested", "memory_mb": None}
