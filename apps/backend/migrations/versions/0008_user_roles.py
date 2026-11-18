"""Restore thesis Admin and Security Officer permissions without guessing prior roles."""

from alembic import op
import sqlalchemy as sa

revision = "0008"
down_revision = "0007"


def upgrade():
    op.add_column("users", sa.Column("role", sa.String(30), nullable=False,
                                    server_default="security_officer"))
    op.create_check_constraint("ck_users_role", "users", "role IN ('admin', 'security_officer')")


def downgrade():
    op.drop_constraint("ck_users_role", "users", type_="check")
    op.drop_column("users", "role")
