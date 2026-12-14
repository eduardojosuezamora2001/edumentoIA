"""Store private student academic summary jobs."""

import sqlalchemy as sa

from alembic import op

revision = "b46edc81a029"
down_revision = "a4b7c92d130e"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "student_academic_summary_jobs",
        sa.Column(
            "institution_id",
            sa.Uuid(),
            sa.ForeignKey("institutions.id"),
            primary_key=True,
        ),
        sa.Column(
            "owner_id", sa.Uuid(), sa.ForeignKey("profiles.id"), primary_key=True
        ),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("language", sa.String(5), nullable=False),
        sa.Column("requested_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("lease_until", sa.DateTime(timezone=True)),
        sa.Column("lease_token", sa.Uuid()),
        sa.Column("fingerprint", sa.String(64), nullable=False),
        sa.Column("result", sa.JSON()),
        sa.Column("usage", sa.JSON()),
        sa.CheckConstraint("status IN ('queued','running','ready','failed')"),
    )
    op.create_index(
        "ix_student_summary_claim",
        "student_academic_summary_jobs",
        ["status", "requested_at"],
    )
    op.execute("ALTER TABLE student_academic_summary_jobs ENABLE ROW LEVEL SECURITY")


def downgrade() -> None:
    op.drop_table("student_academic_summary_jobs")
