"""Pretrained weights: official YOLOX release assets, verified by SHA-256.

    python -m app.ai.weights          download every model into AI_WEIGHTS_DIR

The hashes were recorded from the first download; they detect later changes or corruption."""

import hashlib
import os
import urllib.request
from pathlib import Path

RELEASE = "https://github.com/Megvii-BaseDetection/YOLOX/releases/download/0.1.1rc0"

# name: (depth, width, input size, sha256)
MODELS = {
    "yolox_tiny": (0.33, 0.375, 416, "9de513de589ac98bb92d3bca53b5af7b9acfa9b0bacb831f7999d0f7afaee8f0"),
    "yolox_s": (0.33, 0.50, 640, "f55ded7181e1b0c13285c56e7790b8f0e8f8db590fe4edb37f0b7f345c913a30"),
}


def weights_dir() -> Path:
    return Path(os.environ.get("AI_WEIGHTS_DIR") or Path(__file__).resolve().parents[2] / "weights")


def _sha256(path: Path) -> str:
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def fetch(name: str) -> Path:
    """Path to the verified weights file, downloading it if missing."""
    if name not in MODELS:
        raise ValueError(f"Unknown model {name!r}; choose from {', '.join(MODELS)}")
    expected = MODELS[name][3]
    path = weights_dir() / f"{name}.pth"
    if not path.is_file():
        path.parent.mkdir(parents=True, exist_ok=True)
        partial = path.with_suffix(".part")
        urllib.request.urlretrieve(f"{RELEASE}/{name}.pth", partial)
        partial.rename(path)
    if _sha256(path) != expected:
        path.unlink()
        raise RuntimeError(f"{name}: downloaded weights do not match the recorded SHA-256")
    return path


if __name__ == "__main__":
    for model in MODELS:
        print(f"{model}: {fetch(model)}")
