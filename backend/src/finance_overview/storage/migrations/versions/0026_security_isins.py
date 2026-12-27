"""Add the ISINs that the user enters for securities known by their WKN.

Revision ID: 0026
Revises: 0025
"""

import sqlalchemy as sa
from alembic import op

revision = "0026"
down_revision = "0025"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "security_isins",
        sa.Column("symbol", sa.String(20), nullable=False),
        sa.Column("isin", sa.String(12), nullable=False),
        sa.PrimaryKeyConstraint("symbol", name="pk_security_isins"),
    )


def downgrade() -> None:
    op.drop_table("security_isins")
