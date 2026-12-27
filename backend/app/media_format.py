"""Video container detection, shared by the file checks and the AI worker (stdlib only)."""

EXTENSIONS = {".mp4": "mov", ".mov": "mov", ".avi": "avi"}


def sniff(header: bytes) -> str | None:
    """Container family from the first bytes, or None."""
    if header[:4] == b"RIFF" and header[8:12] == b"AVI ":
        return "avi"
    if header[4:8] in (b"ftyp", b"moov", b"mdat", b"wide", b"free", b"skip"):
        return "mov"
    return None
