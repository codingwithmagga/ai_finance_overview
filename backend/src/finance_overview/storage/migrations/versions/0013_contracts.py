"""Add contracts, their links to recurring series, and settings.

Existing data stays as it is: there are no contracts until the user adds one.

Revision ID: 0013
Revises: 0012
"""

import sqlalchemy as sa
from alembic import op

revision = "0013"
down_revision = "0012"
branch_labels = None
depends_on = None

UNITS = "('days', 'weeks', 'months', 'years')"


def _count_with_unit(name: str, minimum: int) -> list[sa.CheckConstraint]:
    return [
        sa.CheckConstraint(
            f"({name}_count IS NULL) = ({name}_unit IS NULL)",
            name=f"ck_contracts_{name}_both",
        ),
        sa.CheckConstraint(
            f"{name}_count >= {minimum}", name=f"ck_contracts_{name}_count"
        ),
        sa.CheckConstraint(f"{name}_unit IN {UNITS}", name=f"ck_contracts_{name}_unit"),
    ]


def upgrade() -> None:
    op.create_table(
        "contracts",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("provider", sa.String(100), nullable=True),
        sa.Column("contract_number", sa.String(100), nullable=True),
        sa.Column("category_id", sa.Integer(), nullable=True),
        sa.Column("start_date", sa.Date(), nullable=True),
        sa.Column("minimum_term_count", sa.Integer(), nullable=True),
        sa.Column("minimum_term_unit", sa.String(16), nullable=True),
        sa.Column("renewal", sa.String(16), nullable=True),
        sa.Column("renewal_count", sa.Integer(), nullable=True),
        sa.Column("renewal_unit", sa.String(16), nullable=True),
        sa.Column("notice_count", sa.Integer(), nullable=True),
        sa.Column("notice_unit", sa.String(16), nullable=True),
        sa.Column("price_minor", sa.BigInteger(), nullable=True),
        sa.Column("currency", sa.String(3), nullable=True),
        sa.Column("payment_interval", sa.String(16), nullable=True),
        sa.Column("manual_end_date", sa.Date(), nullable=True),
        sa.Column("manual_notice_deadline", sa.Date(), nullable=True),
        sa.Column("status", sa.String(16), server_default="active", nullable=False),
        sa.Column("cancelled_on", sa.Date(), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_contracts"),
        sa.ForeignKeyConstraint(
            ["category_id"],
            ["categories.id"],
            name="fk_contracts_category_id_categories",
        ),
        *_count_with_unit("minimum_term", 0),
        *_count_with_unit("renewal", 1),
        *_count_with_unit("notice", 0),
        sa.CheckConstraint(
            "renewal IN ('none', 'fixed', 'indefinite')", name="ck_contracts_renewal"
        ),
        sa.CheckConstraint(
            "(price_minor IS NULL) = (currency IS NULL)", name="ck_contracts_price_both"
        ),
        sa.CheckConstraint(
            "price_minor >= 0 AND price_minor <= 9007199254740991",
            name="ck_contracts_price_range",
        ),
        sa.CheckConstraint(
            "payment_interval IN "
            "('weekly', 'monthly', 'quarterly', 'half_yearly', 'yearly')",
            name="ck_contracts_payment_interval",
        ),
        sa.CheckConstraint(
            "manual_notice_deadline IS NULL OR (manual_end_date IS NOT NULL "
            "AND manual_notice_deadline <= manual_end_date)",
            name="ck_contracts_manual_deadline",
        ),
        sa.CheckConstraint(
            "status IN ('active', 'cancelled', 'ended')", name="ck_contracts_status"
        ),
        sa.CheckConstraint(
            "cancelled_on IS NULL OR status = 'cancelled'",
            name="ck_contracts_cancelled_on",
        ),
    )
    op.create_index("ix_contracts_category_id", "contracts", ["category_id"])
    op.create_table(
        "contract_series",
        sa.Column("series_id", sa.Integer(), nullable=False),
        sa.Column("contract_id", sa.Integer(), nullable=False),
        # The primary key lets a series pay for one contract at most.
        sa.PrimaryKeyConstraint("series_id", name="pk_contract_series"),
        sa.ForeignKeyConstraint(
            ["series_id"],
            ["recurring_series.id"],
            name="fk_contract_series_series_id_recurring_series",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["contract_id"],
            ["contracts.id"],
            name="fk_contract_series_contract_id_contracts",
            ondelete="CASCADE",
        ),
    )
    op.create_index(
        "ix_contract_series_contract_id", "contract_series", ["contract_id"]
    )
    op.create_table(
        "settings",
        sa.Column("key", sa.String(64), nullable=False),
        sa.Column("value", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("key", name="pk_settings"),
    )


def downgrade() -> None:
    op.drop_table("settings")
    op.drop_table("contract_series")
    op.drop_table("contracts")
