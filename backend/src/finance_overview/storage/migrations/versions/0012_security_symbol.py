"""Rename the ISIN column of transactions to symbol.

Some assets have no ISIN but a ticker, so the column holds either. A database
that ran the eleventh migration keeps its data; only the name changes.

Revision ID: 0012
Revises: 0011
"""

from alembic import op

revision = "0012"
down_revision = "0011"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # A plain rename: rebuilding the table would break the references to it.
    op.execute("ALTER TABLE transactions RENAME COLUMN isin TO symbol")


def downgrade() -> None:
    op.execute("ALTER TABLE transactions RENAME COLUMN symbol TO isin")
