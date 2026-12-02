"""Add categories with a default set, rules, and category assignments.

Existing transactions stay uncategorized until a rule matches or the user
decides.

Revision ID: 0006
Revises: 0005
"""

import sqlalchemy as sa
from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None

# The default set: top-level categories with their subcategories. The user
# edits it freely afterwards.
DEFAULT_CATEGORIES = {
    "Wohnen": ["Miete", "Nebenkosten", "Strom und Heizung", "Einrichtung"],
    "Lebensmittel": ["Supermarkt", "Restaurant und Café"],
    "Mobilität": ["Tanken", "Öffentliche Verkehrsmittel", "Auto"],
    "Versicherungen": [],
    "Gesundheit": [],
    "Freizeit": ["Reisen", "Kultur und Hobbys", "Abonnements"],
    "Einkommen": ["Gehalt", "Sonstige Einnahmen"],
    "Sonstiges": [],
}


def upgrade() -> None:
    categories = op.create_table(
        "categories",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("parent_id", sa.Integer(), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_categories"),
        sa.ForeignKeyConstraint(
            ["parent_id"],
            ["categories.id"],
            name="fk_categories_parent_id_categories",
        ),
        sa.CheckConstraint("parent_id <> id", name="ck_categories_not_own_parent"),
    )
    op.create_index("ix_categories_parent_id", "categories", ["parent_id"])
    op.create_table(
        "rules",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("enabled", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("category_id", sa.Integer(), nullable=False),
        sa.Column("conditions", sa.Text(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_rules"),
        sa.ForeignKeyConstraint(
            ["category_id"], ["categories.id"], name="fk_rules_category_id_categories"
        ),
    )
    op.create_index("ix_rules_category_id", "rules", ["category_id"])
    op.create_table(
        "category_assignments",
        sa.Column("transaction_id", sa.Integer(), nullable=False),
        sa.Column("category_id", sa.Integer(), nullable=False),
        sa.Column("source", sa.String(16), nullable=False),
        sa.Column("rule_id", sa.Integer(), nullable=True),
        sa.PrimaryKeyConstraint("transaction_id", name="pk_category_assignments"),
        sa.ForeignKeyConstraint(
            ["transaction_id"],
            ["transactions.id"],
            name="fk_category_assignments_transaction_id_transactions",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["category_id"],
            ["categories.id"],
            name="fk_category_assignments_category_id_categories",
        ),
        sa.ForeignKeyConstraint(
            ["rule_id"],
            ["rules.id"],
            name="fk_category_assignments_rule_id_rules",
            ondelete="CASCADE",
        ),
        sa.CheckConstraint(
            "source IN ('manual', 'rule')", name="ck_category_assignments_source"
        ),
        sa.CheckConstraint(
            "(source = 'rule') = (rule_id IS NOT NULL)",
            name="ck_category_assignments_rule_only_for_rules",
        ),
    )
    op.create_index(
        "ix_category_assignments_category_id", "category_assignments", ["category_id"]
    )
    op.create_index(
        "ix_category_assignments_rule_id", "category_assignments", ["rule_id"]
    )
    _add_default_categories(categories)


def _add_default_categories(categories: sa.Table) -> None:
    connection = op.get_bind()
    for name, children in DEFAULT_CATEGORIES.items():
        parent_id = connection.execute(
            sa.insert(categories).values(name=name)
        ).inserted_primary_key[0]
        if children:
            connection.execute(
                sa.insert(categories),
                [{"name": child, "parent_id": parent_id} for child in children],
            )


def downgrade() -> None:
    op.drop_table("category_assignments")
    op.drop_table("rules")
    op.drop_table("categories")
