"""Tests run against real PostgreSQL. TEST_DATABASE_URL must name a disposable
database ending in _test, because the schema is dropped and recreated."""

import os
from pathlib import Path

import pytest

url = os.environ.get("TEST_DATABASE_URL", "")
if not url.rsplit("/", 1)[-1].endswith("_test"):
    raise RuntimeError("Set TEST_DATABASE_URL to a database whose name ends in _test")
os.environ.update(
    DATABASE_URL=url,
    SECRET_KEY="test-only-secret-key-0123456789abcdef",
    ENVIRONMENT="test",
    COOKIE_SECURE="false",
    REDIS_URL="",
)

from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import select, text  # noqa: E402

from app.core import rate_limit  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.database.session import get_engine, get_sessionmaker  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Role, User  # noqa: E402

PASSWORD = "correct-horse-battery"


@pytest.fixture(scope="session", autouse=True)
def schema():
    config = Config(str(Path(__file__).parents[2] / "alembic.ini"))
    command.downgrade(config, "base")
    command.upgrade(config, "head")


@pytest.fixture(autouse=True)
def clean():
    rate_limit.reset_memory()
    with get_engine().begin() as connection:
        connection.execute(
            text(
                "TRUNCATE users, invitations, refresh_sessions, video_sources, "
                "uploaded_videos, analysis_jobs, "
                "password_reset_tokens, audit_logs CASCADE"
            )
        )


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def make_user():
    def make(role="administrator", email=None):
        email = email or f"{role}@example.com"
        with get_sessionmaker()() as db:
            db.add(
                User(
                    email=email,
                    full_name="Test User",
                    password_hash=hash_password(PASSWORD),
                    role=db.scalar(select(Role).where(Role.name == role)),
                )
            )
            db.commit()
        return email

    return make


@pytest.fixture
def login(client, make_user):
    def do(role="administrator"):
        email = make_user(role)
        response = client.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD})
        assert response.status_code == 200
        return {"Authorization": f"Bearer {response.json()['access_token']}"}

    return do
