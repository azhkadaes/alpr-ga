"""Keep passage identity and multi-frame recognition evidence.

Historical detections have unknown context; no confirmation is inferred.
"""
from alembic import op
import sqlalchemy as sa

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("detections", sa.Column("recognition_context", sa.JSON(), nullable=True))


def downgrade():
    op.drop_column("detections", "recognition_context")
