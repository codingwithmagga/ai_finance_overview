"""Add building savings accounts and the terms of their contracts.

Existing accounts keep their type. Reverting turns building savings accounts
into settlement accounts, which treat their transactions the same way, and
forgets their terms.

Revision ID: 0021
Revises: 0020
"""

import sqlalchemy as sa
from alembic import op

revision = "0021"
down_revision = "0020"
branch_labels = None
depends_on = None

OLD_TYPES = "'checking', 'credit_card', 'settlement', 'securities'"
NEW_TYPES = f"{OLD_TYPES}, 'building_savings'"


def upgrade() -> None:
    _replace_type_check(NEW_TYPES)
    op.create_table(
        "building_savings_terms",
        sa.Column("account_id", sa.Integer(), nullable=False),
        sa.Column("contract_sum_minor", sa.BigInteger(), nullable=True),
        sa.Column("contract_sum_currency", sa.String(3), nullable=True),
        sa.Column("tariff", sa.String(100), nullable=True),
        sa.Column("contract_start", sa.Date(), nullable=True),
        sa.Column("interest_rate", sa.Text(), nullable=True),
        sa.Column("rating_figure", sa.Text(), nullable=True),
        sa.Column("rating_date", sa.Date(), nullable=True),
        sa.PrimaryKeyConstraint("account_id", name=op.f("pk_building_savings_terms")),
        sa.ForeignKeyConstraint(
            ["account_id"],
            ["accounts.id"],
            name=op.f("fk_building_savings_terms_account_id_accounts"),
            ondelete="CASCADE",
        ),
        sa.CheckConstraint(
            "(contract_sum_minor IS NULL) = (contract_sum_currency IS NULL)",
            name=op.f("ck_building_savings_terms_contract_sum_both"),
        ),
        sa.CheckConstraint(
            "contract_sum_minor > 0 AND contract_sum_minor <= 9007199254740991",
            name=op.f("ck_building_savings_terms_contract_sum_range"),
        ),
        sa.CheckConstraint(
            "contract_sum_currency GLOB '[A-Z][A-Z][A-Z]'",
            name=op.f("ck_building_savings_terms_contract_sum_currency"),
        ),
        sa.CheckConstraint(
            "length(tariff) BETWEEN 1 AND 100",
            name=op.f("ck_building_savings_terms_tariff"),
        ),
        sa.CheckConstraint(
            "(rating_figure IS NULL) = (rating_date IS NULL)",
            name=op.f("ck_building_savings_terms_rating_both"),
        ),
    )


def downgrade() -> None:
    op.drop_table("building_savings_terms")
    op.execute(
        "UPDATE accounts SET type = 'settlement' WHERE type = 'building_savings'"
    )
    _replace_type_check(OLD_TYPES)


def _replace_type_check(types: str) -> None:
    # SQLite changes a check only by rebuilding the table, and batch mode does
    # not reflect checks, so the whole table is stated here. Other tables refer
    # to it; storage.schema runs migrations without enforcing foreign keys and
    # checks all of them before the commit. The names are those of the first
    # migration.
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
