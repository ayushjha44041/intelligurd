"""Sources, uploads, jobs and user administration. FFmpeg runs for real; only the
hand-off to the Celery broker is replaced."""

import subprocess
import uuid
from datetime import timedelta

import pytest
from sqlalchemy import select, update

from app.api.v1 import videos as videos_api
from app.core.config import get_settings
from app.core.security import utcnow
from app.database.session import get_sessionmaker
from app.models import AnalysisJob, AuditLog, VideoSource
from app.services import media, queue, streams
from app.tests.conftest import PASSWORD
from app.workers import tasks

API = "/api/v1"
SECRET = "s3cretpw"
RTSP = f"rtsp://viewer:{SECRET}@192.168.1.20:554/live/main?token=abc123"


@pytest.fixture(autouse=True)
def environment(tmp_path, monkeypatch):
    from cryptography.fernet import Fernet

    settings = get_settings()
    monkeypatch.setattr(settings, "storage_dir", tmp_path)
    monkeypatch.setattr(settings, "source_encryption_key", Fernet.generate_key().decode())


@pytest.fixture(autouse=True)
def queued(monkeypatch):
    sent = []
    monkeypatch.setattr(queue, "enqueue", lambda kind, i: sent.append((kind, i)) or True)
    return sent


@pytest.fixture(scope="session")
def clips(tmp_path_factory):
    """Tiny real videos generated with FFmpeg."""
    folder = tmp_path_factory.mktemp("clips")
    made = {}
    for ext, codec in (("mp4", "libx264"), ("mov", "libx264"), ("avi", "mpeg4")):
        path = folder / f"clip.{ext}"
        subprocess.run(
            ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=size=160x120:rate=10",
             "-t", "1", "-c:v", codec, "-pix_fmt", "yuv420p", str(path)],
            check=True,
        )
        made[ext] = path.read_bytes()
    return made


@pytest.fixture
def admin(login):
    return login("administrator")


def make_source(client, headers, **extra):
    body = {"name": "Lobby", "source_type": "rtsp", "stream_url": RTSP,
            "authorization_confirmed": True, **extra}
    return client.post(f"{API}/sources", headers=headers, json=body)


def upload(client, headers, data, name="clip.mp4", **params):
    return client.post(
        f"{API}/videos/upload", headers=headers, params={"filename": name, **params}, content=data
    )


def stored_files():
    folder = get_settings().storage_dir / "videos"
    return sorted(p.name for p in folder.iterdir()) if folder.exists() else []


def actions():
    with get_sessionmaker()() as db:
        return db.scalars(select(AuditLog.action)).all()


# --- Camera sources ---------------------------------------------------------


def test_create_source_hides_and_encrypts_credentials(client, admin):
    response = make_source(client, admin)
    assert response.status_code == 201
    assert response.json()["masked_url"] == "rtsp://192.168.1.20:554/•••"
    assert SECRET not in response.text and "abc123" not in response.text
    with get_sessionmaker()() as db:
        stored = db.scalar(select(VideoSource.stream_url_encrypted))
        details = str(db.scalars(select(AuditLog.details)).all())
    assert SECRET not in stored and streams.decrypt_url(stored) == RTSP
    assert SECRET not in details
    assert "sources.created" in actions()


@pytest.mark.parametrize(
    "url",
    ["http://192.168.1.2/x", "file:///etc/passwd", "rtsp://127.0.0.1/x", "rtsp://localhost/x",
     "rtsp://169.254.169.254/x", "rtsp://[::1]/x", "rtsp://host:99999/x", "rtsp://ho st/x", "rtsp://"],
)
def test_unsafe_stream_urls_rejected(client, admin, url):
    assert make_source(client, admin, stream_url=url).status_code == 422


def test_rtsp_needs_authorization_confirmation_and_errors_do_not_leak(client, admin):
    response = make_source(client, admin, authorization_confirmed=False)
    assert response.status_code == 422 and SECRET not in response.text


