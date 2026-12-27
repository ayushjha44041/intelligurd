#!/usr/bin/env python3
"""Check an IntelliGuard AI installation. Standard library only; never prints secrets.

    python3 scripts/verify.py env     # before starting: .env and port 8080
    python3 scripts/verify.py live    # after starting: services and Phase 1 and 2 features

"live" signs in as your administrator (ADMIN_EMAIL / ADMIN_PASSWORD, or it asks). It
creates temporary records and removes them, except one disabled test account and the
audit log entries.
"""

import argparse
import base64
import getpass
import http.cookiejar
import json
import os
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
failures = 0


def report(ok, name, hint=""):
    global failures
    failures += not ok
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + ("" if ok or not hint else f"  -> {hint}"))
    return ok


def check_env():
    path = ROOT / ".env"
    if not report(path.exists(), ".env exists", "cp .env.example .env"):
        return
    values = {}
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            key, value = line.split("=", 1)
            values[key.strip()] = value.strip().strip("\"'")

    password = values.get("POSTGRES_PASSWORD", "")
    report(bool(password), "POSTGRES_PASSWORD is set")
    report(password.isalnum(), "POSTGRES_PASSWORD is safe inside a URL", "use letters and digits only")
    report(len(values.get("SECRET_KEY", "")) >= 32, "SECRET_KEY has 32+ characters")
    try:
        key_ok = len(base64.urlsafe_b64decode(values.get("SOURCE_ENCRYPTION_KEY", ""))) == 32
    except ValueError:
        key_ok = False
    report(key_ok, "SOURCE_ENCRYPTION_KEY is a valid key", "see .env.example for the command")
    report(values.get("COOKIE_SECURE") == "false", "COOKIE_SECURE=false for http://localhost")
    report(
        values.get("FRONTEND_URL", "http://localhost:8080") == "http://localhost:8080",
        "FRONTEND_URL=http://localhost:8080",
        "invitation links would point elsewhere",
    )
    with socket.socket() as sock:
        sock.settimeout(1)
        busy = sock.connect_ex(("127.0.0.1", 8080)) == 0
    report(not busy, "port 8080 is free", "in use (fine if this stack is already running)")


def compose(*args):
    return subprocess.run(
        ["docker", "compose", *args], cwd=ROOT, capture_output=True, timeout=180
    )


def check_services():
    for name, args, expected in (
        ("PostgreSQL accepts connections", ("exec", "-T", "db", "pg_isready", "-U", "intelliguard"), b"accepting"),
        ("Redis answers PING", ("exec", "-T", "redis", "redis-cli", "ping"), b"PONG"),
        ("database is at migration 0002", ("exec", "-T", "api", "alembic", "current"), b"0002"),
        (
            "Celery worker answers",
            ("exec", "-T", "worker", "celery", "-A", "app.workers.celery_app", "inspect", "ping"),
            b"celery@",  # the AI worker is "ai@...", so it cannot stand in
        ),
    ):
        done = compose(*args)
        report(expected in done.stdout, name, f"see: docker compose logs {args[2]}")


class Client:
    def __init__(self, base):
        self.base, self.token = base, ""
        self.opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({}),
            urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()),
        )

    def call(self, method, path, body=None, raw=None):
        data = raw if raw is not None else None if body is None else json.dumps(body).encode()
        request = urllib.request.Request(self.base + path, data=data, method=method)
        request.add_header("Content-Type", "application/octet-stream" if raw else "application/json")
        if self.token:
            request.add_header("Authorization", f"Bearer {self.token}")
        try:
            with self.opener.open(request, timeout=60) as response:
                status, content = response.status, response.read()
        except urllib.error.HTTPError as error:
            status, content = error.code, error.read()
        try:
            return status, json.loads(content)
        except ValueError:
            return status, content


def make_clip():
    args = ["-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=size=160x120:rate=10", "-t", "1",
            "-c:v", "mpeg4"]
    if shutil.which("ffmpeg"):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "clip.mp4"
            subprocess.run(["ffmpeg", *args, str(target)], check=True)
            return target.read_bytes()
    command = f"ffmpeg {' '.join(args)} /tmp/verify.mp4 && cat /tmp/verify.mp4 && rm /tmp/verify.mp4"
    return compose("exec", "-T", "worker", "sh", "-c", command).stdout


