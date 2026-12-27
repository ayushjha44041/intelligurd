"""Person detection on a video file. Detects that a person is present, never who it is.

    python -m app.ai.detect VIDEO [--model yolox_tiny] [--sample-fps 2] [--output result.json]
"""

import argparse
import json
import os
import sys
import time
from pathlib import Path

import numpy as np
import torch
from torchvision.ops import nms

from app.ai import video
from app.ai.device import select_device
from app.ai.weights import MODELS, fetch
from app.ai.yolox import YOLOX

PERSON = 0  # COCO class index
PADDING = 114


def person_boxes(output, ratio, width, height, confidence, iou=0.45) -> list[dict]:
    """One frame of network output -> boxes as fractions (0..1) of the video frame."""
    class_score, class_id = output[:, 5:].max(1)
    scores = output[:, 4] * class_score
    keep = (class_id == PERSON) & (scores >= confidence)
    cx, cy, w, h = output[keep, :4].unbind(1)
    boxes = torch.stack((cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2), 1) / ratio
    scores = scores[keep]
    boxes[:, 0::2] = boxes[:, 0::2].clamp(0, width)
    boxes[:, 1::2] = boxes[:, 1::2].clamp(0, height)
    visible = (boxes[:, 2] > boxes[:, 0]) & (boxes[:, 3] > boxes[:, 1])
    boxes, scores = boxes[visible], scores[visible]
    found = []
    for i in nms(boxes, scores, iou).tolist():
        x1, y1, x2, y2 = boxes[i].tolist()
        found.append({
            "label": "person",
            "confidence": round(scores[i].item(), 4),
            "box": [round(v, 4) for v in (x1 / width, y1 / height, x2 / width, y2 / height)],
        })
    return found


class Detector:
    def __init__(self, model: str = "yolox_tiny", device: str = "auto"):
        depth, width, self.size, _ = MODELS.get(model) or (None,) * 4
        path = fetch(model)  # raises ValueError for an unknown name
        self.model_name = model
        self.info = select_device(device)
        self.network = YOLOX(depth, width)
        state = torch.load(path, map_location="cpu", weights_only=True)
        self.network.load_state_dict(state["model"])
        self.network.eval().to(self.info.type)

    def _infer(self, batch: list[np.ndarray]) -> torch.Tensor:
        """Frames already scaled to fit the input; pad bottom and right. Returns CPU output."""
        padded = np.full((len(batch), self.size, self.size, 3), PADDING, np.uint8)
        for i, frame in enumerate(batch):
            padded[i, : frame.shape[0], : frame.shape[1]] = frame
        tensor = torch.from_numpy(padded).permute(0, 3, 1, 2).to(self.info.type).float()
        with torch.inference_mode():
            return self.network(tensor).cpu()

    def run(self, path: Path, sample_fps: float = 2.0, confidence: float = 0.35,
            batch_size: int = 4, progress=None) -> dict:
        if not (0 < sample_fps <= 30 and 0 < confidence < 1 and 1 <= batch_size <= 32):
            raise ValueError("sample_fps must be in (0, 30], confidence in (0, 1), batch_size 1-32")
        started = time.perf_counter()
        info = video.probe(path)
        sample_fps = min(sample_fps, info.fps)  # never invent frames
        ratio = min(self.size / info.width, self.size / info.height)
        scaled = (max(1, int(info.width * ratio)), max(1, int(info.height * ratio)))
        expected = max(1, round(info.duration * sample_fps))
        if self.info.type == "cuda":
            torch.cuda.reset_peak_memory_stats()

        results, pending, inference = [], [], 0.0

        def flush():
            nonlocal batch_size, inference
            while pending:
                chunk = pending[:batch_size]
                t0 = time.perf_counter()
                try:
                    outputs = self._infer([frame for _, frame in chunk])
                except torch.cuda.OutOfMemoryError:
                    if batch_size == 1:
                        raise
                    torch.cuda.empty_cache()
                    batch_size //= 2
                    continue
                inference += time.perf_counter() - t0
                for (timestamp, _), output in zip(chunk, outputs):
                    persons = person_boxes(output, ratio, info.width, info.height, confidence)
                    results.append({"timestamp": round(timestamp, 3), "persons": persons})
                del pending[: len(chunk)]
                if progress:
                    progress(min(99, len(results) * 100 // expected))

        for item in video.frames(path, scaled, sample_fps):
            pending.append(item)
            if len(pending) >= batch_size:
                flush()
        flush()

        counts = [len(f["persons"]) for f in results]
        total = time.perf_counter() - started
        return {
            "model": self.model_name,
            "device": self.info.type,
            "video": {"width": info.width, "height": info.height, "fps": round(info.fps, 3),
                      "duration_seconds": round(info.duration, 3)},
            "settings": {"sample_fps": round(sample_fps, 3), "confidence": confidence,
                         "batch_size": batch_size},
            "summary": {
                "frames_analysed": len(results),
                "frames_with_persons": sum(1 for c in counts if c),
                # Persons seen at once. Not a count of different people: there is no tracking.
                "max_persons_in_a_frame": max(counts),
            },
            "performance": {
                "total_seconds": round(total, 3),
                "frames_per_second": round(len(results) / total, 2),
                "inference_ms_per_frame": round(inference * 1000 / len(results), 2),
                "peak_gpu_memory_mb": (torch.cuda.max_memory_reserved() // 1024**2
                                       if self.info.type == "cuda" else None),
            },
            "frames": results,
        }


def main(argv=None) -> int:
    env = os.environ.get
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("video", type=Path)
    parser.add_argument("--model", default=env("AI_MODEL") or "yolox_tiny", choices=list(MODELS))
    parser.add_argument("--device", default=env("AI_DEVICE") or "auto", choices=["auto", "cuda", "cpu"])
    parser.add_argument("--sample-fps", type=float, default=float(env("AI_SAMPLE_FPS") or 2))
    parser.add_argument("--confidence", type=float, default=float(env("AI_CONFIDENCE") or 0.35))
    parser.add_argument("--batch-size", type=int, default=int(env("AI_BATCH_SIZE") or 4))
    parser.add_argument("--output", type=Path, help="write every frame's boxes to this JSON file")
    args = parser.parse_args(argv)
    try:
        detector = Detector(args.model, args.device)
        result = detector.run(args.video, args.sample_fps, args.confidence, args.batch_size)
    except (ValueError, RuntimeError, OSError) as error:
        print(f"FAILED: {error}", file=sys.stderr)
        return 1
    if args.output:
        args.output.write_text(json.dumps(result))
    print(json.dumps({k: v for k, v in result.items() if k != "frames"}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