def test_list_update_disable_delete_source(client, admin):
    source = make_source(client, admin).json()
    assert make_source(client, admin).status_code == 409
    listing = client.get(f"{API}/sources", headers=admin, params={"search": "lob"}).json()
    assert listing["total"] == 1 and listing["items"][0]["created_by"] == "Test User"

    url = f"{API}/sources/{source['id']}"
    patched = client.patch(url, headers=admin, json={"location": "Gate 2", "is_enabled": False})
    assert patched.status_code == 200
    assert patched.json()["location"] == "Gate 2" and patched.json()["is_enabled"] is False
    assert patched.json()["updated_at"] > source["updated_at"]
    assert client.patch(url, headers=admin, json={"name": None}).status_code == 422
    assert client.post(f"{url}/check", headers=admin).status_code == 409

    assert client.delete(url, headers=admin).status_code == 204
    assert client.get(url, headers=admin).status_code == 404
    assert {"sources.updated", "sources.deleted"} <= set(actions())


@pytest.mark.parametrize("online,expected", [(True, "online"), (False, "unreachable")])
def test_connection_check_updates_status(client, admin, queued, monkeypatch, online, expected):
    source = make_source(client, admin).json()
    url = f"{API}/sources/{source['id']}"
    checking = client.post(f"{url}/check", headers=admin)
    assert checking.status_code == 202 and checking.json()["connection_status"] == "checking"
    assert queued == [("connection", source["id"])]
    monkeypatch.setattr(streams, "probe_stream", lambda _: online)
    tasks.run_connection_check(source["id"])
    checked = client.get(url, headers=admin).json()
    assert checked["connection_status"] == expected and checked["last_checked_at"]
    assert checked["updated_at"] == source["updated_at"]


# --- Upload, validation, metadata ------------------------------------------


@pytest.mark.parametrize("ext,codec", [("mp4", "h264"), ("mov", "h264"), ("avi", "mpeg4")])
def test_upload_creates_job_and_extracts_metadata(client, admin, queued, clips, ext, codec):
    response = upload(client, admin, clips[ext], f"..\\..\\evil/../cam.{ext}")
    assert response.status_code == 201
    video, job = response.json()["video"], response.json()["job"]
    assert video["original_filename"] == f"cam.{ext}"
    assert video["status"] == "pending_validation" and job["status"] == "pending"
    assert queued == [("job", job["id"])]
    assert stored_files() == [f"{uuid.UUID(video['id']).hex}.{ext}"]
    assert "stored_name" not in response.text

    tasks.run_job(job["id"])
    done = client.get(f"{API}/videos/{video['id']}", headers=admin).json()
    assert done["status"] == "ready"
    assert (done["width"], done["height"], done["fps"], done["codec"]) == (160, 120, 10.0, codec)
    assert done["duration_seconds"] == pytest.approx(1.0, abs=0.2)
    assert client.get(f"{API}/analysis/{job['id']}", headers=admin).json()["status"] == "completed"


@pytest.mark.parametrize(
    "name,data,code",
    [
        ("notes.txt", b"hello", 415),
        ("fake.mp4", b"this is not a video at all", 415),
        ("list.mp4", b"#EXTM3U\nfile:///etc/passwd\n", 415),
        ("empty.mp4", b"", 400),
    ],
)
def test_invalid_uploads_rejected_and_cleaned_up(client, admin, name, data, code):
    assert upload(client, admin, data, name).status_code == code
    assert stored_files() == []


def test_extension_must_match_content(client, admin, clips):
    assert upload(client, admin, clips["avi"], "clip.mp4").status_code == 415


@pytest.mark.parametrize("chunked", [False, True])
def test_size_limit(client, admin, monkeypatch, chunked):
    monkeypatch.setattr(get_settings(), "max_upload_mb", 1)
    data = b"\0" * (1024**2 + 1)
    body = (data[i : i + 65536] for i in range(0, len(data), 65536)) if chunked else data
    assert upload(client, admin, body).status_code == 413
    assert stored_files() == []


def test_corrupted_video_fails_without_retry(client, admin):
    corrupt = b"\x00\x00\x00\x18ftypisom" + b"\x00" * 500
    body = upload(client, admin, corrupt).json()
    tasks.run_job(body["job"]["id"])
    video = client.get(f"{API}/videos/{body['video']['id']}", headers=admin).json()
    job = client.get(f"{API}/analysis/{body['job']['id']}", headers=admin).json()
    assert video["status"] == "rejected" and video["rejection_reason"]
    assert job["status"] == "failed" and job["attempts"] == 1
    assert stored_files() == []
    start = client.post(f"{API}/analysis/start", headers=admin, json={"video_id": video["id"]})
    assert start.status_code == 409


