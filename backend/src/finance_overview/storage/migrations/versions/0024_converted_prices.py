"""Add the currency that a market price was converted from.

Existing prices stay as they are: none of them was converted.

Revision ID: 0024
Revises: 0023
"""

import sqlalchemy as sa
from alembic import op

revision = "0024"
down_revision = "0023"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("security_prices", sa.Column("converted_from", sa.String(3)))


def downgrade() -> None:
    op.drop_column("security_prices", "converted_from")
