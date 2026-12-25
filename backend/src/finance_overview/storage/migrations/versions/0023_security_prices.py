"""Add the market prices of securities.

Existing data stays as it is: there are no prices until the user switches the
connection to the price service on.

Revision ID: 0023
Revises: 0022
"""

import sqlalchemy as sa
from alembic import op

revision = "0023"
down_revision = "0022"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "security_prices",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("symbol", sa.String(20), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("day", sa.Date(), nullable=False),
        sa.Column("price", sa.Text(), nullable=False),
        sa.Column("exchange", sa.String(20), nullable=False),
        sa.Column("fetched_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_security_prices"),
        sa.UniqueConstraint(
            "symbol", "currency", "day", name="uq_security_prices_symbol"
        ),
    )


def downgrade() -> None:
    op.drop_table("security_prices")
