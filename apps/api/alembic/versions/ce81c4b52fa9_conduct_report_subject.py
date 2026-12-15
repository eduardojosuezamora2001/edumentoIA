"""Preserve the subject of a classroom conduct report."""

import sqlalchemy as sa

from alembic import op

revision = "ce81c4b52fa9"
down_revision = "b46edc81a029"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("student_conduct_reports", sa.Column("subject_name", sa.Text()))


def downgrade() -> None:
    op.drop_column("student_conduct_reports", "subject_name")
