"""Validation of untrusted video files with FFprobe / FFmpeg.

The demuxer is forced from the file signature and only the file protocol is allowed, so a
crafted upload cannot be read as a playlist that opens other files or network addresses."""

import json
import subprocess
import tempfile
from fractions import Fraction
from pathlib import Path

from app.core.config import get_settings
from app.media_format import EXTENSIONS, sniff
MAX_PIXELS = 4096 * 2304
MAX_SECONDS = 6 * 3600


class InvalidMedia(ValueError):
    """Message is safe to show to users."""


def video_path(stored_name: str) -> Path:
    return get_settings().storage_dir / "videos" / stored_name


def _input(path: Path) -> list[str]:
    with path.open("rb") as handle:
        demuxer = sniff(handle.read(12))
    if demuxer is None or demuxer != EXTENSIONS.get(path.suffix):
        raise InvalidMedia("File content does not match its extension")
    return ["-protocol_whitelist", "file", "-f", demuxer, "-i", str(path)]


def probe(path: Path) -> dict:
    source = _input(path)
    done = subprocess.run(
        [
            "ffprobe", "-v", "error",
            "-show_entries", "stream=codec_type,codec_name,width,height,avg_frame_rate,duration",
            "-show_entries", "format=duration", "-of", "json", *source,
        ],
        capture_output=True,
        timeout=60,
    )
    if done.returncode != 0:
        raise InvalidMedia("The file is corrupted or not a readable video")
    info = json.loads(done.stdout)
    stream = next((s for s in info.get("streams", []) if s.get("codec_type") == "video"), None)
    if stream is None:
        raise InvalidMedia("The file has no video stream")
    try:
        width, height = int(stream["width"]), int(stream["height"])
        duration = float(stream.get("duration") or info["format"]["duration"])
        fps = float(Fraction(stream["avg_frame_rate"]))
        codec = str(stream["codec_name"])[:32]
    except (KeyError, ValueError, ZeroDivisionError):
        raise InvalidMedia("Video metadata is incomplete or damaged")
    if not (0 < width * height <= MAX_PIXELS and 0 < duration <= MAX_SECONDS and fps > 0):
        raise InvalidMedia("Resolution, duration or frame rate is outside the supported range")

    first_frame = subprocess.run(
        ["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-threads", "2", *source,
         "-map", "0:v:0", "-frames:v", "1", "-f", "null", "-"],
        capture_output=True,
        timeout=60,
    )
    if first_frame.returncode != 0:
        raise InvalidMedia("No frame could be decoded from the video")
    return {
        "duration_seconds": round(duration, 3),
        "fps": round(fps, 3),
        "width": width,
        "height": height,
        "codec": codec,
    }


def check_integrity(path: Path) -> dict:
    """Decode every video frame, streaming, without keeping frames in memory."""
    source = _input(path)
    with tempfile.TemporaryFile() as progress, tempfile.TemporaryFile() as errors:
        done = subprocess.run(
            ["ffmpeg", "-nostdin", "-v", "error", "-threads", "2", *source,
             "-map", "0:v:0", "-progress", "pipe:1", "-nostats", "-f", "null", "-"],
            stdout=progress,
            stderr=errors,
            timeout=1800,
        )
        progress.seek(0)
        counts = [line[6:] for line in progress.read().splitlines() if line.startswith(b"frame=")]
        had_errors = errors.tell() > 0
    frames = int(counts[-1]) if counts else 0
    if frames == 0:
        raise InvalidMedia("No frames could be decoded")
    return {"frames_decoded": frames, "intact": done.returncode == 0 and not had_errors}
