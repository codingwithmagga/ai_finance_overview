"""Add the purchase date and the original amount of a credit card transaction.

Existing transactions have neither. They stay as they are; only imports from
now on can carry them.

Revision ID: 0009
Revises: 0008
"""

import sqlalchemy as sa
from alembic import op

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Without a check constraint: adding one would rebuild a referenced table.
    op.add_column("transactions", sa.Column("purchase_date", sa.Date()))
    op.add_column("transactions", sa.Column("original_amount_minor", sa.BigInteger()))
    op.add_column("transactions", sa.Column("original_currency", sa.String(3)))


def downgrade() -> None:
    op.drop_column("transactions", "original_currency")
    op.drop_column("transactions", "original_amount_minor")
    op.drop_column("transactions", "purchase_date")
