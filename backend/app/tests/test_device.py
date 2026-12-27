"""Skipped unless requirements-ai.txt is installed."""

import pytest

torch = pytest.importorskip("torch")

from app.ai.device import gpu_memory, select_device  # noqa: E402


def test_cpu_can_be_forced():
    assert select_device("cpu").type == "cpu"


def test_auto_falls_back_to_cpu_without_a_gpu(monkeypatch):
    monkeypatch.setattr(torch.cuda, "is_available", lambda: False)
    device = select_device()
    assert device.type == "cpu" and "cannot see" in device.reason
    assert gpu_memory() is None
    with pytest.raises(RuntimeError):
        select_device("cuda")


def test_auto_falls_back_when_the_gpu_fails_on_use(monkeypatch):
    def broken(*_args, **_kwargs):
        raise RuntimeError("CUDA error: no kernel image is available\nlong trace")

    monkeypatch.setattr(torch.cuda, "is_available", lambda: True)
    monkeypatch.setattr(torch, "ones", broken)
    device = select_device()
    assert device.type == "cpu" and device.reason == "CUDA error: no kernel image is available"


@pytest.mark.skipif(not torch.cuda.is_available(), reason="needs a real GPU")
def test_real_gpu():
    assert select_device("cuda").type == "cuda"
    assert gpu_memory()["total"] > 0


def test_unknown_preference_rejected():
    with pytest.raises(ValueError):
        select_device("tpu")
