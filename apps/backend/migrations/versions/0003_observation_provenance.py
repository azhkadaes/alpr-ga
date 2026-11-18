"""Preserve raw OCR text and the configured detection threshold."""
from alembic import op
import sqlalchemy as sa

revision = "0003"
down_revision = "0002"

def upgrade():
    op.add_column("inference_events", sa.Column("raw_ocr_text", sa.String(64), nullable=True))
    op.add_column("inference_events", sa.Column("detection_threshold", sa.Double(), nullable=True))

def downgrade():
    op.drop_column("inference_events", "detection_threshold")
    op.drop_column("inference_events", "raw_ocr_text")
