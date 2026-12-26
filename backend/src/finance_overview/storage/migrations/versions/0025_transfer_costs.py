"""Add the cost of securities that were transferred into an account.

Exports do not state it; the user enters it.

Revision ID: 0025
Revises: 0024
"""

import sqlalchemy as sa
from alembic import op

revision = "0025"
down_revision = "0024"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("transactions", sa.Column("cost_minor", sa.BigInteger()))


def downgrade() -> None:
    op.drop_column("transactions", "cost_minor")
