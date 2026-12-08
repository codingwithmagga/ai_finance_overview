"""Rename the default "Freizeit" and add further top-level default categories.

Only the top-level category that is still called "Freizeit" is renamed, and
only while no top-level category has the new name. Categories that the user
already has under the same name on the top level are not added twice.

Revision ID: 0015
Revises: 0014
"""

import unicodedata

import sqlalchemy as sa
from alembic import op

revision = "0015"
down_revision = "0014"
branch_labels = None
depends_on = None

RENAMED = {"Freizeit": "Reisen und Ausflüge"}
NEW_TOP_LEVEL = ["Handy und Internet", "Kleidung", "Gebrauchsgegenstände", "Spende"]

_categories = sa.Table(
    "categories",
    sa.MetaData(),
    sa.Column("id", sa.Integer, primary_key=True),
    sa.Column("name", sa.String),
    sa.Column("parent_id", sa.Integer),
)


def upgrade() -> None:
    for old, new in RENAMED.items():
        _rename_top_level(old, new)
    for name in NEW_TOP_LEVEL:
        if _top_level_id(name) is None:
            op.get_bind().execute(sa.insert(_categories).values(name=name))


def downgrade() -> None:
    # The names belong to the user now: categories may be in use, renamed, or
    # chosen on purpose, so they all stay.
    pass


def _rename_top_level(old: str, new: str) -> None:
    old_id = _top_level_id(old)
    if old_id is None or _top_level_id(new) is not None:
        return
    op.get_bind().execute(
        sa.update(_categories).where(_categories.c.id == old_id).values(name=new)
    )


def _top_level_id(name: str) -> int | None:
    for id_, existing in op.get_bind().execute(
        sa.select(_categories.c.id, _categories.c.name).where(
            _categories.c.parent_id.is_(None)
        )
    ):
        if _folded(existing) == _folded(name):
            return id_
    return None


def _folded(value: str) -> str:
    # As the application compares category names; frozen here on purpose.
    return unicodedata.normalize("NFC", value).casefold()
