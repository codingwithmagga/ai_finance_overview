"""Add the decisions about recurring payments.

Existing transactions stay as they are: nothing is confirmed or rejected until
the user decides on a suggestion.

Revision ID: 0010
Revises: 0009
"""

import sqlalchemy as sa
from alembic import op

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "recurring_series",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("interval", sa.String(16), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("ended", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_recurring_series"),
        sa.CheckConstraint(
            "status IN ('confirmed', 'rejected')", name="ck_recurring_series_status"
        ),
        sa.CheckConstraint(
            "interval IN ('weekly', 'monthly', 'quarterly', 'yearly')",
            name="ck_recurring_series_interval",
        ),
    )
    op.create_table(
        "recurring_members",
        sa.Column("transaction_id", sa.Integer(), nullable=False),
        sa.Column("series_id", sa.Integer(), nullable=False),
        # The primary key lets a transaction belong to one series at most.
        sa.PrimaryKeyConstraint("transaction_id", name="pk_recurring_members"),
        sa.ForeignKeyConstraint(
            ["transaction_id"],
            ["transactions.id"],
            name="fk_recurring_members_transaction_id_transactions",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["series_id"],
            ["recurring_series.id"],
            name="fk_recurring_members_series_id_recurring_series",
            ondelete="CASCADE",
        ),
    )
    op.create_index(
        "ix_recurring_members_series_id", "recurring_members", ["series_id"]
    )


def downgrade() -> None:
    op.drop_table("recurring_members")
    op.drop_table("recurring_series")
