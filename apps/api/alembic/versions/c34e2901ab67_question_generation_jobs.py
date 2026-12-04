"""Durable teacher-only question generation jobs."""

import sqlalchemy as sa

from alembic import op

revision = "c34e2901ab67"
down_revision = "080235effdd6"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "question_generation_jobs",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("institution_id", sa.Uuid(), nullable=False),
        sa.Column("group_id", sa.Uuid(), nullable=False),
        sa.Column("owner_id", sa.Uuid(), sa.ForeignKey("profiles.id"), nullable=False),
        sa.Column("request_id", sa.Uuid(), nullable=False),
        sa.Column("request", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("results", sa.JSON(), nullable=False),
        sa.Column("usage", sa.JSON(), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("next_run", sa.DateTime(timezone=True), nullable=False),
        sa.Column("lease_until", sa.DateTime(timezone=True)),
        sa.Column("lease_token", sa.Uuid()),
        sa.Column("error_code", sa.String(60)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["group_id", "institution_id"],
            ["class_groups.id", "class_groups.institution_id"],
        ),
        sa.UniqueConstraint("owner_id", "request_id"),
        sa.CheckConstraint("status IN ('queued','running','ready','failed')"),
    )
    for column in ("institution_id", "group_id", "owner_id"):
        op.create_index(
            "ix_question_generation_jobs_" + column,
            "question_generation_jobs",
            [column],
        )
    op.create_index(
        "ix_question_generation_claim",
        "question_generation_jobs",
        ["status", "next_run"],
    )
    op.execute("ALTER TABLE question_generation_jobs ENABLE ROW LEVEL SECURITY")
    op.execute("REVOKE ALL ON question_generation_jobs FROM anon, authenticated")


def downgrade():
    op.drop_table("question_generation_jobs")
