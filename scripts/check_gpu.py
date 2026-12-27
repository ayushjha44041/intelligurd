#!/usr/bin/env python3
"""Milestone 3.1: check that PyTorch can run on this machine. Downloads nothing.

    python scripts/check_gpu.py                  # expects a working GPU
    python scripts/check_gpu.py --device cpu     # CPU fallback only

The workload is a small synthetic network. It shows that the device works; it says
nothing about the speed or memory use of the detection model chosen later.
"""

import argparse
import platform
import resource
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))


def show(label, value):
    print(f"{label:24} {value}")


def host():
    show("Python", platform.python_version())
    show("Kernel", platform.release())
    show("WSL", "yes" if "microsoft" in platform.release().lower() else "no")
    meminfo = Path("/proc/meminfo")
    if meminfo.exists():
        kb = int(meminfo.read_text().split("MemTotal:")[1].split()[0])
        show("RAM visible", f"{kb / 1024**2:.1f} GB")
    show("Disk free", f"{shutil.disk_usage('.').free / 1024**3:.0f} GB")
    if not shutil.which("nvidia-smi"):
        show("nvidia-smi", "not found")
        return
    done = subprocess.run(
        ["nvidia-smi", "--query-gpu=name,driver_version,memory.total,memory.used", "--format=csv,noheader"],
        capture_output=True, text=True, timeout=30,
    )
    show("nvidia-smi", done.stdout.strip() or done.stderr.strip() or "failed")


def workload(torch, device):
    """Batch-1 convolutions on a 640x640 input, the usual detector input size."""
    torch.manual_seed(0)
    layers = []
    channels = 3
    for width in (32, 64, 128, 256):
        layers += [torch.nn.Conv2d(channels, width, 3, stride=2, padding=1), torch.nn.SiLU()]
        channels = width
    model = torch.nn.Sequential(*layers).eval()
    frame = torch.rand(1, 3, 640, 640)
    with torch.inference_mode():
        reference = model(frame)
        model, frame = model.to(device), frame.to(device)
        output = model(frame)  # warm-up
        if device == "cuda":
            torch.cuda.synchronize()
        start = time.perf_counter()
        for _ in range(20):
            output = model(frame)
        if device == "cuda":
            torch.cuda.synchronize()
        elapsed = (time.perf_counter() - start) / 20
    error = (output.cpu() - reference).abs().max().item()
    return elapsed * 1000, error


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--device", choices=["auto", "cuda", "cpu"], default="auto")
    args = parser.parse_args()
    host()
    try:
        import torch
        import torchvision
    except ImportError as error:
        show("RESULT", f"FAIL: {error}. Install backend/requirements-ai.txt")
        return 1
    from app.ai.device import gpu_memory, select_device

    show("torch", torch.__version__)
    show("torchvision", torchvision.__version__)
    show("CUDA in this build", torch.version.cuda or "none (CPU-only build)")
    try:
        device = select_device(args.device)
    except RuntimeError as error:
        show("RESULT", f"FAIL: {str(error).splitlines()[0]}")
        return 1
    show("Device selected", f"{device.type}: {device.name}")
    show("Why", device.reason)

    # torchvision's compiled operator, which detectors rely on
    boxes = torch.tensor([[0.0, 0, 10, 10], [1, 1, 11, 11]], device=device.type)
    keep = torchvision.ops.nms(boxes, torch.tensor([0.9, 0.8], device=device.type), 0.5)
    show("torchvision NMS", "ok" if keep.tolist() == [0] else f"unexpected: {keep.tolist()}")

    milliseconds, error = workload(torch, device.type)
    show("Synthetic pass", f"{milliseconds:.1f} ms")
    show("Largest CPU difference", f"{error:.2e}")
    for key, value in (gpu_memory() or {}).items():
        show(f"GPU {key}", f"{value} MB")
    show("Peak process RAM", f"{resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024} MB")

    if keep.tolist() != [0] or error > 1e-2:
        show("RESULT", "FAIL: wrong numerical output")
        return 1
    if args.device == "auto" and device.type == "cpu":
        show("RESULT", "CPU ONLY: works, but the GPU is not being used")
        return 2
    show("RESULT", f"PASS on {device.type}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
