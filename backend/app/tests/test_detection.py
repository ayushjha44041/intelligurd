"""Skipped unless PyTorch is installed. Tests that run the real model also need its weights
(python -m app.ai.weights)."""

import shutil
import subprocess

import pytest

torch = pytest.importorskip("torch")

from app.ai import video  # noqa: E402
from app.ai.detect import Detector, main, person_boxes  # noqa: E402
from app.ai.weights import weights_dir  # noqa: E402

pytestmark = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="FFmpeg is not installed")
needs_weights = pytest.mark.skipif(
    not (weights_dir() / "yolox_tiny.pth").is_file(), reason="model weights not downloaded"
)


def clip(path, source="testsrc=size=640x360:rate=10", seconds=2):
    subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", source, "-t", str(seconds),
         "-pix_fmt", "yuv420p", str(path)],
        check=True,
    )
    return path


def anchor(cx, cy, w, h, objectness, class_id=0, score=1.0):
    row = torch.zeros(85)
    row[:5] = torch.tensor([cx, cy, w, h, objectness])
    row[5 + class_id] = score
    return row


def test_boxes_are_scaled_filtered_and_deduplicated():
    output = torch.stack([
        anchor(100, 100, 40, 80, 0.9),
        anchor(101, 100, 40, 80, 0.8),  # same person
        anchor(200, 100, 40, 80, 0.2),  # below the threshold
        anchor(300, 100, 40, 80, 0.9, class_id=2),  # a car
    ])
    found = person_boxes(output, ratio=0.5, width=640, height=400, confidence=0.35)
    assert found == [{"label": "person", "confidence": 0.9, "box": [0.25, 0.3, 0.375, 0.7]}]


def test_frames_are_sampled_with_timestamps(tmp_path):
    items = list(video.frames(clip(tmp_path / "a.mp4"), (320, 180), 2))
    assert [t for t, _ in items] == [0, 0.5, 1.0, 1.5]
    assert items[0][1].shape == (180, 320, 3)


def test_empty_wrong_and_damaged_files_are_rejected(tmp_path):
    (tmp_path / "empty.mp4").write_bytes(b"")
    (tmp_path / "text.mp4").write_bytes(b"this is not a video at all")
    good = clip(tmp_path / "good.avi", seconds=3).read_bytes()
    (tmp_path / "noise.avi").write_bytes(good[:6000] + bytes(range(256)) * 200)
    for name in ("empty.mp4", "text.mp4", "missing.mp4", "noise.avi"):
        with pytest.raises(video.InvalidVideo):
            path = tmp_path / name
            info = video.probe(path)
            list(video.frames(path, (info.width, info.height), 2))


@needs_weights
def test_no_person_video_completes_with_zero(tmp_path):
    detector = Detector(device="cpu")
    seen = []
    result = detector.run(clip(tmp_path / "a.mp4", "color=c=gray:size=640x360:rate=10"),
                          progress=seen.append)
    assert result["device"] == "cpu"
    assert result["summary"] == {
        "frames_analysed": 4, "frames_with_persons": 0, "max_persons_in_a_frame": 0
    }
    assert seen and seen == sorted(seen)


@needs_weights
def test_command_fails_cleanly(tmp_path, capsys):
    (tmp_path / "bad.mp4").write_bytes(b"nope")
    assert main([str(tmp_path / "bad.mp4"), "--device", "cpu"]) == 1
    assert "FAILED" in capsys.readouterr().err


@pytest.mark.skipif(not torch.cuda.is_available(), reason="no CUDA GPU")
@needs_weights
def test_gpu_inference(tmp_path):
    result = Detector(device="cuda").run(clip(tmp_path / "a.mp4"))
    assert result["device"] == "cuda" and result["performance"]["peak_gpu_memory_mb"] > 0
