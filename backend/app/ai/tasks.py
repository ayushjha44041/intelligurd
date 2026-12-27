"""AI worker tasks. Milestone 3.1 has only a device check: no video is analysed yet."""

import os
from dataclasses import asdict

from celery.utils.log import get_task_logger

from app.ai.celery_app import celery
from app.ai.device import gpu_memory, select_device

log = get_task_logger(__name__)


@celery.task(name="intelliguard.ai.device_check")
def device_check() -> dict:
    """AI_DEVICE: "auto" (CPU fallback), "cuda" (fail without a GPU) or "cpu"."""
    device = select_device(os.environ.get("AI_DEVICE", "auto"))
    report = {**asdict(device), "memory_mb": gpu_memory() if device.type == "cuda" else None}
    log.info("Device check: %s", report)
    return report