def wait_job(client, job_id):
    for _ in range(60):
        job = client.call("GET", f"/api/v1/analysis/{job_id}")[1]
        if job["status"] in ("completed", "failed"):
            return job
        time.sleep(1)
    return job


def check_features(base):
    admin = Client(base)
    status, health = admin.call("GET", "/api/health")
    if not report(status == 200 and health == {"status": "ok"}, "backend health endpoint"):
        return
    status, page = admin.call("GET", "/")
    report(status == 200 and b"IntelliGuard AI" in page, "frontend is served")

    email = os.environ.get("ADMIN_EMAIL") or input("Administrator email: ")
    password = os.environ.get("ADMIN_PASSWORD") or getpass.getpass("Administrator password: ")
    status, session = admin.call("POST", "/api/v1/auth/login", {"email": email, "password": password})
    if not report(status == 200, "Phase 1: administrator sign-in", f"HTTP {status}"):
        return
    admin.token = session["access_token"]

    tag = secrets.token_hex(4)
    status, invite = admin.call(
        "POST", "/api/v1/invitations", {"email": f"verify-{tag}@example.com", "role": "security_operator"}
    )
    report(status == 201, "Phase 1: invitation", f"HTTP {status}")
    other = Client(base)
    status, joined = other.call(
        "POST", "/api/v1/auth/register",
        {"token": invite["invite_url"].split("#token=")[1], "full_name": "Verify Account",
         "password": secrets.token_urlsafe(16)},
    )
    if report(status == 201, "Phase 1: registration by invitation", f"HTTP {status}"):
        other.token = joined["access_token"]
        status, _ = other.call("POST", "/api/v1/sources", {"name": "no", "source_type": "upload"})
        report(status == 403, "Phase 2: operator cannot create sources", f"HTTP {status}")
        status, _ = admin.call("PATCH", f"/api/v1/users/{joined['user']['id']}", {"is_active": False})
        report(status == 200, "Phase 2: disable user", f"HTTP {status}")
        report(other.call("GET", "/api/v1/users/me")[0] == 401, "Phase 2: disabled user is signed out")

    status, source = admin.call("POST", "/api/v1/sources", {"name": f"Verify {tag}", "source_type": "upload"})
    if report(status == 201, "Phase 2: create source", f"HTTP {status}"):
        path = f"/api/v1/sources/{source['id']}"
        report(admin.call("PATCH", path, {"is_enabled": False})[0] == 200, "Phase 2: edit source")
        report(admin.call("DELETE", path)[0] == 204, "Phase 2: delete source")

    status, upload = admin.call("POST", f"/api/v1/videos/upload?filename=verify-{tag}.mp4", raw=make_clip())
    if report(status == 201, "Phase 2: video upload", f"HTTP {status}"):
        video = f"/api/v1/videos/{upload['video']['id']}"
        job = wait_job(admin, upload["job"]["id"])
        report(job["status"] == "completed", "Phase 2: worker extracts metadata", f"job is {job['status']}")
        status, job = admin.call("POST", "/api/v1/analysis/start", {"video_id": upload["video"]["id"]})
        if status == 202:
            job = wait_job(admin, job["id"])
        report(status == 202 and job["status"] == "completed", "Phase 2: integrity check job")
        report(admin.call("DELETE", video)[0] == 204, "Phase 2: delete video")
    status, _ = admin.call("POST", "/api/v1/videos/upload?filename=bad.mp4", raw=b"not a video")
    report(status == 415, "Phase 2: invalid file is rejected", f"HTTP {status}")

    status, logs = admin.call("GET", "/api/v1/audit-logs?action=users.disabled")
    report(status == 200 and logs["total"] >= 1, "Phase 2: audit log records it")
    admin.call("POST", "/api/v1/auth/logout", {})
    report(admin.call("GET", "/api/v1/users/me")[0] == 401, "Phase 1: sign-out ends the session")


def main():
    parser = argparse.ArgumentParser(description="Check an IntelliGuard AI installation")
    parser.add_argument("mode", choices=["env", "live"])
    parser.add_argument("--url", default="http://localhost:8080")
    parser.add_argument("--no-docker", action="store_true", help="skip the container checks")
    args = parser.parse_args()
    if args.mode == "env":
        check_env()
    else:
        try:
            if not args.no_docker:
                check_services()
            check_features(args.url.rstrip("/"))
        except (OSError, subprocess.SubprocessError, KeyError, TypeError) as error:
            report(False, "check stopped early", type(error).__name__)
    print(f"\n{failures} failure(s)")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
