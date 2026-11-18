"""Preserve timestamps and confidence values across idempotent replay."""
from alembic import op
from sqlalchemy import DateTime, Float
from sqlalchemy.dialects.mysql import DATETIME, DOUBLE
from app.db.schema_v1 import Base

revision = "0002"
down_revision = "0001"

def upgrade():
    for table in Base.metadata.sorted_tables:
        for column in table.columns:
            if isinstance(column.type, DateTime):
                op.alter_column(table.name, column.name, type_=DATETIME(fsp=6), existing_nullable=column.nullable)
            elif isinstance(column.type, Float):
                op.alter_column(table.name, column.name, type_=DOUBLE(), existing_nullable=column.nullable)

def downgrade():
    for table in Base.metadata.sorted_tables:
        for column in table.columns:
            if isinstance(column.type, (DateTime, Float)):
                op.alter_column(table.name, column.name, type_=column.type, existing_nullable=column.nullable)
