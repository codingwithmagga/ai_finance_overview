"""Add links between transactions, series, or contracts and Paperless documents.

Existing data stays as it is: there are no links until the user adds one.

Revision ID: 0018
Revises: 0017
"""

import sqlalchemy as sa
from alembic import op

revision = "0018"
down_revision = "0017"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "document_links",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("transaction_id", sa.Integer(), nullable=True),
        sa.Column("series_id", sa.Integer(), nullable=True),
        sa.Column("contract_id", sa.Integer(), nullable=True),
        sa.Column("document_id", sa.Integer(), nullable=False),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("confirmed_at", sa.DateTime(), nullable=False),
        sa.Column("title", sa.String(200), nullable=True),
        sa.Column("document_date", sa.Date(), nullable=True),
        sa.Column("original_checksum", sa.String(128), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_document_links"),
        sa.ForeignKeyConstraint(
            ["transaction_id"],
            ["transactions.id"],
            name="fk_document_links_transaction_id_transactions",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["series_id"],
            ["recurring_series.id"],
            name="fk_document_links_series_id_recurring_series",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["contract_id"],
            ["contracts.id"],
            name="fk_document_links_contract_id_contracts",
            ondelete="CASCADE",
        ),
        sa.CheckConstraint(
            "(transaction_id IS NOT NULL) + (series_id IS NOT NULL)"
            " + (contract_id IS NOT NULL) = 1",
            name="ck_document_links_one_target",
        ),
        sa.CheckConstraint("document_id > 0", name="ck_document_links_document_id"),
        sa.CheckConstraint(
            "kind IN ('receipt', 'contract', 'other')",
            name="ck_document_links_kind",
        ),
        sa.UniqueConstraint(
            "transaction_id", "document_id", name="uq_document_links_transaction_id"
        ),
        sa.UniqueConstraint(
            "series_id", "document_id", name="uq_document_links_series_id"
        ),
        sa.UniqueConstraint(
            "contract_id", "document_id", name="uq_document_links_contract_id"
        ),
    )


def downgrade() -> None:
    op.drop_table("document_links")
