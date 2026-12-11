"""Remember rejected receipt suggestions and confirmed correspondents.

Existing data stays as it is: both tables start empty.

Revision ID: 0019
Revises: 0018
"""

import sqlalchemy as sa
from alembic import op

revision = "0019"
down_revision = "0018"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "document_rejections",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("transaction_id", sa.Integer(), nullable=False),
        sa.Column("document_id", sa.Integer(), nullable=False),
        sa.Column("rejected_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_document_rejections"),
        sa.ForeignKeyConstraint(
            ["transaction_id"],
            ["transactions.id"],
            name="fk_document_rejections_transaction_id_transactions",
            ondelete="CASCADE",
        ),
        sa.CheckConstraint(
            "document_id > 0", name="ck_document_rejections_document_id"
        ),
        sa.UniqueConstraint(
            "transaction_id",
            "document_id",
            name="uq_document_rejections_transaction_id",
        ),
    )
    op.create_table(
        "correspondent_pairs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("counterparty", sa.Text(), nullable=False),
        sa.Column("correspondent_id", sa.Integer(), nullable=False),
        sa.Column("confirmed_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_correspondent_pairs"),
        sa.CheckConstraint(
            "correspondent_id > 0", name="ck_correspondent_pairs_correspondent_id"
        ),
        sa.CheckConstraint(
            "counterparty <> ''", name="ck_correspondent_pairs_counterparty"
        ),
        sa.UniqueConstraint(
            "counterparty",
            "correspondent_id",
            name="uq_correspondent_pairs_counterparty",
        ),
    )


def downgrade() -> None:
    op.drop_table("correspondent_pairs")
    op.drop_table("document_rejections")
