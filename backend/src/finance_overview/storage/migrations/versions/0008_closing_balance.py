"""Add the closing balance that an import states.

Existing imports have none: the balances of earlier files were only checked,
not kept. They stay as they are; only imports from now on carry one.

Revision ID: 0008
Revises: 0007
"""

import sqlalchemy as sa
from alembic import op

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Without a check constraint: adding one would rebuild a referenced table.
    op.add_column("import_batches", sa.Column("closing_balance_minor", sa.BigInteger()))
    op.add_column("import_batches", sa.Column("closing_balance_currency", sa.String(3)))
    op.add_column("import_batches", sa.Column("closing_balance_date", sa.Date()))


def downgrade() -> None:
    op.drop_column("import_batches", "closing_balance_date")
    op.drop_column("import_batches", "closing_balance_currency")
    op.drop_column("import_batches", "closing_balance_minor")
