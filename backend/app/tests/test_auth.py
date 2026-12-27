from datetime import timedelta

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import select, update

from app.core.security import utcnow
from app.database.session import Base, get_engine, get_sessionmaker
from app.models import AuditLog, Invitation, User
from app.tests.conftest import PASSWORD

API = "/api/v1"


def test_migration_matches_models():
    with get_engine().connect() as connection:
        assert compare_metadata(MigrationContext.configure(connection), Base.metadata) == []


def test_password_is_hashed(make_user):
    make_user()
    with get_sessionmaker()() as db:
        assert db.scalar(select(User.password_hash)).startswith("$argon2")


def test_login_and_me(client, login):
    headers = login()
    me = client.get(f"{API}/users/me", headers=headers).json()
    assert me["role"] == "administrator"
    assert "users:manage" in me["permissions"]
    assert "password_hash" not in me


def test_bad_credentials_look_identical(client, make_user):
    email = make_user()
    wrong = client.post(f"{API}/auth/login", json={"email": email, "password": "nope"})
    unknown = client.post(f"{API}/auth/login", json={"email": "no@example.com", "password": "nope"})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()
    with get_sessionmaker()() as db:
        actions = db.scalars(select(AuditLog.action)).all()
    assert actions == ["auth.login_failed", "auth.login_failed"]


def test_login_is_rate_limited(client):
    body = {"email": "no@example.com", "password": "nope"}
    codes = [client.post(f"{API}/auth/login", json=body).status_code for _ in range(11)]
    assert codes[-1] == 429 and set(codes[:-1]) == {401}


def test_validation_errors_do_not_echo_input(client):
    response = client.post(f"{API}/auth/reset-password", json={"token": "x" * 20, "password": "s3cret"})
    assert response.status_code == 422
    assert "s3cret" not in response.text


def test_missing_and_forged_tokens_rejected(client):
    assert client.get(f"{API}/users/me").status_code == 401
    forged = {"Authorization": "Bearer a.b.c"}
    assert client.get(f"{API}/users/me", headers=forged).status_code == 401


@pytest.mark.parametrize(
    "role,can_view,can_invite",
    [
        ("administrator", True, True),
        ("auditor", True, False),
        ("supervisor", False, False),
        ("security_operator", False, False),
    ],
)
def test_role_permissions(client, login, role, can_view, can_invite):
    headers = login(role)
    assert client.get(f"{API}/users", headers=headers).status_code == (200 if can_view else 403)
    invite = client.post(
        f"{API}/invitations", headers=headers, json={"email": "new@example.com", "role": "auditor"}
    )
    assert invite.status_code == (201 if can_invite else 403)


def _invite(client, headers, role="security_operator"):
    response = client.post(
        f"{API}/invitations", headers=headers, json={"email": "New@Example.com", "role": role}
    )
    assert response.status_code == 201
    return response.json()["invite_url"].split("#token=")[1]


def test_invitation_is_single_use_and_fixes_role(client, login):
    token = _invite(client, login())
    body = {"token": token, "full_name": "New Person", "password": PASSWORD, "role": "administrator"}
    created = client.post(f"{API}/auth/register", json=body)
    assert created.status_code == 201
    assert created.json()["user"]["role"] == "security_operator"
    assert created.json()["user"]["email"] == "new@example.com"
    assert client.post(f"{API}/auth/register", json=body).status_code == 400


def test_expired_invitation_rejected(client, login):
    token = _invite(client, login())
    with get_sessionmaker()() as db:
        db.execute(update(Invitation).values(expires_at=utcnow() - timedelta(seconds=1)))
        db.commit()
    body = {"token": token, "full_name": "New Person", "password": PASSWORD}
    assert client.post(f"{API}/auth/register", json=body).status_code == 400


def test_refresh_rotates_and_reuse_ends_session(client, login):
    headers = login()
    old = client.cookies["ig_refresh"]
    assert client.post(f"{API}/auth/refresh").status_code == 200
    new = client.cookies["ig_refresh"]
    assert new != old

    client.cookies.clear()
    client.cookies.set("ig_refresh", old)
    assert client.post(f"{API}/auth/refresh").status_code == 401
    client.cookies.clear()
    client.cookies.set("ig_refresh", new)
    assert client.post(f"{API}/auth/refresh").status_code == 401
    assert client.get(f"{API}/users/me", headers=headers).status_code == 401


def test_logout_invalidates_access_token_at_once(client, login):
    headers = login()
    assert client.post(f"{API}/auth/logout").status_code == 200
    assert client.get(f"{API}/users/me", headers=headers).status_code == 401
    assert client.post(f"{API}/auth/refresh").status_code == 401


def test_password_reset_flow(client, login, monkeypatch):
    sent = []
    monkeypatch.setattr("app.api.v1.auth.send_password_reset", lambda email, url: sent.append(url))
    headers = login()
    known = client.post(f"{API}/auth/forgot-password", json={"email": "administrator@example.com"})
    unknown = client.post(f"{API}/auth/forgot-password", json={"email": "no@example.com"})
    assert known.status_code == unknown.status_code == 202
    assert known.json() == unknown.json()
    assert len(sent) == 1

    body = {"token": sent[0].split("#token=")[1], "password": "a-brand-new-password"}
    assert client.post(f"{API}/auth/reset-password", json=body).status_code == 200
    assert client.post(f"{API}/auth/reset-password", json=body).status_code == 400
    assert client.get(f"{API}/users/me", headers=headers).status_code == 401
    login_body = {"email": "administrator@example.com", "password": "a-brand-new-password"}
    assert client.post(f"{API}/auth/login", json=login_body).status_code == 200
