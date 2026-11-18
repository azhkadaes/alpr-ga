"""Use one space-free key for whitelist lookup and inference provenance."""

from alembic import op
import sqlalchemy as sa

revision = "0004"
down_revision = "0003"


def upgrade():
    connection = op.get_bind()
    rows = connection.execute(sa.text("SELECT id, nomor_pelat FROM whitelist_entries")).all()
    seen = {}
    for entry_id, plate in rows:
        key = "".join(plate.upper().split())
        if key in seen:
            raise RuntimeError(
                f"Whitelist plate-key collision between entries {seen[key]} and {entry_id}; "
                "resolve it before applying migration 0004"
            )
        seen[key] = entry_id

    op.add_column("whitelist_entries", sa.Column("plate_key", sa.String(15), nullable=True))
    op.add_column("inference_events", sa.Column("plate_key", sa.String(15), nullable=True))
    for entry_id, plate in rows:
        connection.execute(
            sa.text("UPDATE whitelist_entries SET plate_key = :key WHERE id = :entry_id"),
            {"key": "".join(plate.upper().split()), "entry_id": entry_id},
        )
    connection.execute(sa.text(
        "UPDATE inference_events SET plate_key = REPLACE(UPPER(plate), ' ', '')"
    ))
    op.alter_column("whitelist_entries", "plate_key", existing_type=sa.String(15), nullable=False)
    op.alter_column("inference_events", "plate_key", existing_type=sa.String(15), nullable=False)
    op.create_index("uq_whitelist_entries_plate_key", "whitelist_entries", ["plate_key"], unique=True)
    op.create_index("ix_inference_events_plate_key", "inference_events", ["plate_key"])


def downgrade():
    op.drop_index("ix_inference_events_plate_key", table_name="inference_events")
    op.drop_index("uq_whitelist_entries_plate_key", table_name="whitelist_entries")
    op.drop_column("inference_events", "plate_key")
    op.drop_column("whitelist_entries", "plate_key")
