"""Store the shared weekly time grid for each institution."""

import sqlalchemy as sa

from alembic import op

revision = "7ea61df093ab"
down_revision = "2af971d41b62"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "academic_schedule_templates",
        sa.Column(
            "institution_id",
            sa.Uuid(),
            sa.ForeignKey("institutions.id"),
            primary_key=True,
        ),
        sa.Column("rows", sa.JSON(), nullable=False),
    )
    op.execute("ALTER TABLE academic_schedule_templates ENABLE ROW LEVEL SECURITY")
    op.execute(
        "REVOKE ALL ON TABLE academic_schedule_templates FROM PUBLIC, anon, authenticated, service_role"
    )


def downgrade() -> None:
    raise RuntimeError("Downgrade would erase shared timetable configuration")
