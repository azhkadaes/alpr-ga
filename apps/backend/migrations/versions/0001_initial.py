"""Initial schema, matching app/db/models.py.

Written out table by table rather than built from the models, so this revision
stays fixed when the models change. Until the integration branch is merged,
schema changes amend this revision instead of adding new ones.
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.mysql import DATETIME

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "cameras",
        sa.Column("id", sa.String(80), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("source_ref", sa.String(120), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("config", sa.JSON(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "snapshots",
        sa.Column("id", sa.String(36), nullable=False),
        sa.Column("filename", sa.String(80), nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("created_at", DATETIME(fsp=6), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("username", sa.String(80), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("role", sa.String(30), server_default="security_officer", nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("created_at", DATETIME(fsp=6), nullable=False),
        sa.Column("updated_at", DATETIME(fsp=6), nullable=False),
        sa.CheckConstraint("role IN ('admin', 'security_officer')", name="ck_users_role"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("username"),
    )
    op.create_table(
        "whitelist_entries",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("nomor_pelat", sa.String(15), nullable=False),
        sa.Column("plate_key", sa.String(15), nullable=False),
        sa.Column("nama_pemilik", sa.String(80), nullable=False),
        sa.Column("status", sa.Boolean(), nullable=False),
        sa.Column("catatan", sa.String(140), nullable=True),
        sa.Column("deleted_at", DATETIME(fsp=6), nullable=True),
        sa.Column("created_at", DATETIME(fsp=6), nullable=False),
        sa.Column("updated_at", DATETIME(fsp=6), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("nomor_pelat"),
        sa.UniqueConstraint("plate_key"),
    )
    op.create_table(
        "devices",
        sa.Column("id", sa.String(80), nullable=False),
        sa.Column("camera_id", sa.String(80), nullable=False),
        sa.Column("gate_id", sa.String(80), nullable=False),
        sa.Column("kind", sa.String(30), nullable=False),
        sa.Column("key_hash", sa.String(64), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("last_heartbeat", DATETIME(fsp=6), nullable=True),
        sa.Column("metadata_json", sa.JSON(), nullable=False),
        sa.ForeignKeyConstraint(["camera_id"], ["cameras.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("key_hash"),
    )
    op.create_index("ix_devices_camera_id", "devices", ["camera_id"])
    op.create_table(
        "sessions",
        sa.Column("token_hash", sa.String(64), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("expires_at", DATETIME(fsp=6), nullable=False),
        sa.Column("revoked_at", DATETIME(fsp=6), nullable=True),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("token_hash"),
    )
    op.create_index("ix_sessions_expires_at", "sessions", ["expires_at"])
    op.create_index("ix_sessions_user_id", "sessions", ["user_id"])
    op.create_table(
        "passages",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("device_id", sa.String(80), nullable=False),
        sa.Column("camera_id", sa.String(80), nullable=False),
        sa.Column("client_passage_id", sa.String(80), nullable=False),
        sa.Column("crossed_at", DATETIME(fsp=6), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("snapshot_id", sa.String(36), nullable=True),
        sa.Column("plate", sa.String(15), nullable=True),
        sa.Column("plate_key", sa.String(15), nullable=True),
        sa.Column("raw_ocr_text", sa.String(64), nullable=True),
        sa.Column("confidence_ocr", sa.Double(), nullable=True),
        sa.Column("confidence_detection", sa.Double(), nullable=True),
        sa.Column("model_version", sa.String(100), nullable=True),
        sa.Column("confidence_threshold", sa.Double(), nullable=True),
        sa.Column("decision", sa.String(20), nullable=True),
        sa.Column("reason", sa.String(40), nullable=True),
        sa.Column("owner_name", sa.String(80), nullable=True),
        sa.Column("failure_type", sa.String(40), nullable=True),
        sa.Column("recognition_context", sa.JSON(), nullable=True),
        sa.Column("received_at", DATETIME(fsp=6), nullable=False),
        sa.Column("decided_at", DATETIME(fsp=6), nullable=True),
        sa.Column("displayed_at", DATETIME(fsp=6), nullable=True),
        sa.CheckConstraint("status IN ('processing', 'decided', 'failed', 'expired')", name="ck_passages_status"),
        sa.ForeignKeyConstraint(["device_id"], ["devices.id"]),
        sa.ForeignKeyConstraint(["camera_id"], ["cameras.id"]),
        sa.ForeignKeyConstraint(["snapshot_id"], ["snapshots.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("device_id", "client_passage_id"),
        sa.UniqueConstraint("snapshot_id", name="uq_passages_snapshot_id"),
    )
    op.create_index("ix_passages_camera_id", "passages", ["camera_id"])
    op.create_index("ix_passages_crossed_at", "passages", ["crossed_at"])
    op.create_index("ix_passages_plate", "passages", ["plate"])
    op.create_index("ix_passages_plate_key", "passages", ["plate_key"])
    op.create_index("ix_passages_decision", "passages", ["decision"])
    op.create_table(
        "gate_commands",
        sa.Column("id", sa.String(36), nullable=False),
        sa.Column("passage_id", sa.Integer(), nullable=False),
        sa.Column("gate_id", sa.String(80), nullable=False),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("expires_at", DATETIME(fsp=6), nullable=False),
        sa.Column("issued_at", DATETIME(fsp=6), nullable=False),
        sa.Column("delivered_at", DATETIME(fsp=6), nullable=True),
        sa.Column("acknowledged_at", DATETIME(fsp=6), nullable=True),
        sa.Column("executed_at", DATETIME(fsp=6), nullable=True),
        sa.Column("controller_id", sa.String(80), nullable=True),
        sa.Column("controller_response", sa.String(255), nullable=True),
        sa.ForeignKeyConstraint(["passage_id"], ["passages.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("passage_id"),
    )
    op.create_index("ix_gate_commands_expires_at", "gate_commands", ["expires_at"])
    op.create_index("ix_gate_commands_gate_id", "gate_commands", ["gate_id"])


def downgrade():
    # Drop whole tables, children first: MySQL refuses to drop an index on its
    # own while a foreign key still depends on it.
    for table in ("gate_commands", "passages", "sessions", "devices", "whitelist_entries", "users",
                  "snapshots", "cameras"):
        op.drop_table(table)
