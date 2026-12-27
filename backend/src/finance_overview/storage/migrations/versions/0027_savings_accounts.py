"""Allow savings accounts (Tagesgeldkonto).

Existing accounts keep their type. Reverting turns savings accounts into
settlement accounts, which treat their transactions the same way.

Revision ID: 0027
Revises: 0026
"""

import sqlalchemy as sa
from alembic import op

revision = "0027"
down_revision = "0026"
branch_labels = None
depends_on = None

OLD_TYPES = "'checking', 'credit_card', 'settlement', 'securities', 'building_savings'"
NEW_TYPES = f"{OLD_TYPES}, 'savings'"


def upgrade() -> None:
    _replace_type_check(NEW_TYPES)


def downgrade() -> None:
    op.execute("UPDATE accounts SET type = 'settlement' WHERE type = 'savings'")
    _replace_type_check(OLD_TYPES)


def _replace_type_check(types: str) -> None:
    # Rebuilds the table as in migration 0021, which says why.
    table = sa.Table(
        "accounts",
        sa.MetaData(),
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("type", sa.String(16), nullable=False),
        sa.CheckConstraint(
            "length(name) BETWEEN 1 AND 100", name=op.f("ck_accounts_name")
        ),
        sa.CheckConstraint(f"type IN ({types})", name=op.f("ck_accounts_type")),
    )
    with op.batch_alter_table("accounts", copy_from=table, recreate="always"):
        pass
