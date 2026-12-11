"""Mark categories that need proof, and transactions that need none.

Existing data stays as it is: no category needs proof until the user marks it,
and no transaction is exempt.

Revision ID: 0020
Revises: 0019
"""

import sqlalchemy as sa
from alembic import op

revision = "0020"
down_revision = "0019"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "categories",
        sa.Column(
            "needs_proof", sa.Boolean(), server_default=sa.false(), nullable=False
        ),
    )
    op.create_table(
        "proof_exemptions",
        sa.Column("transaction_id", sa.Integer(), nullable=False),
        sa.Column("reason", sa.String(200), nullable=False),
        sa.Column("exempted_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("transaction_id", name="pk_proof_exemptions"),
        sa.ForeignKeyConstraint(
            ["transaction_id"],
            ["transactions.id"],
            name="fk_proof_exemptions_transaction_id_transactions",
            ondelete="CASCADE",
        ),
        sa.CheckConstraint("reason <> ''", name="ck_proof_exemptions_reason"),
    )


def downgrade() -> None:
    op.drop_table("proof_exemptions")
    op.drop_column("categories", "needs_proof")
