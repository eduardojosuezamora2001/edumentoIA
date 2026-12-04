"""Add weekly classroom scheduling."""

import sqlalchemy as sa

from alembic import op

revision = "7b3d1a90c2fe"
down_revision = "3f7e25a91cd8"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "weekly_class_blocks",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "assignment_id",
            sa.Uuid(),
            sa.ForeignKey("teaching_assignments.id"),
            nullable=False,
        ),
        sa.Column("weekday", sa.Integer(), nullable=False),
        sa.Column("start_minute", sa.Integer(), nullable=False),
        sa.Column("end_minute", sa.Integer(), nullable=False),
        sa.CheckConstraint("weekday BETWEEN 0 AND 6", name="ck_weekly_class_day"),
        sa.CheckConstraint(
            "start_minute >= 0 AND end_minute <= 1440 AND start_minute < end_minute",
            name="ck_weekly_class_minutes",
        ),
    )
    op.create_index(
        "ix_weekly_class_assignment", "weekly_class_blocks", ["assignment_id"]
    )
    op.execute("ALTER TABLE weekly_class_blocks ENABLE ROW LEVEL SECURITY")
    op.execute(
        "REVOKE ALL ON TABLE weekly_class_blocks FROM PUBLIC, anon, authenticated, service_role"
    )


def downgrade() -> None:
    raise RuntimeError("Downgrade would erase weekly classroom schedules")
