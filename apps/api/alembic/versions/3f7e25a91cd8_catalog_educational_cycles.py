"""Classify catalog entries by educational cycle and grade.

Revision ID: 3f7e25a91cd8
Revises: c9a4d520be73
"""

import sqlalchemy as sa

from alembic import op

revision = "3f7e25a91cd8"
down_revision = "c9a4d520be73"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("organization_academic_items", sa.Column("cycle_code", sa.String(40)))
    op.add_column(
        "organization_academic_items", sa.Column("grade_position", sa.Integer())
    )
    op.create_check_constraint(
        "ck_catalog_grade_requires_cycle",
        "organization_academic_items",
        "grade_position IS NULL OR (cycle_code IS NOT NULL AND grade_position > 0)",
    )


def downgrade() -> None:
    raise RuntimeError("Downgrade would erase catalog cycle and grade classifications")
