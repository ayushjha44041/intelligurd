"""Sample frames from an untrusted video with FFmpeg, one at a time."""

import json
import subprocess
import tempfile
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path

import numpy as np

from app.media_format import EXTENSIONS, sniff


class InvalidVideo(ValueError):
    """Message is safe to show to users."""


@dataclass(frozen=True)
class VideoInfo:
    width: int  # as displayed, after any rotation in the file
    height: int
    fps: float
    duration: float


def _input(path: Path) -> list[str]:
    """Force the demuxer and allow only local files, so a file cannot act as a playlist."""
    try:
        with path.open("rb") as handle:
            demuxer = sniff(handle.read(12))
    except FileNotFoundError:
        raise InvalidVideo("Video file not found")
    if demuxer is None or demuxer != EXTENSIONS.get(path.suffix.lower()):
        raise InvalidVideo("Not a supported video: use a real MP4, MOV or AVI file")
    return ["-protocol_whitelist", "file", "-f", demuxer, "-i", str(path)]


def probe(path: Path) -> VideoInfo:
    done = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
         "stream=width,height,avg_frame_rate,duration:stream_side_data=rotation:format=duration",
         "-of", "json", *_input(path)],
        capture_output=True,
        timeout=60,
    )
    if done.returncode != 0:
        raise InvalidVideo("The file is corrupted or not a readable video")
    try:
        info = json.loads(done.stdout)
        stream = info["streams"][0]
        width, height = int(stream["width"]), int(stream["height"])
        fps = float(Fraction(stream["avg_frame_rate"]))
        duration = float(stream.get("duration") or info["format"]["duration"])
        rotation = next((s["rotation"] for s in stream.get("side_data_list", []) if "rotation" in s), 0)
    except (KeyError, IndexError, ValueError, ZeroDivisionError):
        raise InvalidVideo("The file has no readable video stream")
    if not (width > 0 and height > 0 and fps > 0 and duration > 0 and width * height <= 4096 * 2304):
        raise InvalidVideo("Resolution, duration or frame rate is outside the supported range")
    if abs(int(rotation)) % 180 == 90:
        width, height = height, width
    return VideoInfo(width, height, fps, duration)


def frames(path: Path, size: tuple[int, int], sample_fps: float):
    """Yield (timestamp_seconds, BGR array of `size` = (width, height)).

    Raises InvalidVideo at the end if decoding reported any error, so that a damaged file is
    never treated as fully analysed."""
    width, height = size
    command = [
        "ffmpeg", "-nostdin", "-v", "error", "-threads", "2", *_input(path), "-map", "0:v:0",
        "-vf", f"fps={sample_fps},scale={width}:{height}", "-f", "rawvideo", "-pix_fmt", "bgr24", "-",
    ]
    with tempfile.TemporaryFile() as errors:
        process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=errors)
        count = 0
        try:
            while len(data := process.stdout.read(width * height * 3)) == width * height * 3:
                yield count / sample_fps, np.frombuffer(data, np.uint8).reshape(height, width, 3)
                count += 1
            failed = process.wait(timeout=60) != 0 or errors.tell() > 0 or bool(data)
        finally:
            process.kill()
            process.wait()
            process.stdout.close()
    if failed:
        raise InvalidVideo("The video is damaged: not every frame could be decoded")
    if count == 0:
        raise InvalidVideo("No frames could be decoded from the video")
