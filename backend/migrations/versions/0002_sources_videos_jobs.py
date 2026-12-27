"""Video sources, uploaded videos, analysis jobs and their permissions.

Revision ID: 0002
Revises: 0001
"""

import uuid

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

NEW_PERMISSIONS = ["video:upload", "video:delete", "analysis:view", "analysis:start"]

# Grants added by this revision. Some codes already exist from 0001.
GRANTS = {
    "administrator": NEW_PERMISSIONS,
    "security_operator": ["video:upload", "analysis:view", "analysis:start"],
    "supervisor": ["analysis:view", "audit:view"],
    "auditor": ["sources:view", "video:view", "analysis:view"],
}


def _id():
    return sa.Column("id", sa.Uuid, primary_key=True)


def _fk(name, target, ondelete, **kw):
    return sa.Column(name, sa.Uuid, sa.ForeignKey(target, ondelete=ondelete), **kw)


def _stamp(name):
    return sa.Column(name, sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False)


def _time(name):
    return sa.Column(name, sa.DateTime(timezone=True))


def upgrade() -> None:
    op.create_table(
        "video_sources",
        _id(),
        sa.Column("name", sa.String(120), nullable=False, unique=True),
        sa.Column("description", sa.String(1000), nullable=False),
        sa.Column("source_type", sa.String(16), nullable=False),
        sa.Column("stream_url_encrypted", sa.Text),
        sa.Column("location", sa.String(200), nullable=False),
        sa.Column("is_enabled", sa.Boolean, nullable=False),
        sa.Column("connection_status", sa.String(16), nullable=False),
        _time("last_checked_at"),
        _fk("created_by", "users.id", "SET NULL"),
        _stamp("created_at"),
        _stamp("updated_at"),
        sa.CheckConstraint("source_type IN ('rtsp', 'upload')", name="ck_source_type"),
        sa.CheckConstraint(
            "connection_status IN ('unknown', 'checking', 'online', 'unreachable')",
            name="ck_source_connection_status",
        ),
        sa.CheckConstraint(
            "(source_type = 'rtsp') = (stream_url_encrypted IS NOT NULL)",
            name="ck_source_url_matches_type",
        ),
    )
    op.create_index("ix_video_sources_created_by", "video_sources", ["created_by"])

    op.create_table(
        "uploaded_videos",
        _id(),
        _fk("source_id", "video_sources.id", "SET NULL"),
        _fk("uploaded_by", "users.id", "SET NULL"),
        sa.Column("original_filename", sa.String(255), nullable=False),
        sa.Column("stored_name", sa.String(64), nullable=False, unique=True),
        sa.Column("size_bytes", sa.BigInteger, nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("status", sa.String(24), nullable=False),
        sa.Column("rejection_reason", sa.String(300)),
        sa.Column("duration_seconds", sa.Float),
        sa.Column("fps", sa.Float),
        sa.Column("width", sa.Integer),
        sa.Column("height", sa.Integer),
        sa.Column("codec", sa.String(32)),
        _stamp("created_at"),
        _stamp("updated_at"),
        sa.CheckConstraint("size_bytes > 0", name="ck_video_size"),
        sa.CheckConstraint(
            "status IN ('pending_validation', 'ready', 'rejected')", name="ck_video_status"
        ),
    )
    for column in ("source_id", "uploaded_by", "created_at"):
        op.create_index(f"ix_uploaded_videos_{column}", "uploaded_videos", [column])

    op.create_table(
        "analysis_jobs",
        _id(),
        _fk("video_id", "uploaded_videos.id", "CASCADE", nullable=False),
        _fk("requested_by", "users.id", "SET NULL"),
        sa.Column("job_type", sa.String(32), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("attempts", sa.Integer, nullable=False),
        sa.Column("error_message", sa.String(300)),
        sa.Column("result", postgresql.JSONB),
        _stamp("created_at"),
        _stamp("updated_at"),
        _time("started_at"),
        _time("finished_at"),
        sa.CheckConstraint("job_type IN ('metadata', 'integrity_check')", name="ck_job_type"),
        sa.CheckConstraint(
            "status IN ('pending', 'processing', 'completed', 'failed')", name="ck_job_status"
        ),
    )
    for column in ("video_id", "requested_by", "status", "created_at"):
        op.create_index(f"ix_analysis_jobs_{column}", "analysis_jobs", [column])
    op.create_index(
        "uq_analysis_jobs_active",
        "analysis_jobs",
        ["video_id", "job_type"],
        unique=True,
        postgresql_where=sa.text("status IN ('pending', 'processing')"),
    )

    insert = sa.text("INSERT INTO permissions (id, code) VALUES (:id, :code)")
    for code in NEW_PERMISSIONS:
        op.execute(insert.bindparams(id=uuid.uuid4(), code=code))
    grant = sa.text(
        "INSERT INTO role_permissions (role_id, permission_id) "
        "SELECT r.id, p.id FROM roles r, permissions p WHERE r.name = :role AND p.code = :code"
    )
    for role, codes in GRANTS.items():
        for code in codes:
            op.execute(grant.bindparams(role=role, code=code))


def downgrade() -> None:
    op.drop_table("analysis_jobs")
    op.drop_table("uploaded_videos")
    op.drop_table("video_sources")
    revoke = sa.text(
        "DELETE FROM role_permissions USING roles r, permissions p "
        "WHERE role_id = r.id AND permission_id = p.id AND r.name = :role AND p.code = :code"
    )
    for role, codes in GRANTS.items():
        for code in codes:
            op.execute(revoke.bindparams(role=role, code=code))
    delete = sa.text("DELETE FROM permissions WHERE code = :code")
    for code in NEW_PERMISSIONS:
        op.execute(delete.bindparams(code=code))