# --- Jobs -------------------------------------------------------------------


def ready_video(client, headers, clips):
    body = upload(client, headers, clips["mp4"]).json()
    tasks.run_job(body["job"]["id"])
    return body["video"]["id"]


def test_start_job_runs_full_decode_once(client, admin, queued, clips):
    video_id = ready_video(client, admin, clips)
    start = lambda: client.post(f"{API}/analysis/start", headers=admin, json={"video_id": video_id})
    job = start()
    assert job.status_code == 202 and job.json()["job_type"] == "integrity_check"
    assert start().status_code == 409  # one active job per video and type
    tasks.run_job(job.json()["id"])
    tasks.run_job(job.json()["id"])  # duplicate delivery is ignored
    done = client.get(f"{API}/analysis/{job.json()['id']}", headers=admin).json()
    assert done["result"] == {"frames_decoded": 10, "intact": True}
    assert done["attempts"] == 1 and done["started_at"] and done["finished_at"]
    assert client.get(f"{API}/analysis", headers=admin, params={"status": "completed"}).json()["total"] == 2


def test_temporary_errors_retry_then_fail(client, admin, clips, monkeypatch):
    body = upload(client, admin, clips["mp4"]).json()

    def boom(_):
        raise OSError("disk hiccup")

    monkeypatch.setattr(media, "probe", boom)
    url = f"{API}/analysis/{body['job']['id']}"
    for _ in range(2):
        with pytest.raises(tasks.Retry):
            tasks.run_job(body["job"]["id"])
        assert client.get(url, headers=admin).json()["status"] == "pending"
    tasks.run_job(body["job"]["id"])
    failed = client.get(url, headers=admin).json()
    assert failed["status"] == "failed" and failed["attempts"] == 3
    assert "disk" not in failed["error_message"]


def test_queue_outage_is_recorded_and_recoverable(client, admin, clips, monkeypatch):
    monkeypatch.setattr(queue, "enqueue", lambda *_: False)
    body = upload(client, admin, clips["mp4"]).json()
    assert body["job"]["status"] == "failed"
    monkeypatch.setattr(queue, "enqueue", lambda *_: True)
    again = client.post(
        f"{API}/analysis/start", headers=admin, json={"video_id": body["video"]["id"]}
    )
    assert again.status_code == 202 and again.json()["job_type"] == "metadata"


def test_delete_video_refuses_busy_then_removes_file(client, admin, clips):
    body = upload(client, admin, clips["mp4"]).json()
    url = f"{API}/videos/{body['video']['id']}"
    with get_sessionmaker()() as db:
        db.execute(update(AnalysisJob).values(status="processing", started_at=utcnow()))
        db.commit()
    assert client.delete(url, headers=admin).status_code == 409
    with get_sessionmaker()() as db:
        db.execute(update(AnalysisJob).values(started_at=utcnow() - timedelta(hours=2)))
        db.commit()
    assert client.delete(url, headers=admin).status_code == 204
    assert stored_files() == []
    assert client.get(f"{API}/analysis/{body['job']['id']}", headers=admin).status_code == 404


# --- Users and permissions --------------------------------------------------


def account(client, admin, email):
    users = client.get(f"{API}/users", headers=admin).json()
    return next(u for u in users if u["email"] == email)


@pytest.mark.parametrize(
    "change,action",
    [({"is_active": False}, "users.disabled"), ({"role": "auditor"}, "users.role_changed")],
)
def test_disable_and_role_change_end_sessions(client, admin, login, change, action):
    operator = login("security_operator")
    target = account(client, admin, "security_operator@example.com")
    response = client.patch(f"{API}/users/{target['id']}", headers=admin, json=change)
    assert response.status_code == 200
    assert all(response.json()[k] == v for k, v in change.items())
    assert client.get(f"{API}/users/me", headers=operator).status_code == 401
    assert action in actions()
    signin = client.post(
        f"{API}/auth/login", json={"email": target["email"], "password": PASSWORD}
    )
    assert signin.status_code == (401 if "is_active" in change else 200)


