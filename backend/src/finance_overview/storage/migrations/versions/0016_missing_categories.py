"""Add the categories of migration 0014 to databases that lack them.

A database could reach revision 0014 through an earlier draft of it that did
not add these categories yet; the final 0014 then never ran there. Categories
that the user already has under the same name on the same level are not added
twice.

Revision ID: 0016
Revises: 0015
"""

import unicodedata

import sqlalchemy as sa
from alembic import op

revision = "0016"
down_revision = "0015"
branch_labels = None
depends_on = None

# Top-level category: subcategories to add below it. Frozen copy of 0014.
CATEGORIES = {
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
    for name, children in CATEGORIES.items():
        parent_id = _ensure(name, None)
        for child in children:
            _ensure(child, parent_id)


def downgrade() -> None:
    # The categories may be in use or the user's own, so they stay.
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
