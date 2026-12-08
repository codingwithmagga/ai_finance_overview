"""Name "Freizeit" again, rename "Reisen", extend "Anlage", add "Steuern".

Migration 0015 renamed the top-level "Freizeit" to "Reisen und Ausflüge"; the
name was meant for its subcategory "Reisen" instead. A rename happens only
while the target name is free on that level. "Anlage" gets the subcategories
"Tagesgeld" and "Gebühren", and "Steuern" comes on the top level, unless
they exist.

Revision ID: 0017
Revises: 0016
"""

import unicodedata

import sqlalchemy as sa
from alembic import op

revision = "0017"
down_revision = "0016"
branch_labels = None
depends_on = None

TOP_LEVEL = ("Reisen und Ausflüge", "Freizeit")
SUBCATEGORY = ("Reisen", "Reisen und Ausflüge")
NEW_CATEGORIES = {"Anlage": ["Tagesgeld", "Gebühren"], "Steuern": []}

_categories = sa.Table(
    "categories",
    sa.MetaData(),
    sa.Column("id", sa.Integer, primary_key=True),
    sa.Column("name", sa.String),
    sa.Column("parent_id", sa.Integer),
)


def upgrade() -> None:
    parent_id = _rename(*TOP_LEVEL, parent_id=None)
    if parent_id is not None:
        _rename(*SUBCATEGORY, parent_id=parent_id)
    for name, children in NEW_CATEGORIES.items():
        top_id = _find(name, None) or _insert(name, None)
        for child in children:
            if _find(child, top_id) is None:
                _insert(child, top_id)


def downgrade() -> None:
    # The names belong to the user now, so they stay.
    pass


def _rename(old: str, new: str, parent_id: int | None) -> int | None:
    """Rename on one level; return the renamed category, or None."""
    old_id = _find(old, parent_id)
    if old_id is None or _find(new, parent_id) is not None:
        return None
    op.get_bind().execute(
        sa.update(_categories).where(_categories.c.id == old_id).values(name=new)
    )
    return old_id


def _insert(name: str, parent_id: int | None) -> int:
    return (
        op.get_bind()
        .execute(sa.insert(_categories).values(name=name, parent_id=parent_id))
        .inserted_primary_key[0]
    )


def _find(name: str, parent_id: int | None) -> int | None:
    level = (
        _categories.c.parent_id.is_(None)
        if parent_id is None
        else _categories.c.parent_id == parent_id
    )
    for id_, existing in op.get_bind().execute(
        sa.select(_categories.c.id, _categories.c.name).where(level)
    ):
        if _folded(existing) == _folded(name):
            return id_
    return None


def _folded(value: str) -> str:
    # As the application compares category names; frozen here on purpose.
    return unicodedata.normalize("NFC", value).casefold()
