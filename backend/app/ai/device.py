"""Choose the inference device and report GPU memory. torch is imported lazily so the
API process never loads it."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Device:
    type: str  # "cuda" or "cpu"
    name: str
    reason: str


def select_device(preference: str = "auto") -> Device:
    """"auto" falls back to the CPU and says why; "cuda" fails instead of falling back."""
    if preference not in ("auto", "cuda", "cpu"):
        raise ValueError("Device preference must be auto, cuda or cpu")
    if preference == "cpu":
        return Device("cpu", "CPU", "requested")

    import torch

    try:
        if not torch.cuda.is_available():
            raise RuntimeError("PyTorch cannot see a CUDA GPU")
        # "Available" is not enough: unsupported GPUs and drivers fail on first real use.
        (torch.ones(8, device="cuda") * 2).sum().item()
        return Device("cuda", torch.cuda.get_device_name(0), "GPU test operation succeeded")
    except RuntimeError as error:
        if preference == "cuda":
            raise
        return Device("cpu", "CPU", str(error).splitlines()[0])


def gpu_memory() -> dict[str, int] | None:
    """Memory in MB, or None without a GPU. "free" includes use by other programs."""
    import torch

    if not torch.cuda.is_available():
        return None
    free, total = torch.cuda.mem_get_info()
    mb = 1024**2
    return {
        "total": total // mb,
        "free": free // mb,
        "allocated_by_torch": torch.cuda.memory_allocated() // mb,
        "peak_reserved_by_torch": torch.cuda.max_memory_reserved() // mb,
    }
