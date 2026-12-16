"""Write saved whitelist plates with canonical spacing, as normalize_plate now does for new ones."""
import re

from alembic import op
import sqlalchemy as sa

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None

# Written out so this revision keeps its meaning if the application's plate rule changes later.
PLATE_KEY = re.compile(r"([A-Z]{1,2})([1-9]\d{0,3})([A-Z]{0,3})")
MIN_CHARACTERS = 3

whitelist_entries = sa.table(
    "whitelist_entries",
    sa.column("id", sa.Integer),
    sa.column("nomor_pelat", sa.String),
    sa.column("plate_key", sa.String),
)


def upgrade():
    bind = op.get_bind()
    for entry_id, plate, key in bind.execute(sa.select(whitelist_entries)).all():
        match = PLATE_KEY.fullmatch(key)
        if not match or len(key) < MIN_CHARACTERS:
            # Left for an Admin: the right plate cannot be guessed, and deleting it would change who may enter.
            print(f"Whitelist entry {entry_id} does not follow the plate format, correct it by hand: {plate}")
            continue
        canonical = " ".join(filter(None, match.groups()))
        if canonical != plate:
            bind.execute(whitelist_entries.update().where(whitelist_entries.c.id == entry_id)
                         .values(nomor_pelat=canonical))


def downgrade():
    # The earlier spacing is not kept; the plate keys that access decisions use never changed.
    pass
