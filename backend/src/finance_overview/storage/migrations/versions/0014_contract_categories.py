"""Let contracts categorize their payments, and add missing default categories.

A category assignment may now come from a contract. Categories that the user
already has under the same name on the same level are not added twice.

Revision ID: 0014
Revises: 0013
"""

import unicodedata

import sqlalchemy as sa
from alembic import op

revision = "0014"
down_revision = "0013"
branch_labels = None
depends_on = None

# Top-level category: subcategories to add below it.
NEW_CATEGORIES = {
    "Einkommen": ["Zinsen/Dividenden"],
    "Drogerie": [],
    "Tiere": [],
    "Anlage": ["Bausparvertrag", "Aktien/ETFs", "Kinder"],
}

_categories = sa.Table(
    "categories",
    sa.MetaData(),
    sa.Column("id", sa.Integer, primary_key=True),
    sa.Column("name", sa.String),
    sa.Column("parent_id", sa.Integer),
)


def upgrade() -> None:
    _replace_source_check("source IN ('manual', 'rule', 'contract')")
    for name, children in NEW_CATEGORIES.items():
        parent_id = _ensure(name, None)
        for child in children:
            _ensure(child, parent_id)


def downgrade() -> None:
    # The user decided on the contract's category, so it stays theirs. The
    # categories stay as well: they may be in use or the user's own.
    op.execute(
        "UPDATE category_assignments SET source = 'manual' WHERE source = 'contract'"
    )
    _replace_source_check("source IN ('manual', 'rule')")


def _replace_source_check(condition: str) -> None:
    # SQLite changes a check only by rebuilding the table, and batch mode does
    # not reflect checks, so the whole table is stated here. Nothing references
    # it. The names are the ones that the sixth migration produced.
    table = sa.Table(
        "category_assignments",
        sa.MetaData(),
        sa.Column("transaction_id", sa.Integer(), primary_key=True),
        sa.Column("category_id", sa.Integer(), nullable=False),
        sa.Column("source", sa.String(16), nullable=False),
        sa.Column("rule_id", sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(
            ["transaction_id"],
            ["transactions.id"],
            name=op.f("fk_category_assignments_transaction_id_transactions"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["category_id"],
            ["categories.id"],
            name=op.f("fk_category_assignments_category_id_categories"),
        ),
        sa.ForeignKeyConstraint(
            ["rule_id"],
            ["rules.id"],
            name=op.f("fk_category_assignments_rule_id_rules"),
            ondelete="CASCADE",
        ),
        sa.CheckConstraint(
            condition,
            name=op.f("ck_category_assignments_ck_category_assignments_source"),
        ),
        sa.CheckConstraint(
            "(source = 'rule') = (rule_id IS NOT NULL)",
            name=op.f(
                "ck_category_assignments_ck_category_assignments_rule_only_for_rules"
            ),
        ),
        sa.Index(op.f("ix_category_assignments_category_id"), "category_id"),
        sa.Index(op.f("ix_category_assignments_rule_id"), "rule_id"),
    )
    with op.batch_alter_table(
        "category_assignments", copy_from=table, recreate="always"
    ):
        pass


def _ensure(name: str, parent_id: int | None) -> int:
    connection = op.get_bind()
    level = (
        _categories.c.parent_id.is_(None)
        if parent_id is None
        else _categories.c.parent_id == parent_id
    )
    for id_, existing in connection.execute(
        sa.select(_categories.c.id, _categories.c.name).where(level)
    ):
        if _folded(existing) == _folded(name):
            return id_
    return connection.execute(
        sa.insert(_categories).values(name=name, parent_id=parent_id)
    ).inserted_primary_key[0]


def _folded(value: str) -> str:
    # As the application compares category names; frozen here on purpose.
    return unicodedata.normalize("NFC", value).casefold()
