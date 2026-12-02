"""Add transfers between own accounts and rejected suggestions.

Existing transactions stay as they are: nothing is linked until the app finds
certain pairs (when an import is confirmed or the user starts the search) or
the user links them.

Revision ID: 0007
Revises: 0006
"""

import sqlalchemy as sa
from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "transfers",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("source", sa.String(16), nullable=False),
        sa.Column("size", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_transfers"),
        sa.CheckConstraint("source IN ('auto', 'manual')", name="ck_transfers_source"),
        sa.CheckConstraint("size IN (1, 2)", name="ck_transfers_size"),
    )
    op.create_table(
        "transfer_members",
        sa.Column("transaction_id", sa.Integer(), nullable=False),
        sa.Column("transfer_id", sa.Integer(), nullable=False),
        # The primary key lets a transaction belong to one transfer at most.
        sa.PrimaryKeyConstraint("transaction_id", name="pk_transfer_members"),
        sa.ForeignKeyConstraint(
            ["transaction_id"],
            ["transactions.id"],
            name="fk_transfer_members_transaction_id_transactions",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["transfer_id"],
            ["transfers.id"],
            name="fk_transfer_members_transfer_id_transfers",
            ondelete="CASCADE",
        ),
    )
    op.create_index(
        "ix_transfer_members_transfer_id", "transfer_members", ["transfer_id"]
    )
    op.create_table(
        "transfer_rejections",
        sa.Column("first_transaction_id", sa.Integer(), nullable=False),
        sa.Column("second_transaction_id", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint(
            "first_transaction_id",
            "second_transaction_id",
            name="pk_transfer_rejections",
        ),
        sa.ForeignKeyConstraint(
            ["first_transaction_id"],
            ["transactions.id"],
            name="fk_transfer_rejections_first_transaction_id_transactions",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["second_transaction_id"],
            ["transactions.id"],
            name="fk_transfer_rejections_second_transaction_id_transactions",
            ondelete="CASCADE",
        ),
        sa.CheckConstraint(
            "first_transaction_id < second_transaction_id",
            name="ck_transfer_rejections_ordered",
        ),
    )
    op.create_index(
        "ix_transfer_rejections_second_transaction_id",
        "transfer_rejections",
        ["second_transaction_id"],
    )


def downgrade() -> None:
    op.drop_table("transfer_rejections")
    op.drop_table("transfer_members")
    op.drop_table("transfers")
