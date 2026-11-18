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
        "detections",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("device_id", sa.String(80), nullable=False),
        sa.Column("camera_id", sa.String(80), nullable=False),
        sa.Column("snapshot_id", sa.String(36), nullable=True),
        sa.Column("client_event_id", sa.String(80), nullable=False),
        sa.Column("started_at", DATETIME(fsp=6), nullable=False),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("recognition_context", sa.JSON(), nullable=True),
        sa.ForeignKeyConstraint(["device_id"], ["devices.id"]),
        sa.ForeignKeyConstraint(["camera_id"], ["cameras.id"]),
        sa.ForeignKeyConstraint(["snapshot_id"], ["snapshots.id"], name="fk_detections_snapshot_id_snapshots"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("device_id", "client_event_id"),
        sa.UniqueConstraint("snapshot_id", name="uq_detections_snapshot_id"),
    )
    op.create_index("ix_detections_camera_id", "detections", ["camera_id"])
    op.create_index("ix_detections_started_at", "detections", ["started_at"])
    op.create_table(
        "inference_events",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("detection_id", sa.Integer(), nullable=False),
        sa.Column("payload_hash", sa.String(64), nullable=False),
        sa.Column("plate", sa.String(15), nullable=False),
        sa.Column("plate_key", sa.String(15), nullable=False),
        sa.Column("raw_ocr_text", sa.String(64), nullable=True),
        sa.Column("confidence_ocr", sa.Double(), nullable=False),
        sa.Column("confidence_detection", sa.Double(), nullable=False),
        sa.Column("detection_threshold", sa.Double(), nullable=True),
        sa.Column("timestamp", DATETIME(fsp=6), nullable=False),
        sa.Column("received_at", DATETIME(fsp=6), nullable=False),
        sa.Column("response_ms", sa.Integer(), nullable=False),
        sa.Column("model_version", sa.String(100), nullable=False),
        sa.Column("threshold", sa.Double(), nullable=False),
        sa.ForeignKeyConstraint(["detection_id"], ["detections.id"], name="fk_inference_events_detection_id_detections"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("detection_id", name="uq_inference_events_detection_id"),
    )
    op.create_index("ix_inference_events_plate", "inference_events", ["plate"])
    op.create_index("ix_inference_events_plate_key", "inference_events", ["plate_key"])
    op.create_index("ix_inference_events_timestamp", "inference_events", ["timestamp"])
    op.create_table(
        "inference_failures",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("detection_id", sa.Integer(), nullable=False),
        sa.Column("failure_type", sa.String(40), nullable=False),
        sa.Column("detection_status", sa.String(40), nullable=False),
        sa.Column("ocr_status", sa.String(40), nullable=False),
        sa.Column("response_ms", sa.Integer(), nullable=False),
        sa.Column("timestamp", DATETIME(fsp=6), nullable=False),
        sa.Column("manual_verification_required", sa.Boolean(), nullable=False),
        sa.Column("payload_hash", sa.String(64), nullable=False),
        sa.ForeignKeyConstraint(["detection_id"], ["detections.id"], name="fk_inference_failures_detection_id_detections"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("detection_id", name="uq_inference_failures_detection_id"),
    )
    op.create_index("ix_inference_failures_timestamp", "inference_failures", ["timestamp"])
    op.create_table(
        "access_logs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("inference_id", sa.Integer(), nullable=False),
        sa.Column("whitelist_verified", sa.Boolean(), nullable=False),
        sa.Column("owner_name", sa.String(80), nullable=True),
        sa.Column("decision", sa.String(20), nullable=False),
        sa.Column("reason", sa.String(40), nullable=False),
        sa.Column("created_at", DATETIME(fsp=6), nullable=False),
        sa.Column("displayed_at", DATETIME(fsp=6), nullable=True),
        sa.ForeignKeyConstraint(["inference_id"], ["inference_events.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("inference_id"),
    )
    op.create_index("ix_access_logs_created_at", "access_logs", ["created_at"])
    op.create_index("ix_access_logs_decision", "access_logs", ["decision"])
    op.create_table(
        "gate_commands",
        sa.Column("id", sa.String(36), nullable=False),
        sa.Column("inference_id", sa.Integer(), nullable=False),
        sa.Column("gate_id", sa.String(80), nullable=False),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("expires_at", DATETIME(fsp=6), nullable=False),
        sa.Column("issued_at", DATETIME(fsp=6), nullable=False),
        sa.Column("delivered_at", DATETIME(fsp=6), nullable=True),
        sa.Column("acknowledged_at", DATETIME(fsp=6), nullable=True),
        sa.Column("executed_at", DATETIME(fsp=6), nullable=True),
        sa.Column("controller_id", sa.String(80), nullable=True),
        sa.Column("controller_response", sa.String(255), nullable=True),
        sa.ForeignKeyConstraint(["inference_id"], ["inference_events.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("inference_id"),
    )
    op.create_index("ix_gate_commands_expires_at", "gate_commands", ["expires_at"])
    op.create_index("ix_gate_commands_gate_id", "gate_commands", ["gate_id"])


def downgrade():
    # Drop whole tables, children first: MySQL refuses to drop an index on its
    # own while a foreign key still depends on it.
    for table in ("gate_commands", "access_logs", "inference_failures", "inference_events",
                  "detections", "sessions", "devices", "whitelist_entries", "users",
                  "snapshots", "cameras"):
        op.drop_table(table)
