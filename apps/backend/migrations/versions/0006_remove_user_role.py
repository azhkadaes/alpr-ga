"""Remove role distinctions while the MVP has one user permission level."""

from alembic import op
import sqlalchemy as sa

revision = "0006"
down_revision = "0005"


def upgrade():
    op.drop_column("users", "role")


def downgrade():
    # Previous role assignments cannot be recovered after upgrade. Restored
    # rows receive the one remaining MVP permission value.
    op.add_column(
        "users",
        sa.Column("role", sa.String(length=30), nullable=False, server_default="security_officer"),
    )