def test_admin_cannot_change_self_and_others_cannot_change_users(client, admin, login):
    me = account(client, admin, "administrator@example.com")
    url = f"{API}/users/{me['id']}"
    assert client.patch(url, headers=admin, json={"is_active": False}).status_code == 409
    for role in ("security_operator", "supervisor", "auditor"):
        assert client.patch(url, headers=login(role), json={"role": "auditor"}).status_code == 403


ALLOWED = {
    #                    create  upload start  list-sources  delete-video  audit
    "administrator":     (201,   201,   202,   200,          204,          200),
    "security_operator": (403,   201,   202,   200,          403,          403),
    "supervisor":        (403,   403,   403,   200,          403,          200),
    "auditor":           (403,   403,   403,   200,          403,          200),
}


@pytest.mark.parametrize("role", ALLOWED)
def test_role_permissions(client, login, clips, role):
    admin = login("administrator")
    video_id = ready_video(client, admin, clips)
    headers = admin if role == "administrator" else login(role)
    got = (
        make_source(client, headers).status_code,
        upload(client, headers, clips["mp4"]).status_code,
        client.post(f"{API}/analysis/start", headers=headers, json={"video_id": video_id}).status_code,
        client.get(f"{API}/sources", headers=headers).status_code,
        client.delete(f"{API}/videos/{video_id}", headers=headers).status_code,
        client.get(f"{API}/audit-logs", headers=headers).status_code,
    )
    assert got == ALLOWED[role]
    for path in ("videos", "analysis"):
        assert client.get(f"{API}/{path}", headers=headers).status_code == 200


def test_operator_cannot_see_disabled_sources_or_their_videos(client, admin, login, clips):
    source = make_source(client, admin).json()
    video = upload(client, admin, clips["mp4"], source_id=source["id"]).json()["video"]
    operator = login("security_operator")
    assert client.get(f"{API}/sources", headers=operator).json()["items"][0]["masked_url"] is None
    client.patch(f"{API}/sources/{source['id']}", headers=admin, json={"is_enabled": False})
    assert client.get(f"{API}/sources/{source['id']}", headers=operator).status_code == 404
    assert client.get(f"{API}/videos/{video['id']}", headers=operator).status_code == 404
    assert client.get(f"{API}/analysis", headers=operator).json()["total"] == 0
    assert upload(client, operator, clips["mp4"], source_id=source["id"]).status_code == 404


def test_anonymous_requests_are_refused(client):
    for path in ("sources", "videos", "analysis", "audit-logs"):
        assert client.get(f"{API}/{path}").status_code == 401
    assert upload(client, {}, b"x").status_code == 401
    assert stored_files() == []


def test_disabling_during_a_check_does_not_leave_it_stuck(client, admin, queued):
    body = {"name": "Gate", "source_type": "rtsp", "stream_url": "rtsp://192.168.1.20/live",
            "authorization_confirmed": True}
    source_id = client.post("/api/v1/sources", json=body, headers=admin).json()["id"]
    path = f"/api/v1/sources/{source_id}"
    assert client.post(f"{path}/check", headers=admin).json()["connection_status"] == "checking"
    client.patch(path, json={"is_enabled": False}, headers=admin)
    tasks.run_connection_check(source_id)
    assert client.get(path, headers=admin).json()["connection_status"] == "unknown"


def test_source_deleted_during_upload_is_a_clean_conflict(client, admin, clips, monkeypatch):
    source = client.post(
        "/api/v1/sources", json={"name": "Temp", "source_type": "upload"}, headers=admin
    ).json()
    original = videos_api._receive

    async def delete_then_receive(*args):
        with get_sessionmaker()() as db:
            db.delete(db.get(VideoSource, uuid.UUID(source["id"])))
            db.commit()
        return await original(*args)

    monkeypatch.setattr(videos_api, "_receive", delete_then_receive)
    response = client.post(
        f"/api/v1/videos/upload?filename=a.mp4&source_id={source['id']}",
        content=clips["mp4"], headers=admin,
    )
    assert response.status_code == 409
    assert stored_files() == []
