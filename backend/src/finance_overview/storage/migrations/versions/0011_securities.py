"""Add the details of securities transactions.

Existing transactions have none of them and stay ordinary income or expenses.
Only imports of a broker export from now on carry them.

Revision ID: 0011
Revises: 0010
"""

import sqlalchemy as sa
from alembic import op

revision = "0011"
down_revision = "0010"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Without check constraints: adding them would rebuild a referenced table.
    op.add_column("transactions", sa.Column("kind", sa.String(16)))
    op.add_column("transactions", sa.Column("isin", sa.Text()))
    op.add_column("transactions", sa.Column("security_name", sa.Text()))
    op.add_column("transactions", sa.Column("quantity", sa.Text()))
    op.add_column("transactions", sa.Column("price", sa.Text()))


def downgrade() -> None:
    op.drop_column("transactions", "price")
    op.drop_column("transactions", "quantity")
    op.drop_column("transactions", "security_name")
    op.drop_column("transactions", "isin")
    op.drop_column("transactions", "kind")
