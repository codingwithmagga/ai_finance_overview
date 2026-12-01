"""Create accounts, import batches, and transactions.

Revision ID: 0001
Revises:
"""

import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "accounts",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("type", sa.String(16), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_accounts"),
        sa.CheckConstraint("length(name) BETWEEN 1 AND 100", name="name"),
        sa.CheckConstraint(
            "type IN ('checking', 'credit_card', 'settlement', 'securities')",
            name="type",
        ),
    )
    op.create_table(
        "import_batches",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("account_id", sa.Integer(), nullable=False),
        sa.Column("source_name", sa.Text(), nullable=False),
        sa.Column("source_format", sa.String(32), nullable=False),
        sa.Column("imported_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_import_batches"),
        sa.ForeignKeyConstraint(
            ["account_id"],
            ["accounts.id"],
            name="fk_import_batches_account_id_accounts",
        ),
        sa.UniqueConstraint("id", "account_id", name="uq_import_batches_id"),
    )
    op.create_index("ix_import_batches_account_id", "import_batches", ["account_id"])
    op.create_table(
        "transactions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("account_id", sa.Integer(), nullable=False),
        sa.Column("import_batch_id", sa.Integer(), nullable=False),
        sa.Column("source_position", sa.Integer(), nullable=True),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("amount_minor", sa.BigInteger(), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("booking_date", sa.Date(), nullable=True),
        sa.Column("value_date", sa.Date(), nullable=True),
        sa.Column("counterparty_name", sa.Text(), nullable=True),
        sa.Column("counterparty_iban", sa.Text(), nullable=True),
        sa.Column("purpose", sa.Text(), nullable=True),
        sa.Column("end_to_end_reference", sa.Text(), nullable=True),
        sa.Column("mandate_reference", sa.Text(), nullable=True),
        sa.Column("creditor_id", sa.Text(), nullable=True),
        sa.Column("bank_reference", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_transactions"),
        sa.ForeignKeyConstraint(
            ["account_id"],
            ["accounts.id"],
            name="fk_transactions_account_id_accounts",
        ),
        sa.ForeignKeyConstraint(
            ["import_batch_id", "account_id"],
            ["import_batches.id", "import_batches.account_id"],
            name="fk_transactions_import_batch_id_import_batches",
        ),
        sa.CheckConstraint("source_position >= 0", name="source_position"),
        sa.CheckConstraint("status IN ('booked', 'pending')", name="status"),
        # SQLite would otherwise keep a fraction or a text in this column. The
        # limit is money.MAX_AMOUNT_MINOR.
        sa.CheckConstraint(
            "typeof(amount_minor) = 'integer' AND "
            "amount_minor BETWEEN -9007199254740991 AND 9007199254740991",
            name="amount_minor",
        ),
        sa.CheckConstraint("currency GLOB '[A-Z][A-Z][A-Z]'", name="currency"),
        sa.CheckConstraint(
            "status = 'pending' OR booking_date IS NOT NULL", name="booking_date"
        ),
    )
    op.create_index(
        "ix_transactions_account_id",
        "transactions",
        ["account_id", "booking_date"],
    )
    op.create_index(
        "ix_transactions_import_batch_id", "transactions", ["import_batch_id"]
    )


def downgrade() -> None:
    op.drop_table("transactions")
    op.drop_table("import_batches")
    op.drop_table("accounts")
