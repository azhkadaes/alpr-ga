"""Remove MVP-deferred audit and durable stream event tables."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.mysql import DATETIME

revision = "0005"
down_revision = "0004"


def upgrade():
    op.drop_table("stream_events")
    op.drop_table("audit_events")


def downgrade():
    op.create_table(
        "audit_events",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column("actor", sa.String(length=100), nullable=False),
        sa.Column("action", sa.String(length=80), nullable=False),
        sa.Column("entity", sa.String(length=100), nullable=False),
        sa.Column("timestamp", DATETIME(fsp=6), nullable=False),
        sa.Column("details", sa.JSON(), nullable=False),
    )
    op.create_index("ix_audit_events_action", "audit_events", ["action"])
    op.create_index("ix_audit_events_timestamp", "audit_events", ["timestamp"])

    op.create_table(
        "stream_events",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column("kind", sa.String(length=40), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("timestamp", DATETIME(fsp=6), nullable=False),
    )
    op.create_index("ix_stream_events_timestamp", "stream_events", ["timestamp"])
