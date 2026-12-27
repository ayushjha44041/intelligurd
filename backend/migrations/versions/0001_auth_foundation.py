"""Authentication, RBAC and audit tables.

Revision ID: 0001
"""

import uuid

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

GRANTS = {
    "administrator": [
        "dashboard:view", "users:view", "users:manage", "sources:view", "sources:manage",
        "video:view", "alerts:view", "alerts:review", "alerts:escalate", "scenes:manage",
        "analytics:view", "audit:view",
    ],
    "security_operator": [
        "dashboard:view", "sources:view", "video:view", "alerts:view", "alerts:review",
    ],
    "supervisor": [
        "dashboard:view", "sources:view", "video:view", "alerts:view", "alerts:review",
        "alerts:escalate", "analytics:view",
    ],
    "auditor": ["dashboard:view", "users:view", "alerts:view", "analytics:view", "audit:view"],
}


def _id():
    return sa.Column("id", sa.Uuid, primary_key=True)


def _ts(name, nullable=True):
    return sa.Column(name, sa.DateTime(timezone=True), nullable=nullable)


def _created():
    return sa.Column(
        "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
    )


def _fk(name, target, ondelete, **kw):
    return sa.Column(name, sa.Uuid, sa.ForeignKey(target, ondelete=ondelete), **kw)


def upgrade() -> None:
    roles = op.create_table("roles", _id(), sa.Column("name", sa.String(32), unique=True, nullable=False))
    permissions = op.create_table(
        "permissions", _id(), sa.Column("code", sa.String(64), unique=True, nullable=False)
    )
    links = op.create_table(
        "role_permissions",
        _fk("role_id", "roles.id", "CASCADE", primary_key=True),
        _fk("permission_id", "permissions.id", "CASCADE", primary_key=True),
    )
    op.create_table(
        "users",
        _id(),
        sa.Column("email", sa.String(320), unique=True, nullable=False),
        sa.Column("full_name", sa.String(120), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        _fk("role_id", "roles.id", "RESTRICT", nullable=False),
        sa.Column("is_active", sa.Boolean, nullable=False),
        _created(),
    )
    op.create_index("ix_users_role_id", "users", ["role_id"])
    op.create_table(
        "invitations",
        _id(),
        sa.Column("email", sa.String(320), nullable=False),
        _fk("role_id", "roles.id", "CASCADE", nullable=False),
        sa.Column("token_hash", sa.String(64), unique=True, nullable=False),
        _fk("invited_by", "users.id", "SET NULL"),
        _ts("expires_at", False),
        _ts("used_at"),
        _created(),
    )
    op.create_index("ix_invitations_email", "invitations", ["email"])
    op.create_table(
        "refresh_sessions",
        _id(),
        _fk("user_id", "users.id", "CASCADE", nullable=False),
        sa.Column("family_id", sa.Uuid, nullable=False),
        sa.Column("token_hash", sa.String(64), unique=True, nullable=False),
        _ts("expires_at", False),
        _ts("rotated_at"),
        _ts("revoked_at"),
        _created(),
    )
    op.create_index("ix_refresh_sessions_user_id", "refresh_sessions", ["user_id"])
    op.create_index("ix_refresh_sessions_family_id", "refresh_sessions", ["family_id"])
    op.create_table(
        "password_reset_tokens",
        _id(),
        _fk("user_id", "users.id", "CASCADE", nullable=False),
        sa.Column("token_hash", sa.String(64), unique=True, nullable=False),
        _ts("expires_at", False),
        _ts("used_at"),
        _created(),
    )
    op.create_index("ix_password_reset_tokens_user_id", "password_reset_tokens", ["user_id"])
    op.create_table(
        "audit_logs",
        _id(),
        _fk("user_id", "users.id", "SET NULL"),
        sa.Column("action", sa.String(64), nullable=False),
        sa.Column("ip_address", sa.String(64)),
        sa.Column("details", postgresql.JSONB, nullable=False),
        _created(),
    )
    for column in ("user_id", "action", "created_at"):
        op.create_index(f"ix_audit_logs_{column}", "audit_logs", [column])

    codes = {code: uuid.uuid4() for code in GRANTS["administrator"]}
    role_ids = {name: uuid.uuid4() for name in GRANTS}
    op.bulk_insert(permissions, [{"id": i, "code": c} for c, i in codes.items()])
    op.bulk_insert(roles, [{"id": i, "name": n} for n, i in role_ids.items()])
    op.bulk_insert(
        links,
        [
            {"role_id": role_ids[role], "permission_id": codes[code]}
            for role, granted in GRANTS.items()
            for code in granted
        ],
    )


def downgrade() -> None:
    for table in (
        "audit_logs", "password_reset_tokens", "refresh_sessions", "invitations",
        "users", "role_permissions", "permissions", "roles",
    ):
        op.drop_table(table)
