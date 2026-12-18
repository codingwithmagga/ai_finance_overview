"""Remember periods that the user confirmed had no transactions.

Revision ID: 0022
Revises: 0021
"""

import sqlalchemy as sa
from alembic import op

revision = "0022"
down_revision = "0021"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "empty_periods",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("account_id", sa.Integer(), nullable=False),
        sa.Column("start", sa.Date(), nullable=False),
        sa.Column("end", sa.Date(), nullable=False),
        sa.Column("confirmed_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_empty_periods")),
        sa.ForeignKeyConstraint(
            ["account_id"],
            ["accounts.id"],
            name=op.f("fk_empty_periods_account_id_accounts"),
            ondelete="CASCADE",
        ),
        sa.CheckConstraint('start <= "end"', name=op.f("ck_empty_periods_order")),
    )
    op.create_index(
        op.f("ix_empty_periods_account_id"), "empty_periods", ["account_id"]
    )


def downgrade() -> None:
    op.drop_table("empty_periods")
