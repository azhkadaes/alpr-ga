"""Snapshots no longer expire; retention cleanup is outside the thesis."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.mysql import DATETIME

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None


def upgrade():
    op.drop_index("ix_snapshots_expires_at", table_name="snapshots")
    op.drop_column("snapshots", "expires_at")
    op.drop_column("snapshots", "expired")


def downgrade():
    op.add_column("snapshots", sa.Column("expired", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column("snapshots", sa.Column("expires_at", DATETIME(fsp=6), nullable=True))
    op.execute("UPDATE snapshots SET expires_at = created_at + INTERVAL 365 DAY")
    op.alter_column("snapshots", "expires_at", existing_type=DATETIME(fsp=6), nullable=False)
    op.create_index("ix_snapshots_expires_at", "snapshots", ["expires_at"])
