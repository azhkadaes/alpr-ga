"""Drop snapshots.sha256: the first snapshot upload of a passage wins, so retries need no comparison."""
from alembic import op
import sqlalchemy as sa

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade():
    op.drop_column("snapshots", "sha256")


def downgrade():
    # The dropped checksums cannot be recovered, so the column comes back empty and nullable.
    op.add_column("snapshots", sa.Column("sha256", sa.String(64), nullable=True))
