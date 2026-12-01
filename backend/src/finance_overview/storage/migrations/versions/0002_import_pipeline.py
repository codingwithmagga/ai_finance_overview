"""Add what imports need: account IBANs, sightings, and manual changes.

Revision ID: 0002
Revises: 0001
"""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("import_batches", sa.Column("account_iban", sa.Text()))
    op.add_column(
        "transactions",
        sa.Column("reversal", sa.Boolean(), server_default=sa.false(), nullable=False),
    )
    op.add_column("transactions", sa.Column("changed_manually_at", sa.DateTime()))
    op.create_table(
        "transaction_sightings",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("transaction_id", sa.Integer(), nullable=False),
        sa.Column("import_batch_id", sa.Integer(), nullable=False),
        sa.Column("source_position", sa.Integer(), nullable=False),
        sa.Column("amount_minor", sa.BigInteger(), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("booking_date", sa.Date(), nullable=False),
        sa.Column("value_date", sa.Date(), nullable=True),
        sa.Column("counterparty_name", sa.Text(), nullable=True),
        sa.Column("counterparty_iban", sa.Text(), nullable=True),
        sa.Column("purpose", sa.Text(), nullable=True),
        sa.Column("end_to_end_reference", sa.Text(), nullable=True),
        sa.Column("bank_reference", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_transaction_sightings"),
        sa.ForeignKeyConstraint(
            ["transaction_id"],
            ["transactions.id"],
            name="fk_transaction_sightings_transaction_id_transactions",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["import_batch_id"],
            ["import_batches.id"],
            name="fk_transaction_sightings_import_batch_id_import_batches",
        ),
        sa.UniqueConstraint(
            "transaction_id",
            "import_batch_id",
            name="uq_transaction_sightings_transaction_id",
        ),
        sa.CheckConstraint("source_position >= 0", name="source_position"),
        sa.CheckConstraint(
            "typeof(amount_minor) = 'integer' AND "
            "amount_minor BETWEEN -9007199254740991 AND 9007199254740991",
            name="amount_minor",
        ),
        sa.CheckConstraint("currency GLOB '[A-Z][A-Z][A-Z]'", name="currency"),
    )
    op.create_index(
        "ix_transaction_sightings_import_batch_id",
        "transaction_sightings",
        ["import_batch_id"],
    )


def downgrade() -> None:
    op.drop_table("transaction_sightings")
    # SQLite can drop these columns without rebuilding the tables.
    op.drop_column("transactions", "changed_manually_at")
    op.drop_column("transactions", "reversal")
    op.drop_column("import_batches", "account_iban")
