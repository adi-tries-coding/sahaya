"""initial schema

Revision ID: 0001
Revises:
Create Date: 2026-08-16
"""

from alembic import op  # noqa: F401
from sqlalchemy.engine.reflection import Inspector

from backend.database.models import Base

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = Inspector.from_engine(bind)
    existing = inspector.get_table_names()
    Base.metadata.create_all(bind=bind, tables=[t for t in Base.metadata.sorted_tables if t.name not in existing])


def downgrade() -> None:
    bind = op.get_bind()
    Base.metadata.drop_all(bind=bind)
