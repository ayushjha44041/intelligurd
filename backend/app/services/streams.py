"""RTSP URL validation, encryption and connection checks.

Stream URLs may carry passwords: never log them or the output of tools given them."""

import ipaddress
import json
import socket
import subprocess
from urllib.parse import urlsplit, urlunsplit

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import get_settings


class StreamError(ValueError):
    """Message is safe to show to users."""


def _cipher() -> Fernet:
    try:
        return Fernet(get_settings().source_encryption_key)
    except ValueError:
        raise StreamError("SOURCE_ENCRYPTION_KEY is missing or invalid on the server")


def encrypt_url(url: str) -> str:
    return _cipher().encrypt(url.encode()).decode()


def decrypt_url(value: str) -> str:
    try:
        return _cipher().decrypt(value.encode()).decode()
    except InvalidToken:
        raise StreamError("The stored stream URL cannot be decrypted with the current key")


def _forbidden(address: str) -> bool:
    """Private LAN addresses are normal for cameras; these never are."""
    ip = ipaddress.ip_address(address.split("%")[0])
    ip = getattr(ip, "ipv4_mapped", None) or ip
    if ip.is_loopback:
        return not get_settings().allow_loopback_streams
    return ip.is_link_local or ip.is_multicast or ip.is_unspecified or ip.is_reserved


def validate_url(url: str) -> str:
    if len(url) > 2000 or any(c.isspace() or not c.isprintable() for c in url) or "\\" in url:
        raise StreamError("Stream URL contains characters that are not allowed")
    try:
        parts = urlsplit(url)
        host, _ = parts.hostname, parts.port
    except ValueError:
        raise StreamError("Stream URL is malformed")
    if parts.scheme not in ("rtsp", "rtsps") or not host:
        raise StreamError("Stream URL must look like rtsp://host[:port]/path")
    try:
        forbidden = _forbidden(host)
    except ValueError:
        forbidden = host.lower() == "localhost" and not get_settings().allow_loopback_streams
    if forbidden:
        raise StreamError("That stream address is not allowed")
    return url


def mask_url(url: str) -> str:
    """Scheme, host and port only. Paths and queries can hold tokens too."""
    parts = urlsplit(url)
    host = f"[{parts.hostname}]" if ":" in parts.hostname else parts.hostname
    port = f":{parts.port}" if parts.port else ""
    return f"{parts.scheme}://{host}{port}/•••"


def _pin_address(url: str) -> str:
    """Resolve the host, refuse forbidden targets and, for plain RTSP, connect to the
    address that was checked so DNS cannot change in between."""
    parts = urlsplit(url)
    try:
        found = socket.getaddrinfo(parts.hostname, parts.port or 554, type=socket.SOCK_STREAM)
    except OSError:
        raise StreamError("Host name could not be resolved")
    addresses = [item[4][0] for item in found]
    if any(_forbidden(a) for a in addresses):
        raise StreamError("That stream address is not allowed")
    if parts.scheme != "rtsp":
        return url
    host = f"[{addresses[0]}]" if ":" in addresses[0] else addresses[0]
    netloc = parts.netloc.rpartition("@")
    port = f":{parts.port}" if parts.port else ""
    return urlunsplit(parts._replace(netloc=f"{netloc[0]}{netloc[1]}{host}{port}"))


def probe_stream(url: str) -> bool:
    """True when a video stream can be opened. FFprobe output is deliberately discarded."""
    try:
        target = _pin_address(url)
        done = subprocess.run(
            [
                "ffprobe", "-v", "quiet", "-protocol_whitelist", "rtsp,rtp,udp,tcp,tls,crypto",
                "-rtsp_transport", "tcp", "-timeout", "8000000",
                "-show_entries", "stream=codec_type", "-of", "json", target,
            ],
            capture_output=True,
            timeout=15,
        )
        streams = json.loads(done.stdout or b"{}").get("streams", [])
    except (StreamError, subprocess.TimeoutExpired, json.JSONDecodeError):
        return False
    return done.returncode == 0 and any(s.get("codec_type") == "video" for s in streams)
