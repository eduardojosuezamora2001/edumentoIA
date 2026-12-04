"""Store scoped student conduct reports for human review."""

import sqlalchemy as sa

from alembic import op

revision = "6c8e2a1f9b47"
down_revision = "46a7d218f5c3"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "student_conduct_reports",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("institution_id", sa.Uuid(), nullable=False),
        sa.Column("record_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_by", sa.Uuid(), sa.ForeignKey("profiles.id"), nullable=False
        ),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("category", sa.String(20), nullable=False),
        sa.Column("reference_points", sa.Integer(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("proposed_action", sa.Text()),
        sa.ForeignKeyConstraint(
            ["record_id", "institution_id"],
            [
                "student_institution_records.id",
                "student_institution_records.institution_id",
            ],
            name="fk_conduct_report_student",
        ),
        sa.CheckConstraint(
            "(category, reference_points) IN (('very_minor', 5), ('minor', 10), ('serious', 20), ('very_serious', 35), ('critical', 50))",
            name="ck_conduct_report_category_points",
        ),
    )
    op.create_index(
        "ix_conduct_reports_record_created",
        "student_conduct_reports",
        ["institution_id", "record_id", "created_at"],
    )
    op.execute("ALTER TABLE student_conduct_reports ENABLE ROW LEVEL SECURITY")
    op.execute(
        "REVOKE ALL ON TABLE student_conduct_reports FROM PUBLIC, anon, authenticated, service_role"
    )


def downgrade() -> None:
    raise RuntimeError("Downgrade would erase student conduct history")
