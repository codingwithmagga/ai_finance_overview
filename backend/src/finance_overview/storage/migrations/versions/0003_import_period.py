"""Add the days that an import covers.

Revision ID: 0003
Revises: 0002
"""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Without a check constraint: adding one would rebuild a referenced table.
    op.add_column("import_batches", sa.Column("period_start", sa.Date()))
    op.add_column("import_batches", sa.Column("period_end", sa.Date()))


def downgrade() -> None:
    op.drop_column("import_batches", "period_end")
    op.drop_column("import_batches", "period_start")
